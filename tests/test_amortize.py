import sys
import unittest
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills"/"loan-calculator"/"scripts"))
from amortize import amortize

class AmortizationTests(unittest.TestCase):
    def test_reconciliation(self):
        for rate in ("0","20","0.000001","1000"):
            with self.subTest(rate=rate):
                rows=amortize("1000000",rate,36)
                self.assertEqual(sum(Decimal(x["principal"]) for x in rows),Decimal("1000000"))
                self.assertEqual(Decimal(rows[-1]["balance"]),0)
                for row in rows:
                    self.assertEqual(Decimal(row["payment"]),Decimal(row["principal"])+Decimal(row["interest"]))
    def test_zero_rate(self):
        self.assertEqual(amortize("1200","0",12)[0]["payment"],"100.00")
    def test_invalid(self):
        for args in [("0","0",12),("100","0",True),("100","1001",12),("100.001","0",12)]:
            with self.assertRaises(ValueError):
                amortize(*args)
