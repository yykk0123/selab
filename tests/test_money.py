"""Money boundaries and allocation conservation."""

import unittest

from hezhang.common import DomainError, money, split_amount
from hezhang.expense_service import allocation_pairs


class MoneyTests(unittest.TestCase):
    def test_invalid_money(self):
        for value in ("0", "-1", "NaN", "Infinity", "1.001", True, "abc", "1e50"):
            with self.subTest(value=value), self.assertRaises(DomainError):
                money(value)
        self.assertEqual(money("12.34"), 1234)

    def test_equal_and_ratio_rounding(self):
        self.assertEqual(split_amount(100, ["a", "b", "c"]), {"a": 34, "b": 33, "c": 33})
        self.assertEqual(
            split_amount(101, ["a", "b"], "ratio", {"a": 50, "b": 50}),
            {"a": 51, "b": 50},
        )

    def test_invalid_splits(self):
        cases = [
            ([], "equal", None),
            (["a", "a"], "equal", None),
            (["a"], "ratio", {"a": 99}),
            (["a"], "custom", {"a": "0.99"}),
            (["a"], "ratio", {"a": "NaN"}),
        ]
        for people, mode, values in cases:
            with self.subTest(mode=mode), self.assertRaises(DomainError):
                split_amount(100, people, mode, values)

    def test_multiple_payers_preserve_each_share(self):
        pairs = allocation_pairs({"a": 100, "b": 200}, {"c": 101, "d": 199})
        self.assertEqual(sum(value for (debtor, _), value in pairs.items() if debtor == "c"), 101)
        self.assertEqual(sum(pairs.values()), 300)
