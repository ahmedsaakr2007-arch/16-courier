"""Customer side: quotes, shipments, tracking, pickups, address book, messages."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from logic import core
from logic.base import BaseMixin


class ShippingMixin(BaseMixin):
    # ------------------------------------------------------------ quote
    def promo(self, code: str) -> dict[str, Any] | None:
        if not code.strip():
            return None
        row = self.db.row("SELECT * FROM promo_codes WHERE code = ?", [code.strip().upper()])
        self.need(row is not None and row["uses_left"] > 0 and row["valid_until"] >= core.today().isoformat(), "This promo code is not valid.", "T5")
        return row

    def _pieces(self, parcels: list[dict[str, Any]]) -> tuple[float, float, float, float]:
        self.need(len(parcels) >= 1, "Add at least one parcel.", "T2")
        self.need(len(parcels) <= 10, "At most 10 parcels per shipment.", "T6")
        actual = vol = longest = 0.0
        for p in parcels:
            kg = float(p.get("kg") or 0)
            l, w, h = float(p.get("l") or 0), float(p.get("w") or 0), float(p.get("h") or 0)
            self.need(kg > 0 and l > 0 and w > 0 and h > 0, "Each parcel needs weight and size.", "T2")
            actual += kg
            vol += core.volumetric(l, w, h)
            longest = max(longest, l, w, h)
        return round(actual, 2), round(vol, 2), longest, core.chargeable(actual, vol)

    def quote(self, data: dict[str, Any]) -> dict[str, Any]:
        o_city, o_reg = str(data.get("from_city", "")), str(data.get("from_region", ""))
        d_city, d_reg = str(data.get("to_city", "")), str(data.get("to_region", ""))
        self.need(bool(o_city and d_city and o_reg and d_reg), "Choose the pickup and delivery city.")
        actual, vol, longest, kg = self._pieces(list(data.get("parcels") or []))
        cod = float(data.get("cod") or 0)
        declared = float(data.get("declared") or 0)
        problems = core.limit_problems(kg, longest, declared, cod, str(data.get("category", "")), str(data.get("description", "")))
        self.need(not problems, problems[0] if problems else "", "T6")
        ob, db_ = self.branch_for(o_city, o_reg), self.branch_for(d_city, d_reg)
        zone = core.zone_of(o_city, o_reg, d_city, d_reg)
        promo = self.promo(str(data.get("promo") or ""))
        out = []
        for sv in self.db.rows("SELECT * FROM service_levels ORDER BY sla_days"):
            if sv["code"] == "same_day" and (zone != 1 or core.now().hour >= 14):
                continue
            rc = self.db.row("SELECT * FROM rate_cards WHERE service_id = ? AND zone = ?", [sv["id"], zone])
            if rc is None:
                continue
            q = core.quote(rc["base"], rc["per_half_kg"], kg, sv["multiplier"], core.is_remote(d_city), cod, declared, promo["percent"] if promo else 0.0, bool(data.get("fragile")))
            eta = core.eta_for(core.now(), sv["sla_days"], sv["cutoff_hour"], self.holidays())
            out.append({"service_id": sv["id"], "code": sv["code"], "name": sv["name"], "note": sv["note"], "sla_days": sv["sla_days"], "eta": eta.isoformat(), **q})
        return {"zone": zone, "actual_kg": actual, "volumetric_kg": vol, "chargeable_kg": kg, "from_branch": ob["name"], "to_branch": db_["name"], "options": out,
                "remote": core.is_remote(d_city), "cod_fee": core.cod_fee(cod), "insurance": core.insurance_fee(declared)}

    # ------------------------------------------------------------ create
    def unpaid_total(self, customer_id: int) -> float:
        a = float(self.db.value("SELECT COALESCE(SUM(total), 0) FROM invoices WHERE customer_id = ? AND status = 'open'", [customer_id], 0.0))
        b = float(self.db.value("SELECT COALESCE(SUM(price_total), 0) FROM shipments WHERE customer_id = ? AND paid = 0 AND invoice_id IS NULL AND status != 'cancelled'", [customer_id], 0.0))
        return core.money(a + b)

    def create_shipment(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        cust_id = int(data.get("customer") or uid) if self.is_staff(uid) else uid
        cust = self.user(cust_id)
        self.need(cust["role"] == "customer", "Shipments belong to a customer.")
        for f, label in (("sender_name", "sender name"), ("sender_street", "sender street"), ("recipient_name", "recipient name"), ("recipient_street", "recipient street")):
            self.need(bool(str(data.get(f, "")).strip()), "Enter the " + label + ".")
        self.need(bool(str(data.get("recipient_phone", "")).strip()), "The recipient phone is needed for the delivery code.")
        q = self.quote({"from_city": data.get("sender_city"), "from_region": data.get("sender_region"), "to_city": data.get("recipient_city"), "to_region": data.get("recipient_region"),
                        "parcels": data.get("parcels"), "cod": data.get("cod") or 0, "declared": data.get("declared") or 0, "category": data.get("category") or "", "description": data.get("description") or "",
                        "promo": data.get("promo") or "", "fragile": data.get("fragile")})
        opt = next((o for o in q["options"] if o["service_id"] == int(data.get("service") or 0)), None)
        self.need(opt is not None, "Choose a service that is offered for this route.", "T4")
        assert opt is not None
        if cust["account_type"] == "account":
            self.need(self.unpaid_total(cust_id) + opt["total"] <= cust["credit_limit"], "The credit limit of this account is reached. Pay an open invoice first.", "T17")
        ob = self.branch_for(str(data["sender_city"]), str(data["sender_region"]))
        db_ = self.branch_for(str(data["recipient_city"]), str(data["recipient_region"]))
        promo = self.promo(str(data.get("promo") or ""))
        n = int(self.db.value("SELECT COALESCE(MAX(id), 0) FROM shipments", [], 0)) + 1
        base_n = 480000000 + n * 7919 % 9000000 + n
        waybill = core.make_waybill(base_n)
        while self.db.row("SELECT 1 AS x FROM shipments WHERE waybill = ?", [waybill]):
            base_n += 1
            waybill = core.make_waybill(base_n)
        created = core.stamp()
        cod = float(data.get("cod") or 0)
        sid = self.db.insert("shipments", {
            "waybill": waybill, "customer_id": cust_id, "service_id": opt["service_id"], "sender_name": str(data["sender_name"]).strip(), "sender_phone": str(data.get("sender_phone", "")),
            "sender_street": str(data["sender_street"]).strip(), "sender_city": data["sender_city"], "sender_region": data["sender_region"],
            "recipient_name": str(data["recipient_name"]).strip(), "recipient_phone": str(data.get("recipient_phone", "")), "recipient_street": str(data["recipient_street"]).strip(),
            "recipient_city": data["recipient_city"], "recipient_region": data["recipient_region"], "origin_branch_id": ob["id"], "dest_branch_id": db_["id"], "zone": q["zone"],
            "category": str(data.get("category") or "general"), "description": str(data.get("description", "")).strip(), "pieces": len(data["parcels"]), "actual_kg": q["actual_kg"],
            "volumetric_kg": q["volumetric_kg"], "chargeable_kg": q["chargeable_kg"], "declared_value": float(data.get("declared") or 0), "cod_amount": cod, "fragile": 1 if data.get("fragile") else 0,
            "created": created, "eta": opt["eta"], "otp": core.otp_for(waybill), "promo": promo["code"] if promo else "", "price_base": opt["base"], "price_fuel": opt["fuel"],
            "price_extras": opt["extras"], "price_discount": opt["discount"], "price_tax": opt["tax"], "price_total": opt["total"], "paid": 0 if cust["account_type"] == "account" else 1, "last_scan": created})
        for i, p in enumerate(data["parcels"], start=1):
            self.db.insert("parcels", {"shipment_id": sid, "piece_no": i, "barcode": f"{waybill}-{i:02d}", "length_cm": float(p["l"]), "width_cm": float(p["w"]), "height_cm": float(p["h"]), "kg": float(p["kg"])})
        if promo:
            self.db.run("UPDATE promo_codes SET uses_left = uses_left - 1 WHERE code = ?", [promo["code"]])
        self.event(sid, "created", f"Booked by {cust['name']}", ob["id"], uid)
        self.log(uid, "Shipment created", waybill, f"{ob['city']} to {db_['city']}")
        self.notify(cust_id, "Shipment created", waybill, f"c/shipment/{sid}")
        return {"id": sid, "waybill": waybill, "otp": core.otp_for(waybill), "total": opt["total"], "eta": opt["eta"]}

    def cancel_shipment(self, uid: int, sid: int) -> dict[str, Any]:
        s = self.shipment(sid)
        self.need(self.can_see(uid, s) and not self.is_driver(uid), "This is not your shipment.")
        self.need(s["status"] == "created", "A shipment can only be cancelled before it is picked up.", "T15")
        self.event(sid, "cancelled", "Cancelled before pickup", s["origin_branch_id"], uid)
        refund = s["price_total"] if s["paid"] else 0.0
        self.db.update("shipments", sid, {"paid": 0})
        self.log(uid, "Shipment cancelled", s["waybill"], f"refund {refund}")
        return {"refund": core.money(refund)}

    def change_address(self, uid: int, sid: int, street: str, city: str, region: str) -> dict[str, Any]:
        s = self.shipment(sid)
        self.need(self.can_see(uid, s) and not self.is_driver(uid), "This is not your shipment.")
        self.need(s["status"] in ("created", "picked_up", "at_origin_hub", "in_transit", "at_dest_hub", "on_hold"), "The address can no longer change: the parcel is out for delivery or finished.", "T20")
        self.need(bool(street.strip() and city.strip() and region.strip()), "Enter the full new address.")
        db_ = self.branch_for(city, region)
        zone = core.zone_of(s["sender_city"], s["sender_region"], city, region)
        fee = core.ADDRESS_FEE
        if s["status"] == "created":
            fee = 0.0
        self.db.insert("address_changes", {"shipment_id": sid, "requested_by": uid, "at": core.stamp(), "street": street.strip(), "city": city, "region": region, "fee": fee})
        self.db.update("shipments", sid, {"recipient_street": street.strip(), "recipient_city": city, "recipient_region": region, "dest_branch_id": db_["id"], "zone": zone,
                                          "price_extras": core.money(s["price_extras"] + fee), "price_total": core.money(s["price_total"] + fee * (1 + core.TAX_RATE))})
        self.event(sid, s["status"], f"Delivery address changed to {street.strip()}, {city}", db_["id"], uid, "Delivery address changed", move=False)
        self.log(uid, "Address changed", s["waybill"], city)
        return {"fee": fee, "dest_branch": db_["name"]}

    # ------------------------------------------------------------ read
    def _decorate(self, s: dict[str, Any]) -> dict[str, Any]:
        s["late"] = 1 if core.is_late(s["eta"], s["status"]) else 0
        return s

    def my_shipments(self, uid: int, status: str = "", q: str = "", customer: int | None = None) -> list[dict[str, Any]]:
        where, args = [], []
        if self.is_staff(uid):
            if customer:
                where.append("s.customer_id = ?")
                args.append(customer)
        else:
            where.append("s.customer_id = ?")
            args.append(uid)
        if status == "active":
            where.append("s.status IN ('created','picked_up','at_origin_hub','in_transit','at_dest_hub','out_for_delivery','failed_attempt','on_hold')")
        elif status:
            where.append("s.status = ?")
            args.append(status)
        if q.strip():
            where.append("(s.waybill LIKE ? OR s.recipient_name LIKE ? OR s.recipient_city LIKE ? OR s.description LIKE ?)")
            args += [f"%{q.strip()}%"] * 4
        sql = "SELECT s.*, sv.name AS service, sv.code AS service_code FROM shipments s JOIN service_levels sv ON sv.id = s.service_id"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY s.id DESC LIMIT 200"
        return [self._decorate(r) for r in self.db.rows(sql, args)]

    def progress(self, s: dict[str, Any]) -> list[dict[str, Any]]:
        steps = ["created", "picked_up", "at_origin_hub", "in_transit", "at_dest_hub", "out_for_delivery", "delivered"]
        done = {e["status"] for e in self.db.rows("SELECT status FROM tracking_events WHERE shipment_id = ?", [s["id"]])}
        out = []
        for st in steps:
            out.append({"status": st, "title": core.STAGE_TITLES[st], "done": st in done})
        return out

    def track(self, code: str) -> dict[str, Any]:
        """Public tracking by waybill (T1). Phones and full street are hidden."""
        s = self.by_waybill(code)
        s = self._decorate(s)
        events = self.db.rows("SELECT e.*, b.name AS place, b.city AS place_city FROM tracking_events e LEFT JOIN branches b ON b.id = e.branch_id WHERE e.shipment_id = ? ORDER BY e.at DESC, e.id DESC", [s["id"]])
        sv = self.db.row("SELECT name, code FROM service_levels WHERE id = ?", [s["service_id"]])
        parts = s["recipient_name"].split()
        masked = parts[0] + (" " + parts[-1][0] + "." if len(parts) > 1 else "")
        return {"waybill": s["waybill"], "status": s["status"], "service": sv["name"] if sv else "", "from_city": s["sender_city"], "to_city": s["recipient_city"], "eta": s["eta"],
                "late": s["late"], "pieces": s["pieces"], "kg": s["chargeable_kg"], "recipient": masked, "delivered_at": s["delivered_at"], "signed_by": s["signed_by"],
                "cod": s["cod_amount"], "attempts": s["attempts"], "events": events, "progress": self.progress(s), "hold_reason": s["hold_reason"]}

    def shipment_detail(self, uid: int, sid: int) -> dict[str, Any]:
        s = self.shipment(sid)
        self.need(self.can_see(uid, s), "This is not your shipment.")
        s = self._decorate(s)
        data = self.track(s["waybill"])
        s["service"] = data["service"]
        stops = self.db.row("SELECT r.id AS route_id, u.name AS driver FROM route_stops st JOIN routes r ON r.id = st.route_id JOIN users u ON u.id = r.driver_id WHERE st.shipment_id = ? AND st.status = 'pending'", [sid])
        if self.is_driver(uid):
            s["recipient_phone"] = s["recipient_phone"]
        return {"shipment": s, "events": data["events"], "progress": data["progress"], "parcels": self.db.rows("SELECT * FROM parcels WHERE shipment_id = ? ORDER BY piece_no", [sid]),
                "attempts": self.db.rows("SELECT a.*, u.name AS driver FROM delivery_attempts a JOIN users u ON u.id = a.driver_id WHERE a.shipment_id = ? ORDER BY a.id", [sid]),
                "claim": self.db.row("SELECT * FROM claims WHERE shipment_id = ?", [sid]), "exceptions": self.db.rows("SELECT * FROM exceptions WHERE shipment_id = ? ORDER BY id DESC", [sid]),
                "route": stops, "origin": self.branch(s["origin_branch_id"]), "dest": self.branch(s["dest_branch_id"]), "watching": bool(self.db.row("SELECT 1 AS x FROM watchlist WHERE user_id = ? AND shipment_id = ?", [uid, sid])),
                "changes": self.db.rows("SELECT * FROM address_changes WHERE shipment_id = ? ORDER BY id DESC", [sid]),
                "customer": self.db.row("SELECT id, name, company, account_type FROM users WHERE id = ?", [s["customer_id"]]) if self.is_staff(uid) else None}

    def toggle_watch(self, uid: int, sid: int) -> dict[str, Any]:
        self.shipment(sid)
        if self.db.row("SELECT 1 AS x FROM watchlist WHERE user_id = ? AND shipment_id = ?", [uid, sid]):
            self.db.run("DELETE FROM watchlist WHERE user_id = ? AND shipment_id = ?", [uid, sid])
            return {"watching": False}
        self.db.run("INSERT INTO watchlist (user_id, shipment_id) VALUES (?, ?)", [uid, sid])
        return {"watching": True}

    def watchlist(self, uid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT s.*, sv.name AS service FROM watchlist w JOIN shipments s ON s.id = w.shipment_id JOIN service_levels sv ON sv.id = s.service_id WHERE w.user_id = ? ORDER BY s.id DESC", [uid])

    # ------------------------------------------------------------ pickups
    def slot_load(self, branch_id: int, day: str) -> dict[str, int]:
        out = {}
        for sl in core.SLOTS:
            out[sl] = int(self.db.value("SELECT COUNT(*) FROM pickups WHERE branch_id = ? AND on_date = ? AND slot = ? AND status IN ('requested','assigned','collected')", [branch_id, day, sl], 0))
        return out

    def slots(self, city: str, region: str, day: str) -> dict[str, Any]:
        b = self.branch_for(city, region)
        load = self.slot_load(b["id"], day)
        return {"branch": b["name"], "capacity": b["pickup_slot_capacity"], "slots": [{"slot": k, "taken": v, "free": max(0, b["pickup_slot_capacity"] - v)} for k, v in load.items()]}

    def request_pickup(self, uid: int, day: str, slot: str, street: str, city: str, region: str, parcels: int, note: str = "", customer: int | None = None, shipment_ids: list[int] | None = None) -> int:
        cust = customer if (customer and self.is_staff(uid)) else uid
        self.need(self.role(cust) == "customer", "Pickups are booked for a customer.")
        self.need(slot in core.SLOTS, "Choose a pickup slot.", "T9")
        self.need(bool(street.strip()), "Enter the pickup address.")
        try:
            d = core.pday(day)
        except ValueError:
            self.need(False, "Choose the pickup date.", "T9")
        self.need(core.pickup_day_ok(d, self.holidays()), "Pickups run on working days from today (not Friday or a holiday).", "T9")
        if d == core.today():
            self.need(int(slot[:2]) > core.now().hour, "This slot has already started today.", "T9")
        b = self.branch_for(city, region)
        self.need(self.slot_load(b["id"], day)[slot] < b["pickup_slot_capacity"], "This slot is full. Choose another one.", "T9")
        self.need(1 <= parcels <= 50, "Parcels are 1 to 50.", "T9")
        pid = self.db.insert("pickups", {"customer_id": cust, "branch_id": b["id"], "on_date": day, "slot": slot, "street": street.strip(), "city": city, "parcels": parcels, "note": note.strip(), "created": core.stamp()})
        for sid in shipment_ids or []:
            s = self.shipment(sid)
            if s["customer_id"] == cust and s["status"] == "created":
                self.db.run("INSERT OR IGNORE INTO pickup_shipments (pickup_id, shipment_id) VALUES (?, ?)", [pid, sid])
        self.log(uid, "Pickup requested", f"#{pid}", f"{day} {slot}")
        for h in self.db.rows("SELECT id FROM users WHERE role = 'hub' AND branch_id = ?", [b["id"]]):
            self.notify(h["id"], "New pickup request", f"{day} {slot}, {city}", "h/pickups")
        return pid

    def my_pickups(self, uid: int) -> list[dict[str, Any]]:
        sql = ("SELECT p.*, b.name AS branch, u.name AS driver, c.name AS customer, (SELECT COUNT(*) FROM pickup_shipments ps WHERE ps.pickup_id = p.id) AS linked FROM pickups p JOIN branches b ON b.id = p.branch_id "
               "LEFT JOIN users u ON u.id = p.driver_id JOIN users c ON c.id = p.customer_id")
        if self.is_staff(uid):
            return self.db.rows(sql + " ORDER BY p.on_date DESC, p.slot DESC LIMIT 150")
        return self.db.rows(sql + " WHERE p.customer_id = ? ORDER BY p.on_date DESC, p.slot DESC", [uid])

    def cancel_pickup(self, uid: int, pid: int) -> None:
        p = self.db.row("SELECT * FROM pickups WHERE id = ?", [pid])
        self.need(p is not None, "Pickup not found.")
        assert p is not None
        self.need(p["customer_id"] == uid or self.is_staff(uid), "This is not your pickup.")
        self.need(p["status"] in ("requested", "assigned"), "A collected pickup cannot be cancelled.", "T9")
        self.db.update("pickups", pid, {"status": "cancelled"})
        self.db.run("DELETE FROM route_stops WHERE pickup_id = ? AND status = 'pending'", [pid])
        self.log(uid, "Pickup cancelled", f"#{pid}")

    # ------------------------------------------------------------ address book
    def addresses(self, uid: int, customer: int | None = None) -> list[dict[str, Any]]:
        owner = customer if (customer and self.is_staff(uid)) else uid
        return self.db.rows("SELECT * FROM addresses WHERE owner_id = ? ORDER BY label, name", [owner])

    def save_address(self, uid: int, data: dict[str, Any]) -> int:
        self.need(bool(str(data.get("name", "")).strip() and str(data.get("street", "")).strip() and data.get("city") and data.get("region")), "Name, street and city are needed.")
        vals = {"label": str(data.get("label", "")).strip(), "name": str(data["name"]).strip(), "phone": str(data.get("phone", "")).strip(), "street": str(data["street"]).strip(),
                "city": str(data["city"]), "region": str(data["region"]), "note": str(data.get("note", "")).strip()}
        aid = int(data.get("id") or 0)
        if aid:
            row = self.db.row("SELECT owner_id FROM addresses WHERE id = ?", [aid])
            self.need(row is not None and row["owner_id"] == uid, "This is not your address.")
            self.db.update("addresses", aid, vals)
            return aid
        return self.db.insert("addresses", {"owner_id": uid, **vals})

    def delete_address(self, uid: int, aid: int) -> None:
        row = self.db.row("SELECT owner_id FROM addresses WHERE id = ?", [aid])
        self.need(row is not None and row["owner_id"] == uid, "This is not your address.")
        self.db.run("DELETE FROM addresses WHERE id = ?", [aid])

    # ------------------------------------------------------------ support messages
    def thread(self, uid: int, customer: int | None = None) -> dict[str, Any]:
        cust = customer if (customer and self.is_staff(uid)) else uid
        rows = self.db.rows("SELECT m.*, u.name AS sender, u.role AS sender_role, s.waybill FROM messages m JOIN users u ON u.id = m.sender_id LEFT JOIN shipments s ON s.id = m.shipment_id WHERE m.customer_id = ? ORDER BY m.id", [cust])
        self.db.run("UPDATE messages SET read = 1 WHERE customer_id = ? AND sender_id != ?", [cust, uid])
        return {"customer": self.db.row("SELECT id, name, company FROM users WHERE id = ?", [cust]), "messages": rows}

    def send_message(self, uid: int, body: str, customer: int | None = None, shipment: int | None = None) -> int:
        self.need(len(body.strip()) >= 2, "Write a message.")
        cust = customer if (customer and self.is_staff(uid)) else uid
        mid = self.db.insert("messages", {"customer_id": cust, "sender_id": uid, "shipment_id": shipment, "body": body.strip(), "created": core.stamp()})
        if self.is_staff(uid):
            self.notify(cust, "New message from support", body.strip()[:60], "c/messages")
        else:
            for h in self.db.rows("SELECT id FROM users WHERE role IN ('hub','admin') AND active = 1 LIMIT 3"):
                self.notify(h["id"], "Customer message", body.strip()[:60], "h/messages")
        return mid

    def inbox(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees the inbox.")
        return self.db.rows("SELECT u.id, u.name, u.company, MAX(m.id) AS last_id, SUM(CASE WHEN m.read = 0 AND m.sender_id = u.id THEN 1 ELSE 0 END) AS unread, "
                            "(SELECT body FROM messages x WHERE x.customer_id = u.id ORDER BY x.id DESC LIMIT 1) AS last_body FROM messages m JOIN users u ON u.id = m.customer_id GROUP BY u.id ORDER BY last_id DESC")
