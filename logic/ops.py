"""Hub side: scans, linehaul manifests, routes, exceptions, holds and returns."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from logic import core
from logic.shipping import ShippingMixin


class OpsMixin(ShippingMixin):
    # ------------------------------------------------------------ scans
    SCAN_TARGETS = ("picked_up", "at_origin_hub", "at_dest_hub", "out_for_delivery", "on_hold")

    def scan(self, uid: int, code: str, status: str, branch_id: int | None = None, note: str = "") -> dict[str, Any]:
        """T1 + T8: a hub scan that follows the flow."""
        self.need(self.is_staff(uid), "Only the hub team can scan here.")
        s = self.by_waybill(code)
        self.need(status in self.SCAN_TARGETS, "This scan type is not available at the counter.", "T8")
        bid = branch_id or self.user(uid).get("branch_id") or s["origin_branch_id"]
        if status == "at_origin_hub":
            bid = s["origin_branch_id"] if not branch_id else branch_id
        if status == "at_dest_hub":
            self.need(bid == s["dest_branch_id"], "This parcel is not bound for this facility.", "T10")
        if status == "on_hold":
            self.need(bool(note.strip()), "A hold needs a reason.", "T8")
            self.need(core.can_move(s["status"], "on_hold"), "This shipment cannot be put on hold now.", "T8")
            self.db.update("shipments", s["id"], {"hold_reason": note.strip()})
            self.step(s["id"], "on_hold", note.strip(), bid, uid)
            self.open_exception(s["id"], "stuck", note.strip(), uid)
        elif status == "out_for_delivery":
            self.need(s["status"] in ("at_origin_hub", "at_dest_hub", "failed_attempt", "on_hold"), "A parcel must be at a facility to go out for delivery.", "T8")
            self.need(bid == s["dest_branch_id"], "Only the destination facility sends a parcel out.", "T8")
            self.step(s["id"], "out_for_delivery", note, bid, uid)
        else:
            self.step(s["id"], status, note, bid, uid)
        self.log(uid, "Scan " + status, s["waybill"], note)
        return {"waybill": s["waybill"], "status": self.shipment(s["id"])["status"]}

    def release_hold(self, uid: int, sid: int, note: str = "") -> None:
        self.need(self.is_staff(uid), "Only the hub team can release a hold.")
        s = self.shipment(sid)
        self.need(s["status"] == "on_hold", "This shipment is not on hold.")
        nxt = "at_dest_hub" if s["origin_branch_id"] != s["dest_branch_id"] else "at_origin_hub"
        self.event(sid, nxt, note or "Hold released", s["dest_branch_id"] if nxt == "at_dest_hub" else s["origin_branch_id"], uid, "Hold released")
        self.db.update("shipments", sid, {"hold_reason": ""})
        self.db.run("UPDATE exceptions SET status = 'resolved', resolved = ? WHERE shipment_id = ? AND kind = 'stuck' AND status = 'open'", [core.stamp(), sid])

    # ------------------------------------------------------------ exceptions and flags
    def open_exception(self, sid: int, kind: str, note: str, owner: int | None = None) -> None:
        if self.db.row("SELECT 1 AS x FROM exceptions WHERE shipment_id = ? AND kind = ? AND status = 'open'", [sid, kind]):
            return
        self.db.insert("exceptions", {"shipment_id": sid, "kind": kind, "opened": core.stamp(), "owner_id": owner, "note": note})

    def refresh_flags(self) -> int:
        """T18: flag late shipments and open one exception each."""
        n = 0
        for s in self.db.rows("SELECT id, eta, status, late, last_scan FROM shipments WHERE status IN ('created','picked_up','at_origin_hub','in_transit','at_dest_hub','out_for_delivery','failed_attempt','on_hold')"):
            late = 1 if core.is_late(s["eta"], s["status"]) else 0
            if late != s["late"]:
                self.db.update("shipments", s["id"], {"late": late})
            if late:
                self.open_exception(s["id"], "late", "Past the ETA " + s["eta"])
                n += 1
            if (core.now() - core.parse(s["last_scan"])).days >= core.LOST_DAYS:
                self.open_exception(s["id"], "lost", "No scan for 5 days")
        return n

    def exceptions(self, uid: int, status: str = "open") -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees exceptions.")
        self.refresh_flags()
        return self.db.rows("SELECT x.*, s.waybill, s.status AS ship_status, s.recipient_city, s.eta, u.name AS owner FROM exceptions x JOIN shipments s ON s.id = x.shipment_id LEFT JOIN users u ON u.id = x.owner_id WHERE x.status = ? ORDER BY x.opened DESC LIMIT 200", [status])

    def resolve_exception(self, uid: int, xid: int, note: str = "") -> None:
        self.need(self.is_staff(uid), "Only the hub team can resolve exceptions.")
        x = self.db.row("SELECT * FROM exceptions WHERE id = ?", [xid])
        self.need(x is not None and x["status"] == "open", "Exception not found or already resolved.")
        self.db.update("exceptions", xid, {"status": "resolved", "resolved": core.stamp(), "owner_id": uid, "note": (note.strip() or x["note"] if x else "")})
        self.log(uid, "Exception resolved", f"#{xid}", note)

    # ------------------------------------------------------------ return to sender (T19)
    def return_to_sender(self, uid: int, sid: int, note: str = "") -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team returns a shipment.")
        s = self.shipment(sid)
        self.need(s["status"] in ("failed_attempt", "on_hold"), "Only a failed or held shipment is returned.", "T19")
        self.need(s["return_of"] is None, "A return shipment is not returned again.", "T19")
        return self._make_return(uid, s, note)

    def _make_return(self, uid: int | None, s: dict[str, Any], note: str) -> dict[str, Any]:
        self.event(s["id"], "returned", note or "Returned to sender", s["dest_branch_id"], uid)
        n = int(self.db.value("SELECT COALESCE(MAX(id), 0) FROM shipments", [], 0)) + 1
        base_n = 480000000 + n * 7919 % 9000000 + n
        waybill = core.make_waybill(base_n)
        while self.db.row("SELECT 1 AS x FROM shipments WHERE waybill = ?", [waybill]):
            base_n += 1
            waybill = core.make_waybill(base_n)
        created = core.stamp()
        half = core.money(s["price_total"] / 2)
        tax = core.money(half - half / (1 + core.TAX_RATE))
        sv = self.db.row("SELECT * FROM service_levels WHERE id = ?", [s["service_id"]])
        eta = core.eta_for(core.now(), (sv["sla_days"] if sv else 3) + 1, 24, self.holidays()).isoformat()
        rid = self.db.insert("shipments", {
            "waybill": waybill, "customer_id": s["customer_id"], "service_id": s["service_id"], "sender_name": s["recipient_name"], "sender_phone": s["recipient_phone"], "sender_street": s["recipient_street"],
            "sender_city": s["recipient_city"], "sender_region": s["recipient_region"], "recipient_name": s["sender_name"], "recipient_phone": s["sender_phone"], "recipient_street": s["sender_street"],
            "recipient_city": s["sender_city"], "recipient_region": s["sender_region"], "origin_branch_id": s["dest_branch_id"], "dest_branch_id": s["origin_branch_id"], "zone": s["zone"],
            "category": s["category"], "description": "Return of " + s["waybill"], "pieces": s["pieces"], "actual_kg": s["actual_kg"], "volumetric_kg": s["volumetric_kg"], "chargeable_kg": s["chargeable_kg"],
            "declared_value": s["declared_value"], "cod_amount": 0, "created": created, "eta": eta, "otp": core.otp_for(waybill), "return_of": s["id"], "price_base": half - tax, "price_tax": tax, "price_total": half,
            "paid": 0 if self.user(s["customer_id"])["account_type"] == "account" else 1, "status": "at_origin_hub", "last_scan": created})
        self.db.insert("tracking_events", {"shipment_id": rid, "at": created, "status": "created", "title": "Return shipment created", "detail": "Return of " + s["waybill"], "branch_id": s["dest_branch_id"], "actor_id": uid})
        self.db.insert("tracking_events", {"shipment_id": rid, "at": created, "status": "at_origin_hub", "title": core.STAGE_TITLES["at_origin_hub"], "detail": "", "branch_id": s["dest_branch_id"], "actor_id": uid})
        for p in self.db.rows("SELECT * FROM parcels WHERE shipment_id = ?", [s["id"]]):
            self.db.insert("parcels", {"shipment_id": rid, "piece_no": p["piece_no"], "barcode": f"{waybill}-{p['piece_no']:02d}", "length_cm": p["length_cm"], "width_cm": p["width_cm"], "height_cm": p["height_cm"], "kg": p["kg"]})
        self.db.run("UPDATE exceptions SET status = 'resolved', resolved = ? WHERE shipment_id = ? AND status = 'open'", [created, s["id"]])
        self.notify(s["customer_id"], "Shipment returned to you", s["waybill"] + " comes back as " + waybill, f"c/shipment/{rid}")
        self.log(uid, "Return to sender", s["waybill"], waybill)
        return {"id": rid, "waybill": waybill, "price": half}

    # ------------------------------------------------------------ manifests (T10)
    def manifests(self, uid: int, status: str = "") -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees manifests.")
        sql = ("SELECT m.*, f.name AS from_name, t.name AS to_name, v.plate, (SELECT COUNT(*) FROM manifest_items i WHERE i.manifest_id = m.id) AS items, "
               "(SELECT COALESCE(SUM(s.chargeable_kg), 0) FROM manifest_items i JOIN shipments s ON s.id = i.shipment_id WHERE i.manifest_id = m.id) AS kg FROM manifests m "
               "JOIN branches f ON f.id = m.from_branch_id JOIN branches t ON t.id = m.to_branch_id LEFT JOIN vehicles v ON v.id = m.vehicle_id")
        if status:
            return self.db.rows(sql + " WHERE m.status = ? ORDER BY m.id DESC", [status])
        return self.db.rows(sql + " ORDER BY m.id DESC LIMIT 100")

    def manifest(self, uid: int, mid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team sees manifests.")
        m = next((x for x in self.manifests(uid) if x["id"] == mid), None)
        self.need(m is not None, "Manifest not found.")
        items = self.db.rows("SELECT s.id, s.waybill, s.status, s.chargeable_kg, s.recipient_city, s.pieces, s.fragile FROM manifest_items i JOIN shipments s ON s.id = i.shipment_id WHERE i.manifest_id = ? ORDER BY s.id", [mid])
        ready = []
        if m and m["status"] == "open":
            ready = self.db.rows("SELECT s.id, s.waybill, s.chargeable_kg, s.recipient_city FROM shipments s WHERE s.origin_branch_id = ? AND s.dest_branch_id = ? AND s.status = 'at_origin_hub' "
                                 "AND s.id NOT IN (SELECT shipment_id FROM manifest_items i JOIN manifests x ON x.id = i.manifest_id WHERE x.status != 'arrived') ORDER BY s.id LIMIT 60", [m["from_branch_id"], m["to_branch_id"]])
        return {"manifest": m, "items": items, "ready": ready}

    def create_manifest(self, uid: int, from_id: int, to_id: int, vehicle_id: int | None) -> int:
        self.need(self.is_staff(uid), "Only the hub team creates manifests.")
        self.need(from_id != to_id, "Origin and destination must differ.", "T10")
        self.branch(from_id)
        self.branch(to_id)
        n = int(self.db.value("SELECT COUNT(*) FROM manifests", [], 0)) + 1
        code = "MF-%s-%04d" % (core.today().strftime("%y%m%d"), n)
        mid = self.db.insert("manifests", {"code": code, "from_branch_id": from_id, "to_branch_id": to_id, "vehicle_id": vehicle_id, "created": core.stamp(), "created_by": uid})
        self.log(uid, "Manifest created", code)
        return mid

    def _open_manifest(self, mid: int) -> dict[str, Any]:
        m = self.db.row("SELECT * FROM manifests WHERE id = ?", [mid])
        self.need(m is not None, "Manifest not found.")
        assert m is not None
        return m

    def manifest_add(self, uid: int, mid: int, code: str) -> None:
        self.need(self.is_staff(uid), "Only the hub team edits manifests.")
        m = self._open_manifest(mid)
        self.need(m["status"] == "open", "A sealed manifest is locked.", "T10")
        s = self.by_waybill(code)
        self.need(s["status"] == "at_origin_hub", "Only a parcel that is at its origin facility can be loaded.", "T10")
        self.need(s["origin_branch_id"] == m["from_branch_id"] and s["dest_branch_id"] == m["to_branch_id"], "This parcel does not travel on this lane.", "T10")
        self.need(not self.db.row("SELECT 1 AS x FROM manifest_items i JOIN manifests x ON x.id = i.manifest_id WHERE i.shipment_id = ? AND x.status != 'arrived'", [s["id"]]), "The parcel is already on a manifest.", "T10")
        if m["vehicle_id"]:
            v = self.db.row("SELECT capacity_kg FROM vehicles WHERE id = ?", [m["vehicle_id"]])
            load = float(self.db.value("SELECT COALESCE(SUM(s.chargeable_kg), 0) FROM manifest_items i JOIN shipments s ON s.id = i.shipment_id WHERE i.manifest_id = ?", [mid], 0.0))
            self.need(v is None or load + s["chargeable_kg"] <= v["capacity_kg"], "The vehicle is full.", "T10")
        self.db.run("INSERT INTO manifest_items (manifest_id, shipment_id) VALUES (?, ?)", [mid, s["id"]])

    def manifest_remove(self, uid: int, mid: int, sid: int) -> None:
        self.need(self.is_staff(uid), "Only the hub team edits manifests.")
        self.need(self._open_manifest(mid)["status"] == "open", "A sealed manifest is locked.", "T10")
        self.db.run("DELETE FROM manifest_items WHERE manifest_id = ? AND shipment_id = ?", [mid, sid])

    def manifest_seal(self, uid: int, mid: int) -> None:
        self.need(self.is_staff(uid), "Only the hub team seals manifests.")
        m = self._open_manifest(mid)
        self.need(m["status"] == "open", "This manifest is already sealed.", "T10")
        self.need(self.db.value("SELECT COUNT(*) FROM manifest_items WHERE manifest_id = ?", [mid], 0) > 0, "An empty manifest cannot be sealed.", "T10")
        self.db.update("manifests", mid, {"status": "sealed", "sealed_at": core.stamp()})
        self.log(uid, "Manifest sealed", m["code"])

    def manifest_depart(self, uid: int, mid: int) -> None:
        self.need(self.is_staff(uid), "Only the hub team dispatches manifests.")
        m = self._open_manifest(mid)
        self.need(m["status"] == "sealed", "Seal the manifest before it departs.", "T10")
        for it in self.db.rows("SELECT shipment_id FROM manifest_items WHERE manifest_id = ?", [mid]):
            self.step(it["shipment_id"], "in_transit", "Linehaul " + m["code"], m["from_branch_id"], uid)
        self.db.update("manifests", mid, {"status": "departed"})
        self.log(uid, "Manifest departed", m["code"])

    def manifest_arrive(self, uid: int, mid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team receives manifests.")
        m = self._open_manifest(mid)
        self.need(m["status"] == "departed", "Only a departed manifest can arrive.", "T10")
        n = 0
        for it in self.db.rows("SELECT shipment_id FROM manifest_items WHERE manifest_id = ?", [mid]):
            self.step(it["shipment_id"], "at_dest_hub", "Linehaul " + m["code"], m["to_branch_id"], uid)
            n += 1
        self.db.update("manifests", mid, {"status": "arrived", "arrived_at": core.stamp()})
        self.log(uid, "Manifest arrived", m["code"], f"{n} parcels")
        return {"parcels": n}

    # ------------------------------------------------------------ routes (T11)
    def ready_for_delivery(self, branch_id: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT s.id, s.waybill, s.recipient_name, s.recipient_street, s.recipient_city, s.chargeable_kg, s.cod_amount, s.eta, s.status, s.attempts FROM shipments s WHERE s.dest_branch_id = ? "
                            "AND ((s.status IN ('at_dest_hub','failed_attempt') ) OR (s.status = 'at_origin_hub' AND s.origin_branch_id = s.dest_branch_id)) "
                            "AND s.id NOT IN (SELECT shipment_id FROM route_stops st JOIN routes r ON r.id = st.route_id WHERE st.status = 'pending' AND st.shipment_id IS NOT NULL AND r.status != 'closed') ORDER BY s.eta, s.id", [branch_id])

    def routes(self, uid: int, day: str = "") -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team plans routes.")
        day = day or core.today().isoformat()
        rows = self.db.rows("SELECT r.*, u.name AS driver, u.color, b.name AS branch, v.plate, v.capacity_kg, v.kind AS vehicle_kind FROM routes r JOIN users u ON u.id = r.driver_id JOIN branches b ON b.id = r.branch_id LEFT JOIN vehicles v ON v.id = r.vehicle_id WHERE r.on_date = ? ORDER BY r.id", [day])
        for r in rows:
            r["stops"] = int(self.db.value("SELECT COUNT(*) FROM route_stops WHERE route_id = ?", [r["id"]], 0))
            r["done"] = int(self.db.value("SELECT COUNT(*) FROM route_stops WHERE route_id = ? AND status = 'done'", [r["id"]], 0))
            r["failed"] = int(self.db.value("SELECT COUNT(*) FROM route_stops WHERE route_id = ? AND status = 'failed'", [r["id"]], 0))
            r["kg"] = float(self.db.value("SELECT COALESCE(SUM(s.chargeable_kg), 0) FROM route_stops st JOIN shipments s ON s.id = st.shipment_id WHERE st.route_id = ?", [r["id"]], 0.0))
        return rows

    def create_route(self, uid: int, driver_id: int, day: str) -> int:
        self.need(self.is_staff(uid), "Only the hub team plans routes.")
        d = self.user(driver_id)
        self.need(d["role"] == "driver" and d["active"] == 1, "Choose an active driver.", "T11")
        self.need(core.pday(day) >= core.today(), "A route is planned for today or later.", "T11")
        self.need(not self.db.row("SELECT 1 AS x FROM routes WHERE driver_id = ? AND on_date = ?", [driver_id, day]), "This driver already has a route that day.", "T11")
        rid = self.db.insert("routes", {"driver_id": driver_id, "branch_id": d["branch_id"], "vehicle_id": d["vehicle_id"], "on_date": day})
        self.log(uid, "Route created", f"#{rid}", d["name"])
        return rid

    def route_detail(self, uid: int, rid: int) -> dict[str, Any]:
        r = self.db.row("SELECT r.*, u.name AS driver, b.name AS branch, v.plate, v.capacity_kg FROM routes r JOIN users u ON u.id = r.driver_id JOIN branches b ON b.id = r.branch_id LEFT JOIN vehicles v ON v.id = r.vehicle_id WHERE r.id = ?", [rid])
        self.need(r is not None, "Route not found.")
        assert r is not None
        self.need(self.is_staff(uid) or r["driver_id"] == uid, "This is not your route.")
        stops = self.db.rows("SELECT st.*, s.waybill, s.recipient_name, s.recipient_phone, s.recipient_street, s.recipient_city, s.chargeable_kg, s.cod_amount, s.fragile, s.attempts, s.status AS ship_status, "
                             "p.street AS p_street, p.city AS p_city, p.slot AS p_slot, p.parcels AS p_parcels, c.name AS p_customer FROM route_stops st LEFT JOIN shipments s ON s.id = st.shipment_id "
                             "LEFT JOIN pickups p ON p.id = st.pickup_id LEFT JOIN users c ON c.id = p.customer_id WHERE st.route_id = ? ORDER BY st.seq", [rid])
        return {"route": r, "stops": stops, "ready": self.ready_for_delivery(r["branch_id"]) if self.is_staff(uid) else [], "pickups": self.db.rows(
            "SELECT p.*, c.name AS customer FROM pickups p JOIN users c ON c.id = p.customer_id WHERE p.branch_id = ? AND p.on_date = ? AND p.status = 'requested'", [r["branch_id"], r["on_date"]]) if self.is_staff(uid) else []}

    def route_add(self, uid: int, rid: int, code: str = "", pickup: int | None = None) -> None:
        self.need(self.is_staff(uid), "Only the hub team plans routes.")
        r = self.db.row("SELECT * FROM routes WHERE id = ?", [rid])
        self.need(r is not None and r["status"] in ("planned", "started"), "Stops can be added until the route is closed.", "T11")
        assert r is not None
        count = int(self.db.value("SELECT COUNT(*) FROM route_stops WHERE route_id = ?", [rid], 0))
        self.need(count < core.ROUTE_STOPS, "A route holds at most 40 stops.", "T11")
        seq = count + 1
        if pickup:
            p = self.db.row("SELECT * FROM pickups WHERE id = ?", [pickup])
            self.need(p is not None and p["status"] == "requested" and p["branch_id"] == r["branch_id"], "This pickup is not available for the route.", "T11")
            assert p is not None
            self.db.insert("route_stops", {"route_id": rid, "seq": seq, "kind": "pickup", "pickup_id": pickup})
            self.db.update("pickups", pickup, {"status": "assigned", "driver_id": r["driver_id"]})
            return
        s = self.by_waybill(code)
        self.need(s["dest_branch_id"] == r["branch_id"], "This parcel belongs to another delivery branch.", "T11")
        self.need(s["status"] in ("at_dest_hub", "failed_attempt") or (s["status"] == "at_origin_hub" and s["origin_branch_id"] == s["dest_branch_id"]), "The parcel is not ready for delivery.", "T11")
        self.need(not self.db.row("SELECT 1 AS x FROM route_stops st JOIN routes x ON x.id = st.route_id WHERE st.shipment_id = ? AND st.status = 'pending' AND x.status != 'closed'", [s["id"]]), "The parcel is already on an open route.", "T11")
        if r["vehicle_id"]:
            v = self.db.row("SELECT capacity_kg FROM vehicles WHERE id = ?", [r["vehicle_id"]])
            load = float(self.db.value("SELECT COALESCE(SUM(s.chargeable_kg), 0) FROM route_stops st JOIN shipments s ON s.id = st.shipment_id WHERE st.route_id = ?", [rid], 0.0))
            self.need(v is None or load + s["chargeable_kg"] <= v["capacity_kg"], "The vehicle capacity is reached.", "T11")
        self.db.insert("route_stops", {"route_id": rid, "seq": seq, "kind": "delivery", "shipment_id": s["id"]})
        if r["status"] == "started":
            self.step(s["id"], "out_for_delivery", "Added to the route of " + self.user(r["driver_id"])["name"], r["branch_id"], uid)

    def route_remove(self, uid: int, rid: int, stop: int) -> None:
        self.need(self.is_staff(uid), "Only the hub team plans routes.")
        r = self.db.row("SELECT status FROM routes WHERE id = ?", [rid])
        self.need(r is not None and r["status"] == "planned", "Stops can be removed while the route is planned.", "T11")
        st = self.db.row("SELECT * FROM route_stops WHERE id = ? AND route_id = ?", [stop, rid])
        self.need(st is not None, "Stop not found.")
        assert st is not None
        if st["pickup_id"]:
            self.db.update("pickups", st["pickup_id"], {"status": "requested", "driver_id": None})
        self.db.run("DELETE FROM route_stops WHERE id = ?", [stop])
        for i, x in enumerate(self.db.rows("SELECT id FROM route_stops WHERE route_id = ? ORDER BY seq", [rid]), start=1):
            self.db.update("route_stops", x["id"], {"seq": i})

    def auto_plan(self, uid: int, branch_id: int, day: str) -> dict[str, Any]:
        """Fill the planned routes of a branch: nearest ETA first, spread over drivers, within capacity (T11)."""
        self.need(self.is_staff(uid), "Only the hub team plans routes.")
        drivers = self.db.rows("SELECT id FROM users WHERE role = 'driver' AND active = 1 AND branch_id = ?", [branch_id])
        self.need(bool(drivers), "This branch has no driver.", "T11")
        routes = []
        for d in drivers:
            row = self.db.row("SELECT id FROM routes WHERE driver_id = ? AND on_date = ?", [d["id"], day])
            routes.append(row["id"] if row else self.create_route(uid, d["id"], day))
        added = 0
        for i, s in enumerate(self.ready_for_delivery(branch_id)):
            for k in range(len(routes)):
                rid = routes[(i + k) % len(routes)]
                try:
                    self.route_add(uid, rid, s["waybill"])
                    added += 1
                    break
                except Exception:
                    continue
        for p in self.db.rows("SELECT id FROM pickups WHERE branch_id = ? AND on_date = ? AND status = 'requested'", [branch_id, day]):
            try:
                self.route_add(uid, routes[0], "", p["id"])
            except Exception:
                pass
        self.log(uid, "Routes planned", day, f"{added} stops")
        return {"routes": len(routes), "stops": added}

    # ------------------------------------------------------------ network and dashboard
    def hub_dashboard(self, uid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team sees the dashboard.")
        self.refresh_flags()
        today = core.today().isoformat()
        c = lambda sql, a=(): int(self.db.value(sql, a, 0))  # noqa: E731
        by_status = {r["status"]: r["n"] for r in self.db.rows("SELECT status, COUNT(*) AS n FROM shipments GROUP BY status")}
        trend = []
        for i in range(13, -1, -1):
            d = (core.today() - timedelta(days=i)).isoformat()
            trend.append({"label": d[5:], "value": c("SELECT COUNT(*) FROM shipments WHERE created LIKE ?", [d + "%"])})
        deliv = c("SELECT COUNT(*) FROM shipments WHERE status = 'delivered'")
        on_time = c("SELECT COUNT(*) FROM shipments WHERE status = 'delivered' AND substr(delivered_at, 1, 10) <= eta")
        kpi = {"active": c("SELECT COUNT(*) FROM shipments WHERE status IN ('created','picked_up','at_origin_hub','in_transit','at_dest_hub','out_for_delivery','failed_attempt','on_hold')"),
               "today_created": c("SELECT COUNT(*) FROM shipments WHERE created LIKE ?", [today + "%"]), "out": by_status.get("out_for_delivery", 0), "delivered_today": c("SELECT COUNT(*) FROM shipments WHERE delivered_at LIKE ?", [today + "%"]),
               "late": c("SELECT COUNT(*) FROM shipments WHERE late = 1"), "exceptions": c("SELECT COUNT(*) FROM exceptions WHERE status = 'open'"), "on_time_pct": round(on_time * 100 / deliv, 1) if deliv else 0,
               "cod_held": float(self.db.value("SELECT COALESCE(SUM(amount), 0) FROM cod_collections WHERE remittance_id IS NULL", [], 0.0)), "open_claims": c("SELECT COUNT(*) FROM claims WHERE status IN ('open','investigating')"),
               "pickups_today": c("SELECT COUNT(*) FROM pickups WHERE on_date = ? AND status IN ('requested','assigned')", [today])}
        flow = [{"label": k.replace("_", " "), "value": by_status.get(k, 0)} for k in ("created", "picked_up", "at_origin_hub", "in_transit", "at_dest_hub", "out_for_delivery", "failed_attempt", "on_hold", "delivered", "returned")]
        lanes = self.db.rows("SELECT f.name AS a, t.name AS b, COUNT(*) AS n FROM shipments s JOIN branches f ON f.id = s.origin_branch_id JOIN branches t ON t.id = s.dest_branch_id WHERE s.status NOT IN ('delivered','cancelled','returned') AND s.origin_branch_id != s.dest_branch_id GROUP BY s.origin_branch_id, s.dest_branch_id ORDER BY n DESC LIMIT 6")
        return {"kpi": kpi, "trend": trend, "flow": flow, "lanes": lanes, "manifests": self.manifests(uid, "open")[:5] + self.manifests(uid, "departed")[:5]}

    def network(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees the network.")
        rows = self.db.rows("SELECT b.*, (SELECT COUNT(*) FROM shipments s WHERE s.status = 'at_origin_hub' AND s.origin_branch_id = b.id) AS at_origin, (SELECT COUNT(*) FROM shipments s WHERE s.status = 'at_dest_hub' AND s.dest_branch_id = b.id) AS at_dest, "
                            "(SELECT COUNT(*) FROM shipments s WHERE s.status = 'out_for_delivery' AND s.dest_branch_id = b.id) AS out, (SELECT COUNT(*) FROM users u WHERE u.role = 'driver' AND u.branch_id = b.id AND u.active = 1) AS drivers, "
                            "(SELECT COUNT(*) FROM vehicles v WHERE v.branch_id = b.id AND v.active = 1) AS vehicles FROM branches b ORDER BY b.kind, b.name")
        return rows
