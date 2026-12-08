# pyright: reportOptionalSubscript=false
"""Business rule tests of ParcelWay (T1-T20). Run: python -m unittest discover -s tests -v"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed import seed  # noqa: E402
from logic import core  # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import ParcelWayHub  # noqa: E402


class HubTest(unittest.TestCase):
    path: str
    hub: ParcelWayHub

    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(tempfile.mkdtemp(), "t.db")
        seed(cls.path)
        cls.hub = ParcelWayHub(Database(cls.path))

    def setUp(self):
        self.db = self.hub.db
        self.admin = self.db.value("SELECT id FROM users WHERE role='admin' LIMIT 1")
        self.desk = self.db.value("SELECT id FROM users WHERE role='hub' ORDER BY id LIMIT 1")
        self.cash = self.db.value("SELECT id FROM users WHERE role='customer' AND account_type='cash' ORDER BY id LIMIT 1")
        self.acct = self.db.value("SELECT id FROM users WHERE role='customer' AND account_type='account' ORDER BY id LIMIT 1")
        self.cai = self.db.value("SELECT id FROM branches WHERE code='CAI'")
        self.alx = self.db.value("SELECT id FROM branches WHERE code='ALX'")

    def bad(self, rule: str, fn, *args, **kw):
        with self.assertRaises(ValidationError) as cm:
            fn(*args, **kw)
        self.assertEqual(cm.exception.rule, rule)

    def data(self, **over: Any) -> dict[str, Any]:
        sv = self.db.value("SELECT id FROM service_levels WHERE code='standard'")
        d: dict[str, Any] = {"service": sv, "sender_name": "Shop", "sender_phone": "01", "sender_street": "1 Nile St", "sender_city": "Cairo", "sender_region": "Greater Cairo",
                             "recipient_name": "Sara Ali", "recipient_phone": "0100", "recipient_street": "5 Corniche", "recipient_city": "Alexandria", "recipient_region": "Alexandria",
                             "parcels": [{"l": 30, "w": 20, "h": 10, "kg": 1.0}], "category": "general", "description": "Books", "declared": 500, "cod": 0}
        d.update(over)
        return d

    def new(self, customer: int | None = None, **over: Any) -> dict[str, Any]:
        return self.hub.create_shipment(customer or self.cash, self.data(**over))

    def test_t1_waybill(self):
        code = core.make_waybill(480000123)
        self.assertTrue(core.valid_waybill(code))
        self.assertFalse(core.valid_waybill(code[:-1] + str((int(code[-1]) + 1) % 10)))
        self.assertFalse(core.valid_waybill("XX123"))
        self.bad("T1", self.hub.track, "PW123456789" + "9")
        r = self.new()
        self.assertEqual(self.hub.track(r["waybill"])["waybill"], r["waybill"])

    def test_t2_chargeable_weight(self):
        self.assertEqual(core.volumetric(50, 40, 30), 12.0)
        self.assertEqual(core.chargeable(2.1, 12.0), 12.0)
        self.assertEqual(core.chargeable(0.2, 0.1), 0.5)
        self.assertEqual(core.chargeable(2.1, 1.0), 2.5)
        r = self.new(parcels=[{"l": 50, "w": 40, "h": 30, "kg": 2.0}])
        self.assertEqual(self.hub.shipment(r["id"])["chargeable_kg"], 12.0)

    def test_t3_zone_and_price(self):
        self.assertEqual(core.zone_of("Cairo", "Greater Cairo", "Cairo", "Greater Cairo"), 1)
        self.assertEqual(core.zone_of("Cairo", "Greater Cairo", "Giza", "Greater Cairo"), 2)
        self.assertEqual(core.zone_of("Cairo", "Greater Cairo", "Alexandria", "Alexandria"), 3)
        self.assertEqual(core.zone_of("Alexandria", "Alexandria", "Aswan", "Upper Egypt"), 4)
        self.assertEqual(core.base_price(60, 6, 0.5), 60)
        self.assertEqual(core.base_price(60, 6, 2.0), 60 + 3 * 6)
        self.assertEqual(core.base_price(60, 6, 2.0, 1.35), round(78 * 1.35, 2))

    def test_t4_eta_skips_friday_and_cutoff(self):
        thu = datetime(2026, 12, 3, 10, 0)
        self.assertEqual(thu.weekday(), 3)
        self.assertEqual(core.eta_for(thu, 1, 18, set()), date(2026, 12, 5))
        self.assertEqual(core.eta_for(datetime(2026, 12, 3, 19, 0), 1, 18, set()), date(2026, 12, 6))
        self.assertEqual(core.eta_for(thu, 3, 18, {"2026-12-06"}), date(2026, 12, 8))

    def test_t5_surcharges(self):
        self.assertEqual(core.cod_fee(0), 0)
        self.assertEqual(core.cod_fee(200), 10)
        self.assertEqual(core.cod_fee(1000), 20)
        self.assertEqual(core.insurance_fee(900), 0)
        self.assertEqual(core.insurance_fee(3000), 20)
        q = core.quote(100, 5, 0.5, 1.0, False, 0, 0)
        self.assertEqual(q["fuel"], 8.0)
        self.assertEqual(q["total"], round(108 * 1.14, 2))
        q2 = core.quote(100, 5, 0.5, 1.0, False, 0, 0, 10)
        self.assertEqual(q2["discount"], 10.0)
        self.bad("T5", self.hub.quote, {**self.data(), "from_city": "Cairo", "from_region": "Greater Cairo", "to_city": "Alexandria", "to_region": "Alexandria", "promo": "OLD20"})

    def test_t6_limits(self):
        self.bad("T6", self.new, parcels=[{"l": 30, "w": 20, "h": 10, "kg": 31}])
        self.bad("T6", self.new, parcels=[{"l": 130, "w": 20, "h": 10, "kg": 2}])
        self.bad("T6", self.new, declared=60000)
        self.bad("T6", self.new, cod=25000)
        self.bad("T6", self.new, description="Live animals for sale")

    def test_t7_t8_flow_and_scan_order(self):
        r = self.new()
        self.bad("T8", self.hub.scan, self.desk, r["waybill"], "at_dest_hub", self.alx)
        self.hub.scan(self.desk, r["waybill"], "picked_up", self.cai)
        self.bad("T8", self.hub.scan, self.desk, r["waybill"], "picked_up", self.cai)
        self.hub.scan(self.desk, r["waybill"], "at_origin_hub", self.cai)
        self.assertEqual(self.hub.shipment(r["id"])["status"], "at_origin_hub")
        self.assertGreaterEqual(len(self.hub.track(r["waybill"])["events"]), 3)
        self.bad("T1", self.hub.scan, self.desk, "PW000000000" + "5", "picked_up")
        with self.assertRaises(ValidationError):
            self.hub.scan(self.cash, r["waybill"], "at_origin_hub")
        
    def test_t9_pickup_slots(self):
        d = core.next_working(core.today() + timedelta(days=3), self.hub.holidays())
        b = self.hub.branch_for("Tanta", "Delta")
        cap = b["pickup_slot_capacity"]
        ids = [self.hub.request_pickup(self.cash, d.isoformat(), "09-12", "3 Main St", "Tanta", "Delta", 1) for _ in range(cap - self.hub.slot_load(b["id"], d.isoformat())["09-12"])]
        self.bad("T9", self.hub.request_pickup, self.cash, d.isoformat(), "09-12", "3 Main St", "Tanta", "Delta", 1)
        fri = core.today()
        while fri.weekday() != 4:
            fri += timedelta(days=1)
        self.bad("T9", self.hub.request_pickup, self.cash, fri.isoformat(), "12-15", "3 Main St", "Tanta", "Delta", 1)
        self.bad("T9", self.hub.request_pickup, self.cash, (core.today() - timedelta(days=2)).isoformat(), "12-15", "3 Main St", "Tanta", "Delta", 1)
        self.hub.cancel_pickup(self.cash, ids[0])
        self.assertEqual(self.db.value("SELECT status FROM pickups WHERE id = ?", [ids[0]]), "cancelled")

    def test_t10_manifest(self):
        a = self.new()
        b = self.new(recipient_city="Mansoura", recipient_region="Delta")
        for r in (a, b):
            self.hub.scan(self.desk, r["waybill"], "picked_up", self.cai)
            self.hub.scan(self.desk, r["waybill"], "at_origin_hub", self.cai)
        m = self.hub.create_manifest(self.desk, self.cai, self.alx, None)
        self.hub.manifest_add(self.desk, m, a["waybill"])
        self.bad("T10", self.hub.manifest_add, self.desk, m, b["waybill"])
        self.bad("T10", self.hub.manifest_depart, self.desk, m)
        self.hub.manifest_seal(self.desk, m)
        self.bad("T10", self.hub.manifest_add, self.desk, m, a["waybill"])
        self.hub.manifest_depart(self.desk, m)
        self.assertEqual(self.hub.shipment(a["id"])["status"], "in_transit")
        self.hub.manifest_arrive(self.desk, m)
        self.assertEqual(self.hub.shipment(a["id"])["status"], "at_dest_hub")

    def _ready_local(self, **over: Any) -> dict[str, Any]:
        r = self.new(sender_city="Cairo", recipient_city="Cairo", recipient_region="Greater Cairo", **over)
        self.hub.scan(self.desk, r["waybill"], "picked_up", self.cai)
        self.hub.scan(self.desk, r["waybill"], "at_origin_hub", self.cai)
        return r

    def _route(self):
        drv = self.db.value("SELECT id FROM users WHERE role='driver' AND branch_id = ? ORDER BY id DESC LIMIT 1", [self.cai])
        day = (core.today() + timedelta(days=40))
        day = core.next_working(day, self.hub.holidays())
        rid = self.db.value("SELECT id FROM routes WHERE driver_id = ? AND on_date = ?", [drv, day.isoformat()], 0) or self.hub.create_route(self.desk, drv, day.isoformat())
        return drv, rid

    def test_t11_route_rules(self):
        drv, rid = self._route()
        r = self._ready_local()
        self.hub.route_add(self.desk, rid, r["waybill"])
        self.bad("T11", self.hub.route_add, self.desk, rid, r["waybill"])
        far = self.new()
        self.bad("T11", self.hub.route_add, self.desk, rid, far["waybill"])
        self.bad("T11", self.hub.create_route, self.desk, drv, self.db.value("SELECT on_date FROM routes WHERE id = ?", [rid]))
        self.db.run("UPDATE vehicles SET capacity_kg = 1.0 WHERE id = (SELECT vehicle_id FROM routes WHERE id = ?)", [rid])
        heavy = self._ready_local(parcels=[{"l": 30, "w": 20, "h": 10, "kg": 4}])
        self.bad("T11", self.hub.route_add, self.desk, rid, heavy["waybill"])
        self.db.run("UPDATE vehicles SET capacity_kg = 60.0 WHERE id = (SELECT vehicle_id FROM routes WHERE id = ?)", [rid])

    def _out(self, **over: Any):
        drv, rid = self._route()
        r = self._ready_local(**over)
        self.hub.route_add(self.desk, rid, r["waybill"])
        if self.db.value("SELECT status FROM routes WHERE id = ?", [rid]) == "planned":
            self.hub.start_route(drv, rid)
        return drv, rid, r

    def test_t12_t13_attempts_and_proof(self):
        drv, rid, r = self._out(recipient_phone="0100")
        s = self.hub.shipment(r["id"])
        self.bad("T13", self.hub.deliver, drv, r["id"], "", "")
        self.bad("T13", self.hub.deliver, drv, r["id"], "0000" if s["otp"] != "0000" else "1111", "")
        self.bad("T12", self.hub.fail_delivery, drv, r["id"], "Because")
        res = self.hub.fail_delivery(drv, r["id"], "Recipient not available")
        self.assertEqual(res["attempt"], 1)
        self.assertEqual(self.hub.shipment(r["id"])["status"], "failed_attempt")
        self.hub.step(r["id"], "out_for_delivery", "", self.cai, drv)
        self.db.run("INSERT INTO route_stops (route_id, seq, kind, shipment_id) VALUES (?, 99, 'delivery', ?)", [rid, r["id"]])
        self.hub.fail_delivery(drv, r["id"], "Phone not answering")
        self.hub.step(r["id"], "out_for_delivery", "", self.cai, drv)
        self.db.run("INSERT INTO route_stops (route_id, seq, kind, shipment_id) VALUES (?, 98, 'delivery', ?)", [rid, r["id"]])
        res = self.hub.fail_delivery(drv, r["id"], "Wrong address")
        self.assertTrue(res["returned"])
        self.assertEqual(self.hub.shipment(r["id"])["status"], "returned")
        ret = self.db.row("SELECT * FROM shipments WHERE return_of = ?", [r["id"]])
        self.assertIsNotNone(ret)

    def test_t13_delivery_with_code(self):
        drv, rid, r = self._out()
        s = self.hub.shipment(r["id"])
        self.hub.deliver(drv, r["id"], s["otp"], "")
        self.assertEqual(self.hub.shipment(r["id"])["status"], "delivered")
        self.assertTrue(self.hub.shipment(r["id"])["delivered_at"])

    def test_t14_cod_collect_and_remit(self):
        drv, rid, r = self._out(cod=500)
        s = self.hub.shipment(r["id"])
        self.bad("T14", self.hub.deliver, drv, r["id"], s["otp"], "", 400)
        self.hub.deliver(drv, r["id"], s["otp"], "", 500)
        held = self.hub.cod_summary(drv)["held_total"]
        self.assertGreaterEqual(held, 500)
        out = self.hub.remit(drv)
        self.assertEqual(out["total"], held)
        self.bad("T14", self.hub.remit, drv)
        self.hub.verify_remittance(self.desk, out["id"])
        self.bad("T14", self.hub.verify_remittance, self.desk, out["id"])
        pay = [p for p in self.hub.payouts(self.desk) if p["customer_id"] == self.cash]
        self.assertTrue(pay)
        self.assertLess(pay[0]["net"], pay[0]["cod"])

    def test_t15_cancel(self):
        r = self.new()
        out = self.hub.cancel_shipment(self.cash, r["id"])
        self.assertGreater(out["refund"], 0)
        r2 = self.new()
        self.hub.scan(self.desk, r2["waybill"], "picked_up", self.cai)
        self.bad("T15", self.hub.cancel_shipment, self.cash, r2["id"])

    def test_t16_claims(self):
        r = self.new(declared=800)
        self.bad("T16", self.hub.open_claim, self.cash, r["id"], "damaged", 100, "The box was crushed badly.")
        self.bad("T16", self.hub.open_claim, self.cash, r["id"], "lost", 100, "It never arrived, please check.")
        self.db.update("shipments", r["id"], {"last_scan": core.stamp(core.now() - timedelta(days=6))})
        self.bad("T16", self.hub.open_claim, self.cash, r["id"], "lost", 900, "It never arrived, please check.")
        cid = self.hub.open_claim(self.cash, r["id"], "lost", 700, "It never arrived, please check.")
        self.bad("T16", self.hub.open_claim, self.cash, r["id"], "lost", 100, "It never arrived, please check.")
        self.bad("T16", self.hub.decide_claim, self.admin, cid, "approved", "")
        self.bad("T16", self.hub.decide_claim, self.admin, cid, "paid", "x")
        self.hub.decide_claim(self.admin, cid, "approved", "Confirmed lost", 600)
        self.hub.decide_claim(self.admin, cid, "paid", "paid")
        self.assertEqual(self.db.value("SELECT paid_amount FROM claims WHERE id = ?", [cid]), 600)

    def test_t17_credit_and_invoices(self):
        c = self.acct
        self.db.update("users", c, {"credit_limit": 1.0})
        self.bad("T17", self.new, c)
        self.db.update("users", c, {"credit_limit": 10**9})
        self.new(c)
        out = self.hub.generate_invoices(self.admin, core.today().strftime("%Y-%m"))
        self.assertGreaterEqual(out["invoices"], 1)
        inv = self.db.row("SELECT * FROM invoices WHERE customer_id = ? AND kind = 'monthly' AND status = 'open' ORDER BY id DESC", [c])
        self.hub.pay_invoice(c, inv["id"], "Card")
        self.bad("T17", self.hub.pay_invoice, c, inv["id"], "Card")
        self.bad("T17", self.hub.void_invoice, self.admin, inv["id"])

    def test_t18_late_flag(self):
        r = self.new()
        self.db.update("shipments", r["id"], {"eta": (core.today() - timedelta(days=1)).isoformat()})
        self.assertTrue(core.is_late((core.today() - timedelta(days=1)).isoformat(), "in_transit"))
        self.assertFalse(core.is_late((core.today() - timedelta(days=1)).isoformat(), "delivered"))
        self.hub.refresh_flags()
        self.assertEqual(self.hub.shipment(r["id"])["late"], 1)
        self.assertTrue(self.db.row("SELECT 1 AS x FROM exceptions WHERE shipment_id = ? AND kind = 'late'", [r["id"]]))

    def test_t19_return_price(self):
        orig = self.db.row("SELECT * FROM shipments WHERE status = 'returned' AND return_of IS NULL LIMIT 1")
        ret = self.db.row("SELECT * FROM shipments WHERE return_of = ?", [orig["id"]])
        self.assertAlmostEqual(ret["price_total"], round(orig["price_total"] / 2, 2), places=2)
        self.assertEqual(ret["recipient_city"], orig["sender_city"])

    def test_t20_address_change(self):
        r = self.new()
        self.hub.scan(self.desk, r["waybill"], "picked_up", self.cai)
        out = self.hub.change_address(self.cash, r["id"], "9 New St", "Mansoura", "Delta")
        self.assertEqual(out["fee"], core.ADDRESS_FEE)
        self.assertEqual(self.hub.shipment(r["id"])["recipient_city"], "Mansoura")
        r2 = self._ready_local()
        drv, rid = self._route()
        self.hub.route_add(self.desk, rid, r2["waybill"])
        self.bad("T20", self.hub.change_address, self.cash, r2["id"], "1 St", "Cairo", "Greater Cairo")

    def test_permissions(self):
        r = self.new()
        other = self.db.value("SELECT id FROM users WHERE role='customer' AND id != ? ORDER BY id LIMIT 1", [self.cash])
        with self.assertRaises(ValidationError):
            self.hub.shipment_detail(other, r["id"])
        with self.assertRaises(ValidationError):
            self.hub.hub_dashboard(self.cash)
        with self.assertRaises(ValidationError):
            self.hub.driver_home(self.cash)
        pub = self.hub.track(r["waybill"])
        self.assertNotIn("recipient_phone", pub)

    def test_seed_is_rich(self):
        self.assertGreaterEqual(self.db.value("SELECT COUNT(*) FROM shipments"), 120)
        for t in ("manifests", "routes", "claims", "exceptions", "remittances", "invoices", "pickups"):
            self.assertGreater(self.db.value(f"SELECT COUNT(*) FROM {t}"), 0, t)
        self.assertEqual(self.db.value("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"), 30)

    def test_t21_reschedule_and_proof_note(self):
        drv, rid, r = self._out()
        # only a failed or held parcel can be rescheduled
        self.bad("T12", self.hub.reschedule, drv, r["id"], core.today().isoformat(), "")
        self.hub.fail_delivery(drv, r["id"], "Recipient not available")
        self.bad("T12", self.hub.reschedule, drv, r["id"], "2000-01-01", "")
        day = (core.today() + timedelta(days=3)).isoformat()
        res = self.hub.reschedule(drv, r["id"], day, "Called, will be in")
        self.assertEqual(res["day"], day)
        s = self.hub.shipment(r["id"])
        self.assertEqual(s["reschedule_for"], day)
        self.assertEqual(s["eta"], day)
        self.assertEqual(s["status"], "failed_attempt")
        ev = self.db.row("SELECT * FROM tracking_events WHERE shipment_id = ? ORDER BY id DESC LIMIT 1", [r["id"]])
        self.assertEqual(ev["title"], "Delivery rescheduled")
        # it goes out again and the proof of delivery carries a note
        self.hub.step(r["id"], "out_for_delivery", "", self.cai, drv)
        self.db.run("INSERT INTO route_stops (route_id, seq, kind, shipment_id) VALUES (?, 97, 'delivery', ?)", [rid, r["id"]])
        self.hub.deliver(drv, r["id"], self.hub.shipment(r["id"])["otp"], "", 0, "Left with the doorman")
        s = self.hub.shipment(r["id"])
        self.assertEqual(s["status"], "delivered")
        self.assertEqual(s["pod_note"], "Left with the doorman")
        self.assertEqual(s["signed_by"], s["recipient_name"])


if __name__ == "__main__":
    unittest.main()
