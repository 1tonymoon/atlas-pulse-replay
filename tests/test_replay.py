import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from atlas_replay.core import evaluate

ROOT=Path(__file__).resolve().parents[1]
SUITE=json.loads((ROOT/"fixtures/synthetic.json").read_text())

class ReplayTests(unittest.TestCase):
    def test_reference_suite(self):
        for case in SUITE["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(list(evaluate(case["observation"])),case["expected"])

    def test_invalid_observations(self):
        base=SUITE["cases"][0]["observation"]
        for change in ({"impact_bps":"NaN"},{"reference_output_amount":"0"},{"quote_ms":True},{"input_amount":0},{"status":"unknown"},{"quote_slot":-1}, {"output_amount":0}, {"impact_bps":"-1"}):
            with self.subTest(change=change):
                self.assertEqual(evaluate({**base,**change}),("INVALID_INPUT",))
        self.assertEqual(evaluate(None),("INVALID_INPUT",))

    def run_cli(self,path):
        return subprocess.run([sys.executable,"-m","atlas_replay",str(path)],cwd=ROOT,capture_output=True,text=True)

    def test_cli_report(self):
        result=self.run_cli(ROOT/"fixtures/synthetic.json")
        self.assertEqual(result.returncode,0,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report["matched"],20)
        self.assertEqual(report["cases"],20)

    def test_cli_mismatch_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"suite.json"
            case={**SUITE["cases"][0],"expected":["NO_ROUTE"]}
            file.write_text(json.dumps({"schema_version":1,"cases":[case]}))
            self.assertEqual(self.run_cli(file).returncode,1)
            file.write_text(json.dumps({"schema_version":1,"cases":[case,case]}))
            self.assertEqual(self.run_cli(file).returncode,2)
            file.write_text('{"schema_version":1,"schema_version":1,"cases":[]}')
            self.assertEqual(self.run_cli(file).returncode,2)

if __name__=="__main__": unittest.main()
