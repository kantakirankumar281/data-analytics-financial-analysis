"""Run from the project root with python -m unittest discover -s src."""
import csv
from fractions import Fraction
import unittest

import pandas as pd

from analyze import ROOT, analyze, validate


class FinancialChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / "data/orders.csv"
        cls.raw = pd.read_csv(source, dtype=str, keep_default_na=False)
        cls.result = analyze(cls.raw)
        with source.open() as stream:
            rows = list(csv.DictReader(stream))
        cls.orders = {r["id"]: r for r in rows}
        cls.seen = set()
        cls.extra = []
        for line, row in enumerate(rows, 2):
            if row["id"] in cls.seen:
                cls.extra.append(line)
            cls.seen.add(row["id"])

    def test_duplicate_trace(self):
        self.assertEqual(self.extra, self.result["duplicates"].source_line.tolist())
        self.assertEqual(len(self.extra), 120)

    def test_financial_bridge(self):
        source, copies, clean = self.result["reconciliation"].iloc[:, 1:].to_numpy()
        self.assertEqual((source - copies).tolist(), clean.tolist())
        self.assertEqual(clean.tolist(), [24000, 221189380, 32933690, 188255690])

    def test_groups(self):
        for name in ("monthly", "segments"):
            for group in self.result[name].itertuples():
                if name == "monthly":
                    rows = [r for r in self.orders.values() if r["purchased"][:7] == group.month]
                else:
                    rows = [r for r in self.orders.values() if r["channel"] == group.channel
                            and r["category"].strip().title() == group.category]
                sales = sum(int(r["paid_cents"]) for r in rows)
                refunds = sum(int(r["refund_cents"]) for r in rows)
                self.assertEqual((len(rows), sales, refunds, sales - refunds),
                                 (group.orders, group.sales_cents, group.refunds_cents, group.net_cents))
                self.assertAlmostEqual(100 * refunds / sales, group.refund_pct, places=3)

    def test_holiday(self):
        early = [r for r in self.orders.values() if r["purchased"][:7] < "2025-11"]
        rate = Fraction(sum(int(r["refund_cents"]) for r in early),
                        sum(int(r["paid_cents"]) for r in early))
        for row in self.result["holiday"].itertuples():
            self.assertEqual(round(row.refunds_cents - rate * row.sales_cents),
                             row.above_baseline_cents)

    def test_conflict(self):
        pair = self.raw.iloc[[0, 0]].copy()
        pair.iloc[1, 3] = "Web" if pair.iloc[0, 3] == "Store" else "Store"
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            validate(pair)

    def test_invalid_inputs(self):
        for key, value in [("paid_cents", "-1"), ("paid_cents", ""),
                           ("refund_cents", "1"), ("channel", None),
                           ("purchased", "2025-02-29"), ("category", "Other")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate(self.raw.head(1).assign(**{key: value}))

    def test_missing_month(self):
        with self.assertRaisesRegex(ValueError, "twelve"):
            analyze(self.raw[~self.raw.purchased.str.startswith("2025-12")])
