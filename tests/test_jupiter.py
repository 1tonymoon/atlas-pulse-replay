import json
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from atlas_replay.jupiter import inspect_capture

ROOT=Path(__file__).resolve().parents[1]
SUITE=json.loads((ROOT/"fixtures/jupiter_synthetic.json").read_text(),parse_float=Decimal)

class JupiterAdapterTests(unittest.TestCase):
    def test_fixture_matrix(self):
        for case in SUITE["cases"]:
            with self.subTest(case=case["id"]):
                result=inspect_capture(case["capture"])
                for key, value in case["expected"].items(): self.assertEqual(result[key],value)

    def test_non_quote_and_malformed(self):
        base=SUITE["cases"][0]["capture"]
        for response in ({"inAmount":"abc"},{"priceImpact":"NaN"},{"priceImpact":"1e-1000000"},{"priceImpact":"0e-1000000"},{"routePlan":"bad"},{"swapMode":"ExactOut"},{"taker":"synthetic private field"}):
            with self.subTest(response=response):
                actual=inspect_capture({**base,"response":{**base["response"],**response}})
                self.assertNotEqual(actual["findings"],["PASS"])
        self.assertEqual(inspect_capture(None)["findings"],["INVALID_INPUT"])

    def test_cli(self):
        proc=subprocess.run([sys.executable,"-m","atlas_replay.jupiter","fixtures/jupiter_synthetic.json"],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        report=json.loads(proc.stdout); self.assertEqual(report["cases"],16); self.assertEqual(report["matched"],16)

if __name__=="__main__": unittest.main()
