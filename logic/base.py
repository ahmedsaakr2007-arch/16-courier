"""Shared helpers for the ParcelWay logic mixins."""

from __future__ import annotations

from typing import Any

from data.database import Database
from logic import core
from logic.exceptions import ValidationError


class BaseMixin:
    db: Database

    def need(self, ok: bool, message: str, rule: str | None = None) -> None:
        if not ok:
            raise ValidationError(message, rule)

    def log(self, actor: int | None, action: str, subject: str = "", detail: str = "") -> None:
        self.db.insert("activity_log", {"at": core.stamp(), "actor_id": actor, "action": action, "subject": subject, "detail": detail})

    def notify(self, user_id: int, title: str, body: str = "", link: str = "") -> None:
        self.db.insert("notifications", {"user_id": user_id, "title": title, "body": body, "link": link, "created": core.stamp(), "read": 0})

    def setting(self, key: str, default: str = "") -> str:
        return str(self.db.value("SELECT value FROM settings WHERE key = ?", [key], default))

    def user(self, uid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM users WHERE id = ?", [uid])
        self.need(row is not None, "Person not found.")
        assert row is not None
        return row

    def role(self, uid: int) -> str:
        return str(self.db.value("SELECT role FROM users WHERE id = ?", [uid], ""))

    def is_staff(self, uid: int) -> bool:
        return self.role(uid) in ("hub", "admin")

    def is_admin(self, uid: int) -> bool:
        return self.role(uid) == "admin"

    def is_driver(self, uid: int) -> bool:
        return self.role(uid) == "driver"

    def holidays(self) -> set[str]:
        return {r["on_date"] for r in self.db.rows("SELECT on_date FROM holidays")}

    def shipment(self, sid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM shipments WHERE id = ?", [sid])
        self.need(row is not None, "Shipment not found.")
        assert row is not None
        return row

    def by_waybill(self, code: str) -> dict[str, Any]:
        c = core.norm_waybill(code)
        self.need(core.valid_waybill(c), "This is not a valid waybill number.", "T1")
        row = self.db.row("SELECT * FROM shipments WHERE waybill = ?", [c])
        self.need(row is not None, "No shipment with this waybill.")
        assert row is not None
        return row

    def can_see(self, uid: int, s: dict[str, Any]) -> bool:
        if self.is_staff(uid):
            return True
        if self.is_driver(uid):
            return bool(self.db.row("SELECT 1 AS x FROM route_stops st JOIN routes r ON r.id = st.route_id WHERE st.shipment_id = ? AND r.driver_id = ?", [s["id"], uid]))
        return s["customer_id"] == uid

    def branch(self, bid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM branches WHERE id = ?", [bid])
        self.need(row is not None, "Branch not found.")
        assert row is not None
        return row

    def branch_for(self, city: str, region: str) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM branches WHERE city = ? AND active = 1 ORDER BY kind DESC LIMIT 1", [city])
        if row is None:
            row = self.db.row("SELECT * FROM branches WHERE region = ? AND active = 1 ORDER BY kind DESC, id LIMIT 1", [region])
        self.need(row is not None, "We do not serve this area yet.")
        assert row is not None
        return row

    def event(self, sid: int, status: str, detail: str = "", branch_id: int | None = None, actor: int | None = None, title: str = "", move: bool = True) -> None:
        """T8: one tracking event; changes the shipment status unless move is false."""
        at = core.stamp()
        b = self.db.row("SELECT lat, lon FROM branches WHERE id = ?", [branch_id]) if branch_id else None
        self.db.insert("tracking_events", {"shipment_id": sid, "at": at, "status": status, "title": title or core.STAGE_TITLES.get(status, status), "detail": detail, "branch_id": branch_id,
                                           "actor_id": actor, "lat": b["lat"] if b else None, "lon": b["lon"] if b else None})
        vals: dict[str, Any] = {"last_scan": at}
        if move:
            vals["status"] = status
        self.db.update("shipments", sid, vals)

    def step(self, sid: int, nxt: str, detail: str = "", branch_id: int | None = None, actor: int | None = None) -> None:
        s = self.shipment(sid)
        self.need(core.can_move(s["status"], nxt), f"A shipment that is {s['status'].replace('_', ' ')} cannot go to {nxt.replace('_', ' ')}.", "T8")
        self.event(sid, nxt, detail, branch_id, actor)
