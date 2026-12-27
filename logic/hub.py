"""ParcelWayHub: one object that the web routes call. Business rules sit in the mixins and in core.py."""

from __future__ import annotations

from typing import Any

from data.database import Database
from logic import core
from logic.billing import BillingMixin


class ParcelWayHub(BillingMixin):
    def __init__(self, db: Database):
        self.db = db

    def who(self) -> dict[str, Any]:
        users = self.db.rows("SELECT id, name, role, title, color, company, account_type FROM users WHERE active = 1 ORDER BY id")
        return {"customers": [u for u in users if u["role"] == "customer"], "drivers": [u for u in users if u["role"] == "driver"], "hub": [u for u in users if u["role"] == "hub"], "admins": [u for u in users if u["role"] == "admin"]}

    def lookups(self) -> dict[str, Any]:
        return {"services": self.db.rows("SELECT * FROM service_levels ORDER BY sla_days"), "branches": self.db.rows("SELECT id, code, name, city, region, kind, lat, lon FROM branches WHERE active = 1 ORDER BY kind DESC, name"),
                "vehicles": self.db.rows("SELECT * FROM vehicles WHERE active = 1 ORDER BY plate"), "regions": core.REGIONS, "categories": core.CATEGORIES, "slots": core.SLOTS, "fail_reasons": core.FAIL_REASONS,
                "cities": self.db.rows("SELECT DISTINCT city, region FROM branches ORDER BY city"), "settings": {k: self.setting(k) for k in ("company", "phone", "support_email")},
                "now": core.stamp(), "tax": core.TAX_RATE, "limits": {"kg": core.MAX_KG, "side": core.MAX_SIDE, "value": core.MAX_VALUE, "cod": core.MAX_COD}}

    def search(self, uid: int, q: str) -> dict[str, Any]:
        like = f"%{q.strip()}%"
        if self.is_staff(uid):
            ships = self.db.rows("SELECT id, waybill, status, recipient_name, recipient_city FROM shipments WHERE waybill LIKE ? OR recipient_name LIKE ? OR recipient_phone LIKE ? ORDER BY id DESC LIMIT 10", [like, like, like])
            people = self.db.rows("SELECT id, name, company, phone FROM users WHERE role = 'customer' AND (name LIKE ? OR company LIKE ? OR phone LIKE ?) LIMIT 6", [like, like, like])
        elif self.is_driver(uid):
            ships = self.db.rows("SELECT s.id, s.waybill, s.status, s.recipient_name, s.recipient_city FROM shipments s JOIN route_stops st ON st.shipment_id = s.id JOIN routes r ON r.id = st.route_id WHERE r.driver_id = ? AND (s.waybill LIKE ? OR s.recipient_name LIKE ?) LIMIT 10", [uid, like, like])
            people = []
        else:
            ships = self.db.rows("SELECT id, waybill, status, recipient_name, recipient_city FROM shipments WHERE customer_id = ? AND (waybill LIKE ? OR recipient_name LIKE ? OR description LIKE ?) ORDER BY id DESC LIMIT 10", [uid, like, like, like])
            people = []
        return {"shipments": ships, "people": people}

    def notifications(self, uid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 40", [uid])

    def read_all(self, uid: int) -> dict[str, Any]:
        self.db.run("UPDATE notifications SET read = 1 WHERE user_id = ?", [uid])
        return {"ok": True}

    def hub_today(self, uid: int) -> dict[str, Any]:
        """Counter view: parcels to scan in, parcels to send out, pickups waiting."""
        self.need(self.is_staff(uid), "Only the hub team sees this.")
        b = self.user(uid).get("branch_id")
        where = "AND origin_branch_id = ?" if b else ""
        arg = [b] if b else []
        return {"to_receive": self.db.rows(f"SELECT id, waybill, recipient_city, chargeable_kg, status FROM shipments WHERE status = 'created' {where} ORDER BY id LIMIT 30", arg),
                "to_receive_total": int(self.db.value(f"SELECT COUNT(*) FROM shipments WHERE status = 'created' {where}", arg, 0)),
                "ready": self.db.rows(f"SELECT id, waybill, recipient_city, chargeable_kg FROM shipments WHERE status = 'at_origin_hub' AND origin_branch_id != dest_branch_id {where} ORDER BY id LIMIT 30", arg),
                "ready_total": int(self.db.value(f"SELECT COUNT(*) FROM shipments WHERE status = 'at_origin_hub' AND origin_branch_id != dest_branch_id {where}", arg, 0)),
                "pickups": [p for p in self.my_pickups(uid) if p["status"] in ("requested", "assigned") and p["on_date"] >= core.today().isoformat()][:12],
                "branch": self.branch(b) if b else None}

    def coverage(self) -> dict[str, Any]:
        """Front-page facts, read from the network and the rate card. No claim here is written by hand."""
        rows = self.db.rows("SELECT city, region FROM branches WHERE active = 1 ORDER BY region, city")
        regions: list[dict[str, Any]] = []
        for r in rows:
            hit = next((x for x in regions if x["region"] == r["region"]), None)
            if hit is None:
                hit = {"region": r["region"], "cities": []}
                regions.append(hit)
            hit["cities"].append(r["city"])
        services = self.db.rows("SELECT code, name, sla_days, cutoff_hour, note FROM service_levels ORDER BY sla_days, multiplier DESC")
        cod = bool(self.db.value("SELECT COUNT(*) FROM pragma_table_info('shipments') WHERE name = 'cod_amount'", [], 0))
        return {"branches": len(rows), "regions": regions, "services": services, "cod": cod}
