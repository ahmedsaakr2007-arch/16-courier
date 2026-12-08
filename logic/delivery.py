"""Driver side: routes, pickups, proof of delivery, failed attempts, COD cash."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from logic import core
from logic.ops import OpsMixin


class DeliveryMixin(OpsMixin):
    def driver_home(self, uid: int) -> dict[str, Any]:
        self.need(self.is_driver(uid), "This view is for drivers.")
        today = core.today().isoformat()
        route = self.db.row("SELECT * FROM routes WHERE driver_id = ? AND on_date = ?", [uid, today])
        if route is None:
            route = self.db.row("SELECT * FROM routes WHERE driver_id = ? AND status != 'closed' ORDER BY on_date LIMIT 1", [uid])
        detail = self.route_detail(uid, route["id"]) if route else None
        held = float(self.db.value("SELECT COALESCE(SUM(amount), 0) FROM cod_collections WHERE driver_id = ? AND remittance_id IS NULL", [uid], 0.0))
        done_today = int(self.db.value("SELECT COUNT(*) FROM delivery_attempts WHERE driver_id = ? AND outcome = 'delivered' AND at LIKE ?", [uid, today + "%"], 0))
        failed_today = int(self.db.value("SELECT COUNT(*) FROM delivery_attempts WHERE driver_id = ? AND outcome = 'failed' AND at LIKE ?", [uid, today + "%"], 0))
        return {"route": detail, "cod_held": held, "delivered_today": done_today, "failed_today": failed_today, "next_route": self.db.rows("SELECT * FROM routes WHERE driver_id = ? AND on_date > ? ORDER BY on_date LIMIT 3", [uid, today])}

    def start_route(self, uid: int, rid: int) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM routes WHERE id = ?", [rid])
        self.need(r is not None and (r["driver_id"] == uid or self.is_staff(uid)), "This is not your route.")
        assert r is not None
        self.need(r["status"] == "planned", "This route has already started.", "T11")
        n = int(self.db.value("SELECT COUNT(*) FROM route_stops WHERE route_id = ?", [rid], 0))
        self.need(n > 0, "The route has no stops.", "T11")
        for st in self.db.rows("SELECT shipment_id FROM route_stops WHERE route_id = ? AND shipment_id IS NOT NULL", [rid]):
            s = self.shipment(st["shipment_id"])
            if s["status"] != "out_for_delivery":
                self.step(st["shipment_id"], "out_for_delivery", "On the route of " + self.user(r["driver_id"])["name"], r["branch_id"], r["driver_id"])
        self.db.update("routes", rid, {"status": "started", "started_at": core.stamp()})
        self.log(uid, "Route started", f"#{rid}")
        return {"stops": n}

    def pickup_collect(self, uid: int, stop_id: int, codes: list[str]) -> dict[str, Any]:
        st = self.db.row("SELECT st.*, r.driver_id, r.status AS route_status, r.branch_id FROM route_stops st JOIN routes r ON r.id = st.route_id WHERE st.id = ?", [stop_id])
        self.need(st is not None and (st["driver_id"] == uid or self.is_staff(uid)), "This is not your stop.")
        assert st is not None
        self.need(st["kind"] == "pickup" and st["status"] == "pending", "This pickup is not pending.")
        self.need(st["route_status"] == "started", "Start the route first.", "T11")
        p = self.db.row("SELECT * FROM pickups WHERE id = ?", [st["pickup_id"]])
        assert p is not None
        linked = [r["shipment_id"] for r in self.db.rows("SELECT shipment_id FROM pickup_shipments WHERE pickup_id = ?", [p["id"]])]
        for c in codes:
            s = self.by_waybill(c)
            self.need(s["customer_id"] == p["customer_id"], "This parcel belongs to another customer.", "T9")
            if s["id"] not in linked:
                linked.append(s["id"])
        picked = 0
        for sid in linked:
            s = self.shipment(sid)
            if s["status"] == "created":
                self.step(sid, "picked_up", "Collected by driver", s["origin_branch_id"], st["driver_id"])
                picked += 1
        self.need(picked > 0, "Scan at least one parcel that is waiting for pickup.", "T9")
        self.db.update("pickups", p["id"], {"status": "collected"})
        self.db.update("route_stops", stop_id, {"status": "done", "done_at": core.stamp()})
        self.log(uid, "Pickup collected", f"#{p['id']}", f"{picked} parcels")
        return {"picked": picked}

    def deliver(self, uid: int, sid: int, otp: str = "", receiver: str = "", cod: float = 0.0, note: str = "") -> dict[str, Any]:
        """T13 proof of delivery and T14 cash."""
        s = self.shipment(sid)
        stop = self.db.row("SELECT st.*, r.driver_id, r.status AS rs FROM route_stops st JOIN routes r ON r.id = st.route_id WHERE st.shipment_id = ? AND st.status = 'pending' ORDER BY st.id DESC", [sid])
        self.need(stop is not None and (stop["driver_id"] == uid or self.is_staff(uid)), "This parcel is not on your route.")
        assert stop is not None
        self.need(s["status"] == "out_for_delivery", "Only a parcel that is out for delivery can be delivered.", "T8")
        otp_ok = bool(otp.strip()) and otp.strip() == s["otp"]
        self.need(otp_ok or (s["cod_amount"] == 0 and len(receiver.strip()) >= 3), "Enter the 4-digit code from the recipient, or the receiver name when there is no COD.", "T13")
        if otp.strip():
            self.need(otp_ok, "The delivery code is wrong.", "T13")
        if s["cod_amount"] > 0:
            self.need(abs(core.money(cod) - s["cod_amount"]) < 0.005, f"Collect exactly {s['cod_amount']:.2f} in cash.", "T14")
        who = receiver.strip() or s["recipient_name"]
        n = s["attempts"] + 1
        at = core.stamp()
        self.db.insert("delivery_attempts", {"shipment_id": sid, "driver_id": stop["driver_id"], "at": at, "number": n, "outcome": "delivered", "receiver": who, "otp_used": 1 if otp_ok else 0, "cod_collected": cod if s["cod_amount"] > 0 else 0})
        note = (note or "").strip()[:140]
        self.db.update("shipments", sid, {"attempts": n, "delivered_at": at, "signed_by": who, "pod_note": note})
        self.event(sid, "delivered", f"Signed by {who}" + (f" - {note}" if note else ""), s["dest_branch_id"], stop["driver_id"])
        if s["cod_amount"] > 0:
            self.db.insert("cod_collections", {"shipment_id": sid, "driver_id": stop["driver_id"], "amount": s["cod_amount"], "collected_at": at})
        self.db.update("route_stops", stop["id"], {"status": "done", "done_at": at})
        self.notify(s["customer_id"], "Delivered", f"{s['waybill']} was delivered to {who}", f"c/shipment/{sid}")
        self.log(uid, "Delivered", s["waybill"], who)
        return {"waybill": s["waybill"], "cod": s["cod_amount"]}

    def reschedule(self, uid: int, sid: int, day: str, note: str = "") -> dict[str, Any]:
        """T21: a failed delivery is booked for another day."""
        s = self.shipment(sid)
        self.need(s["status"] in ("failed_attempt", "on_hold"), "Only a failed or held parcel can be rescheduled.", "T12")
        day = (day or "").strip()[:10]
        self.need(len(day) == 10 and day >= core.stamp()[:10], "Pick a day from today onwards.", "T12")
        note = (note or "").strip()[:140]
        self.db.update("shipments", sid, {"reschedule_for": day, "eta": day})
        self.event(sid, s["status"], f"Rescheduled for {day}" + (f" - {note}" if note else ""), s["dest_branch_id"], uid, title="Delivery rescheduled", move=False)
        self.notify(s["customer_id"], "Delivery rescheduled", f"{s['waybill']} goes out again on {day}", f"c/shipment/{sid}")
        self.log(uid, "Rescheduled", s["waybill"], day)
        return {"waybill": s["waybill"], "day": day}

    def fail_delivery(self, uid: int, sid: int, reason: str, note: str = "") -> dict[str, Any]:
        """T12."""
        s = self.shipment(sid)
        stop = self.db.row("SELECT st.*, r.driver_id FROM route_stops st JOIN routes r ON r.id = st.route_id WHERE st.shipment_id = ? AND st.status = 'pending' ORDER BY st.id DESC", [sid])
        self.need(stop is not None and (stop["driver_id"] == uid or self.is_staff(uid)), "This parcel is not on your route.")
        assert stop is not None
        self.need(s["status"] == "out_for_delivery", "Only a parcel that is out for delivery can fail.", "T8")
        self.need(reason in core.FAIL_REASONS, "Choose a reason for the failed attempt.", "T12")
        n = s["attempts"] + 1
        self.db.insert("delivery_attempts", {"shipment_id": sid, "driver_id": stop["driver_id"], "at": core.stamp(), "number": n, "outcome": "failed", "reason": reason, "note": note.strip()})
        self.db.update("shipments", sid, {"attempts": n})
        self.event(sid, "failed_attempt", f"Attempt {n} of {core.MAX_ATTEMPTS}: {reason}", s["dest_branch_id"], stop["driver_id"])
        self.db.update("route_stops", stop["id"], {"status": "failed", "done_at": core.stamp()})
        self.open_exception(sid, "refused" if reason.startswith("Refused") else "failed", f"Attempt {n}: {reason}")
        result: dict[str, Any] = {"attempt": n, "returned": False}
        if n >= core.MAX_ATTEMPTS:
            ret = self._make_return(stop["driver_id"], self.shipment(sid), "Three failed attempts")
            result.update({"returned": True, "return_waybill": ret["waybill"]})
        else:
            self.notify(s["customer_id"], "Delivery attempt failed", f"{s['waybill']}: {reason}", f"c/shipment/{sid}")
        self.log(uid, "Delivery failed", s["waybill"], reason)
        return result

    def close_route(self, uid: int, rid: int) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM routes WHERE id = ?", [rid])
        self.need(r is not None and (r["driver_id"] == uid or self.is_staff(uid)), "This is not your route.")
        assert r is not None
        self.need(r["status"] == "started", "Only a started route can be closed.", "T11")
        back = 0
        for st in self.db.rows("SELECT * FROM route_stops WHERE route_id = ? AND status = 'pending'", [rid]):
            if st["shipment_id"]:
                self.event(st["shipment_id"], "at_dest_hub", "Back at the facility, not attempted", r["branch_id"], r["driver_id"], "Returned to facility")
            if st["pickup_id"]:
                self.db.update("pickups", st["pickup_id"], {"status": "missed"})
            self.db.update("route_stops", st["id"], {"status": "skipped"})
            back += 1
        self.db.update("routes", rid, {"status": "closed", "closed_at": core.stamp()})
        self.log(uid, "Route closed", f"#{rid}", f"{back} stops back")
        return {"back": back}

    def cod_summary(self, uid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid) or self.is_driver(uid), "Cash on delivery is for the hub team and drivers.")
        driver = uid if self.is_driver(uid) else None
        where, args = ("WHERE c.driver_id = ?", [uid]) if driver else ("", [])
        held = self.db.rows(f"SELECT c.*, s.waybill, s.recipient_name FROM cod_collections c JOIN shipments s ON s.id = c.shipment_id {where + (' AND' if where else 'WHERE')} c.remittance_id IS NULL ORDER BY c.id DESC", args)
        rem_where, rem_args = ("WHERE r.driver_id = ?", [uid]) if driver else ("", [])
        rems = self.db.rows(f"SELECT r.*, u.name AS driver FROM remittances r JOIN users u ON u.id = r.driver_id {rem_where} ORDER BY r.id DESC LIMIT 60", rem_args)
        return {"held": held, "held_total": core.money(sum(h["amount"] for h in held)), "remittances": rems}

    def remit(self, uid: int) -> dict[str, Any]:
        self.need(self.is_driver(uid), "Only a driver hands in cash.", "T14")
        rows = self.db.rows("SELECT * FROM cod_collections WHERE driver_id = ? AND remittance_id IS NULL", [uid])
        self.need(bool(rows), "You hold no COD cash.", "T14")
        total = core.money(sum(r["amount"] for r in rows))
        rid = self.db.insert("remittances", {"driver_id": uid, "created": core.stamp(), "total": total, "items": len(rows)})
        self.db.run("UPDATE cod_collections SET remittance_id = ? WHERE driver_id = ? AND remittance_id IS NULL", [rid, uid])
        for h in self.db.rows("SELECT id FROM users WHERE role IN ('hub','admin') AND active = 1 LIMIT 3"):
            self.notify(h["id"], "Cash handed in", f"{total:.2f} from {self.user(uid)['name']}", "h/cash")
        self.log(uid, "Cash handed in", f"#{rid}", f"{total}")
        return {"id": rid, "total": total}

    def verify_remittance(self, uid: int, rid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team verifies cash.", "T14")
        r = self.db.row("SELECT * FROM remittances WHERE id = ?", [rid])
        self.need(r is not None and r["status"] == "handed", "This remittance is not waiting for verification.", "T14")
        self.db.update("remittances", rid, {"status": "verified", "verified_by": uid})
        self.log(uid, "Cash verified", f"#{rid}")
        return {"ok": True}

    def payouts(self, uid: int) -> list[dict[str, Any]]:
        """Per sender: verified COD minus the COD fee, not yet paid out."""
        self.need(self.is_staff(uid), "Only the hub team sees payouts.", "T14")
        rows = self.db.rows("SELECT s.customer_id, u.name, u.company, COUNT(*) AS parcels, SUM(c.amount) AS cod FROM cod_collections c JOIN remittances r ON r.id = c.remittance_id JOIN shipments s ON s.id = c.shipment_id "
                            "JOIN users u ON u.id = s.customer_id WHERE r.status = 'verified' GROUP BY s.customer_id ORDER BY cod DESC")
        for r in rows:
            fees = sum(core.cod_fee(x["amount"]) for x in self.db.rows("SELECT c.amount FROM cod_collections c JOIN remittances rm ON rm.id = c.remittance_id JOIN shipments s ON s.id = c.shipment_id WHERE rm.status = 'verified' AND s.customer_id = ?", [r["customer_id"]]))
            r["fees"] = core.money(fees)
            r["net"] = core.money(r["cod"] - fees)
        return rows

    def pay_out(self, uid: int, customer: int) -> dict[str, Any]:
        rows = [p for p in self.payouts(uid) if p["customer_id"] == customer]
        self.need(bool(rows), "Nothing to pay out for this customer.", "T14")
        p = rows[0]
        ids = [r["id"] for r in self.db.rows("SELECT DISTINCT rm.id FROM remittances rm JOIN cod_collections c ON c.remittance_id = rm.id JOIN shipments s ON s.id = c.shipment_id WHERE rm.status = 'verified' AND s.customer_id = ?", [customer])]
        inv = self.db.insert("invoices", {"number": "COD-%s-%d" % (core.today().strftime("%y%m%d"), customer), "customer_id": customer, "kind": "cod", "period": core.today().strftime("%Y-%m"), "issued": core.today().isoformat(),
                                          "due": core.today().isoformat(), "subtotal": p["net"], "tax": 0, "total": p["net"], "status": "paid", "paid_on": core.today().isoformat(), "method": "Bank transfer"})
        self.db.insert("invoice_lines", {"invoice_id": inv, "description": f"COD payout for {p['parcels']} parcels (fees {p['fees']:.2f})", "amount": p["net"]})
        for rid in ids:
            others = int(self.db.value("SELECT COUNT(*) FROM cod_collections c JOIN shipments s ON s.id = c.shipment_id WHERE c.remittance_id = ? AND s.customer_id != ?", [rid, customer], 0))
            if others == 0:
                self.db.update("remittances", rid, {"status": "paid_out"})
        self.notify(customer, "COD payout sent", f"{p['net']:.2f} EGP", "c/invoices")
        self.log(uid, "COD payout", f"customer {customer}", f"{p['net']}")
        return {"net": p["net"], "invoice": inv}

    def driver_stats(self, uid: int) -> dict[str, Any]:
        self.need(self.is_driver(uid) or self.is_staff(uid), "Not allowed.")
        d = uid
        rows = []
        for i in range(6, -1, -1):
            day = (core.today() - timedelta(days=i)).isoformat()
            rows.append({"label": day[5:], "value": int(self.db.value("SELECT COUNT(*) FROM delivery_attempts WHERE driver_id = ? AND outcome = 'delivered' AND at LIKE ?", [d, day + "%"], 0))})
        tot = int(self.db.value("SELECT COUNT(*) FROM delivery_attempts WHERE driver_id = ?", [d], 0))
        ok = int(self.db.value("SELECT COUNT(*) FROM delivery_attempts WHERE driver_id = ? AND outcome = 'delivered'", [d], 0))
        return {"week": rows, "attempts": tot, "delivered": ok, "success_pct": round(ok * 100 / tot, 1) if tot else 0, "earn": core.money(ok * 6.5 + (tot - ok) * 2)}
