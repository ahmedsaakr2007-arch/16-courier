# pyright: reportOptionalSubscript=false
"""The hub counter must count every parcel waiting, not the page it shows (1a15447).

On a quiet day the list and the total agree and a wrong count hides. These tests fill a
branch past the 30-row page so the two can be told apart.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed import seed  # noqa: E402
from logic.hub import ParcelWayHub  # noqa: E402


class CountTest(unittest.TestCase):
    path: str
    hub: ParcelWayHub

    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(tempfile.mkdtemp(), "c.db")
        seed(cls.path)
        cls.hub = ParcelWayHub(Database(cls.path))

    def setUp(self):
        self.db = self.hub.db
        self.desk = self.db.value("SELECT id FROM users WHERE role='hub' ORDER BY id LIMIT 1")
        self.cash = self.db.value("SELECT id FROM users WHERE role='customer' AND account_type='cash' ORDER BY id LIMIT 1")
        self.cai = self.db.value("SELECT id FROM branches WHERE code='CAI'")

    def data(self, **over: Any) -> dict[str, Any]:
        sv = self.db.value("SELECT id FROM service_levels WHERE code='standard'")
        d: dict[str, Any] = {"service": sv, "sender_name": "Shop", "sender_phone": "01", "sender_street": "1 Nile St", "sender_city": "Cairo", "sender_region": "Greater Cairo",
                             "recipient_name": "Sara Ali", "recipient_phone": "0100", "recipient_street": "5 Corniche", "recipient_city": "Alexandria", "recipient_region": "Alexandria",
                             "parcels": [{"l": 30, "w": 20, "h": 10, "kg": 1.0}], "category": "general", "description": "Books", "declared": 500, "cod": 0}
        d.update(over)
        return d

    def test_totals_count_past_the_page(self):
        before = self.hub.hub_today(self.desk)
        for _ in range(35):
            self.hub.create_shipment(self.cash, self.data())
        d = self.hub.hub_today(self.desk)
        self.assertEqual(len(d["to_receive"]), 30, "the list is still one page of 30")
        self.assertEqual(d["to_receive_total"], before["to_receive_total"] + 35, "the total counts every parcel, not the page")
        self.assertLess(len(d["to_receive"]), d["to_receive_total"])
        self.assertEqual(d["to_receive_total"], int(self.db.value("SELECT COUNT(*) FROM shipments WHERE status = 'created' AND origin_branch_id = ?", [self.cai], 0)))
        self.assertEqual(d["ready_total"], int(self.db.value("SELECT COUNT(*) FROM shipments WHERE status = 'at_origin_hub' AND origin_branch_id != dest_branch_id AND origin_branch_id = ?", [self.cai], 0)))

    def test_coverage_reads_the_network(self):
        c = self.hub.coverage()
        self.assertEqual(c["branches"], int(self.db.value("SELECT COUNT(*) FROM branches WHERE active = 1", [], 0)))
        self.assertEqual(sum(len(r["cities"]) for r in c["regions"]), c["branches"])
        self.assertEqual(len(c["services"]), int(self.db.value("SELECT COUNT(*) FROM service_levels", [], 0)))
        self.assertTrue(c["cod"])


if __name__ == "__main__":
    unittest.main()
