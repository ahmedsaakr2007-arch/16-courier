"""Invoices, claims, reports and admin screens."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from logic import core
from logic.delivery import DeliveryMixin


class BillingMixin(DeliveryMixin):
    # ------------------------------------------------------------ invoices (T17)
    def generate_invoices(self, uid: int, period: str = "") -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team issues invoices.")
        period = period or core.today().strftime("%Y-%m")
        made = 0
        for c in self.db.rows("SELECT id, name FROM users WHERE role = 'customer' AND account_type = 'account'"):
            rows = self.db.rows("SELECT * FROM shipments WHERE customer_id = ? AND invoice_id IS NULL AND paid = 0 AND status != 'cancelled' AND created LIKE ?", [c["id"], period + "%"])
            if not rows:
                continue
            sub = core.money(sum(r["price_total"] - r["price_tax"] for r in rows))
            tax = core.money(sum(r["price_tax"] for r in rows))
            number = "INV-%s-%03d" % (period.replace("-", ""), c["id"])
            if self.db.row("SELECT 1 AS x FROM invoices WHERE number = ?", [number]):
                continue
            iid = self.db.insert("invoices", {"number": number, "customer_id": c["id"], "kind": "monthly", "period": period, "issued": core.today().isoformat(),
                                              "due": (core.today() + timedelta(days=15)).isoformat(), "subtotal": sub, "tax": tax, "total": core.money(sub + tax)})
            for r in rows:
                self.db.insert("invoice_lines", {"invoice_id": iid, "shipment_id": r["id"], "description": f"{r['waybill']} {r['sender_city']} to {r['recipient_city']} ({r['chargeable_kg']} kg)", "amount": core.money(r["price_total"] - r["price_tax"])})
                self.db.update("shipments", r["id"], {"invoice_id": iid})
            self.notify(c["id"], "New invoice", number, "c/invoices")
            made += 1
        self.log(uid, "Invoices generated", period, f"{made}")
        return {"invoices": made}

    def invoices(self, uid: int, status: str = "", customer: int | None = None) -> list[dict[str, Any]]:
        where, args = [], []
        if self.is_staff(uid):
            if customer:
                where.append("i.customer_id = ?")
                args.append(customer)
        else:
            where.append("i.customer_id = ?")
            args.append(uid)
        if status:
            where.append("i.status = ?")
            args.append(status)
        sql = "SELECT i.*, u.name AS customer, u.company FROM invoices i JOIN users u ON u.id = i.customer_id"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return self.db.rows(sql + " ORDER BY i.id DESC LIMIT 150", args)

    def invoice(self, uid: int, iid: int) -> dict[str, Any]:
        i = self.db.row("SELECT i.*, u.name AS customer, u.company, u.email FROM invoices i JOIN users u ON u.id = i.customer_id WHERE i.id = ?", [iid])
        self.need(i is not None and (self.is_staff(uid) or i["customer_id"] == uid), "Invoice not found.")
        assert i is not None
        return {"invoice": i, "lines": self.db.rows("SELECT l.*, s.waybill FROM invoice_lines l LEFT JOIN shipments s ON s.id = l.shipment_id WHERE l.invoice_id = ?", [iid])}

    def pay_invoice(self, uid: int, iid: int, method: str) -> dict[str, Any]:
        i = self.db.row("SELECT * FROM invoices WHERE id = ?", [iid])
        self.need(i is not None and (self.is_staff(uid) or i["customer_id"] == uid), "Invoice not found.")
        assert i is not None
        self.need(i["status"] == "open", "Only an open invoice can be paid.", "T17")
        self.need(method in ("Card", "Bank transfer", "Cash", "Wallet"), "Choose a payment method.")
        self.db.update("invoices", iid, {"status": "paid", "paid_on": core.today().isoformat(), "method": method})
        self.db.run("UPDATE shipments SET paid = 1 WHERE invoice_id = ?", [iid])
        self.log(uid, "Invoice paid", i["number"], method)
        return {"paid": i["total"]}

    def void_invoice(self, uid: int, iid: int) -> None:
        self.need(self.is_admin(uid), "Only an admin voids an invoice.", "T17")
        i = self.db.row("SELECT * FROM invoices WHERE id = ?", [iid])
        self.need(i is not None and i["status"] == "open", "A paid invoice is locked.", "T17")
        self.db.update("invoices", iid, {"status": "void"})
        self.db.run("UPDATE shipments SET invoice_id = NULL WHERE invoice_id = ?", [iid])
        self.log(uid, "Invoice voided", str(iid))

    def account_summary(self, uid: int) -> dict[str, Any]:
        u = self.user(uid)
        return {"limit": u["credit_limit"], "used": self.unpaid_total(uid), "type": u["account_type"], "company": u["company"]}

    # ------------------------------------------------------------ claims (T16)
    def open_claim(self, uid: int, sid: int, kind: str, amount: float, description: str) -> int:
        s = self.shipment(sid)
        self.need(s["customer_id"] == uid or self.is_staff(uid), "This is not your shipment.")
        self.need(kind in ("lost", "damaged", "delay"), "Choose the claim type.", "T16")
        self.need(len(description.strip()) >= 10, "Describe what happened (at least 10 characters).", "T16")
        self.need(not self.db.row("SELECT 1 AS x FROM claims WHERE shipment_id = ?", [sid]), "This shipment already has a claim.", "T16")
        why = core.claim_window(kind, s["status"], s["last_scan"], s["delivered_at"], s["eta"])
        self.need(not why, why, "T16")
        cap = core.money(s["price_total"]) if kind == "delay" else core.money(max(s["declared_value"], 0))
        self.need(amount > 0 and amount <= cap + 0.005, f"The claim can be up to {cap:.2f}.", "T16")
        cid = self.db.insert("claims", {"shipment_id": sid, "customer_id": s["customer_id"], "kind": kind, "amount": core.money(amount), "description": description.strip(), "created": core.stamp()})
        for h in self.db.rows("SELECT id FROM users WHERE role IN ('hub','admin') AND active = 1 LIMIT 3"):
            self.notify(h["id"], "New claim", f"{s['waybill']} ({kind})", "h/claims")
        self.log(uid, "Claim opened", s["waybill"], kind)
        return cid

    def claims(self, uid: int, status: str = "") -> list[dict[str, Any]]:
        sql = "SELECT c.*, s.waybill, s.declared_value, u.name AS customer FROM claims c JOIN shipments s ON s.id = c.shipment_id JOIN users u ON u.id = c.customer_id"
        where, args = [], []
        if not self.is_staff(uid):
            where.append("c.customer_id = ?")
            args.append(uid)
        if status:
            where.append("c.status = ?")
            args.append(status)
        if where:
            sql += " WHERE " + " AND ".join(where)
        return self.db.rows(sql + " ORDER BY c.id DESC LIMIT 150", args)

    def decide_claim(self, uid: int, cid: int, decision: str, note: str = "", amount: float | None = None) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team decides claims.")
        c = self.db.row("SELECT * FROM claims WHERE id = ?", [cid])
        self.need(c is not None, "Claim not found.")
        assert c is not None
        self.need(decision in ("investigating", "approved", "rejected", "paid"), "Choose a decision.")
        flow = {"open": ["investigating", "approved", "rejected"], "investigating": ["approved", "rejected"], "approved": ["paid"]}
        self.need(decision in flow.get(c["status"], []), f"A claim that is {c['status']} cannot become {decision}.", "T16")
        vals: dict[str, Any] = {"status": decision, "decided_by": uid, "decision_note": note.strip() or c["decision_note"]}
        if decision == "approved":
            self.need(note.strip() != "", "Write a decision note.", "T16")
            pay = core.money(amount if amount is not None else c["amount"])
            self.need(0 < pay <= c["amount"] + 0.005, "The payout cannot be above the claim.", "T16")
            vals["paid_amount"] = pay
        if decision == "rejected":
            self.need(note.strip() != "", "Write the reason for rejecting.", "T16")
        if decision == "paid":
            self.db.insert("invoices", {"number": "CLM-%d" % cid, "customer_id": c["customer_id"], "kind": "claim", "period": core.today().strftime("%Y-%m"), "issued": core.today().isoformat(), "due": core.today().isoformat(),
                                        "subtotal": c["paid_amount"], "tax": 0, "total": c["paid_amount"], "status": "paid", "paid_on": core.today().isoformat(), "method": "Bank transfer"})
        self.db.update("claims", cid, vals)
        self.notify(c["customer_id"], "Claim " + decision, note.strip()[:60], "c/claims")
        self.log(uid, "Claim " + decision, f"#{cid}", note)
        return {"status": decision}

    # ------------------------------------------------------------ reports
    def reports(self, uid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team sees reports.")
        rows = lambda sql, a=(): self.db.rows(sql, a)  # noqa: E731
        by_service = rows("SELECT sv.name AS label, COUNT(*) AS value FROM shipments s JOIN service_levels sv ON sv.id = s.service_id GROUP BY sv.id ORDER BY value DESC")
        by_zone = rows("SELECT 'Zone ' || zone AS label, COUNT(*) AS value FROM shipments GROUP BY zone ORDER BY zone")
        revenue = rows("SELECT substr(created, 1, 7) AS label, ROUND(SUM(price_total), 2) AS value FROM shipments WHERE status != 'cancelled' GROUP BY 1 ORDER BY 1 DESC LIMIT 6")
        fails = rows("SELECT reason AS label, COUNT(*) AS value FROM delivery_attempts WHERE outcome = 'failed' GROUP BY reason ORDER BY value DESC")
        drivers = rows("SELECT u.name AS driver, SUM(CASE WHEN a.outcome = 'delivered' THEN 1 ELSE 0 END) AS delivered, SUM(CASE WHEN a.outcome = 'failed' THEN 1 ELSE 0 END) AS failed FROM delivery_attempts a JOIN users u ON u.id = a.driver_id GROUP BY u.id ORDER BY delivered DESC")
        for d in drivers:
            t = d["delivered"] + d["failed"]
            d["success_pct"] = round(d["delivered"] * 100 / t, 1) if t else 0
        sla = rows("SELECT sv.name AS service, COUNT(*) AS delivered, SUM(CASE WHEN substr(s.delivered_at, 1, 10) <= s.eta THEN 1 ELSE 0 END) AS on_time FROM shipments s JOIN service_levels sv ON sv.id = s.service_id WHERE s.status = 'delivered' GROUP BY sv.id")
        for r in sla:
            r["on_time_pct"] = round(r["on_time"] * 100 / r["delivered"], 1) if r["delivered"] else 0
        top = rows("SELECT u.name AS customer, u.company, COUNT(*) AS shipments, ROUND(SUM(s.price_total), 2) AS revenue FROM shipments s JOIN users u ON u.id = s.customer_id GROUP BY u.id ORDER BY revenue DESC LIMIT 8")
        claims = rows("SELECT status AS label, COUNT(*) AS value FROM claims GROUP BY status")
        return {"by_service": by_service, "by_zone": by_zone, "revenue": list(reversed(revenue)), "fails": fails, "drivers": drivers, "sla": sla, "top": top, "claims": claims}

    def activity(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees the activity log.")
        return self.db.rows("SELECT a.*, u.name AS actor FROM activity_log a LEFT JOIN users u ON u.id = a.actor_id ORDER BY a.id DESC LIMIT 250")

    def people(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_staff(uid), "Only the hub team sees people.")
        return self.db.rows("SELECT u.id, u.name, u.role, u.title, u.email, u.phone, u.company, u.account_type, u.credit_limit, u.active, b.name AS branch, "
                            "(SELECT COUNT(*) FROM shipments s WHERE s.customer_id = u.id) AS shipments FROM users u LEFT JOIN branches b ON b.id = u.branch_id ORDER BY u.role, u.name")

    def set_active(self, uid: int, target: int, active: bool) -> None:
        self.need(self.is_admin(uid), "Only an admin changes access.")
        self.need(target != uid, "You cannot change your own access.")
        self.db.update("users", target, {"active": 1 if active else 0})
        self.log(uid, "Access " + ("enabled" if active else "disabled"), str(target))

    def set_credit(self, uid: int, target: int, limit: float, account: bool) -> None:
        self.need(self.is_admin(uid), "Only an admin changes credit.", "T17")
        self.need(self.role(target) == "customer", "Credit belongs to customers.")
        self.need(limit >= 0, "The limit cannot be negative.")
        self.db.update("users", target, {"credit_limit": limit, "account_type": "account" if account else "cash"})
        self.log(uid, "Credit changed", str(target), f"{limit}")

    def rates(self, uid: int) -> dict[str, Any]:
        self.need(self.is_staff(uid), "Only the hub team sees rates.")
        return {"services": self.db.rows("SELECT * FROM service_levels ORDER BY sla_days"), "cards": self.db.rows("SELECT r.*, s.name AS service FROM rate_cards r JOIN service_levels s ON s.id = r.service_id ORDER BY s.sla_days, r.zone"),
                "promos": self.db.rows("SELECT * FROM promo_codes ORDER BY code"), "holidays": self.db.rows("SELECT * FROM holidays ORDER BY on_date")}

    def save_rate(self, uid: int, rid: int, base: float, per_half: float) -> None:
        self.need(self.is_admin(uid), "Only an admin changes rates.")
        self.need(base > 0 and per_half >= 0, "Enter a base price and a per half kilo price.")
        self.db.update("rate_cards", rid, {"base": base, "per_half_kg": per_half})
        self.log(uid, "Rate changed", str(rid), f"{base} / {per_half}")

    def save_promo(self, uid: int, code: str, percent: float, valid_until: str, uses: int) -> None:
        self.need(self.is_admin(uid), "Only an admin creates promo codes.")
        self.need(code.strip() != "" and 0 < percent <= 50, "Percent is 1 to 50 and the code needs a name.")
        self.db.run("INSERT OR REPLACE INTO promo_codes (code, percent, valid_until, uses_left) VALUES (?, ?, ?, ?)", [code.strip().upper(), percent, valid_until, uses])
        self.log(uid, "Promo saved", code.strip().upper())

    def customer_home(self, uid: int) -> dict[str, Any]:
        self.need(self.role(uid) == "customer", "This view is for customers.")
        ships = self.my_shipments(uid)
        active = [s for s in ships if s["status"] in core.ACTIVE]
        return {"kpi": {"active": len(active), "delivered": sum(1 for s in ships if s["status"] == "delivered"), "late": sum(1 for s in active if s["late"]), "cod_due": core.money(sum(s["cod_amount"] for s in active)),
                        "unpaid": self.unpaid_total(uid)}, "active": active[:6], "recent": [s for s in ships if s["status"] == "delivered"][:5], "pickups": [p for p in self.my_pickups(uid) if p["status"] in ("requested", "assigned")][:4],
                "account": self.account_summary(uid), "watch": self.watchlist(uid)[:4], "unread": int(self.db.value("SELECT COUNT(*) FROM messages WHERE customer_id = ? AND sender_id != ? AND read = 0", [uid, uid], 0)),
                "trend": [{"label": (core.today() - timedelta(days=i)).isoformat()[5:], "value": sum(1 for s in ships if s["created"][:10] == (core.today() - timedelta(days=i)).isoformat())} for i in range(13, -1, -1)]}
