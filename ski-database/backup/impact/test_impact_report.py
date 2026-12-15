"""A failed run must not contribute any samples to a published comparison."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ImpactReportTest(unittest.TestCase):
    def test_input_verdicts(self):
        script = Path(__file__).with_name("impact_report.py")
        window = {"label": "example", "with_backup": True, "backup_at_s": [1],
                  "measure_start_ms": 0, "warmup_s": 0, "run_mixed_exit": 0,
                  "backups": [{"n": 1, "at_s": 1, "start_ms": 1000, "end_ms": 2000,
                               "exit": 0, "name": "backup1"}],
                  "restores": [{"backup": "backup1", "exit": 0}]}
        passed = {"verdict": "PASS"}
        cases = [
            ("legacy passing run", {}, passed, True),
            ("passing run", {"backup_check": passed}, passed, True),
            ("JMeter failure", {"run_mixed_exit": 1}, passed, False),
            ("partial JMeter run", {}, {**passed, "incomplete": True}, False),
            ("failed backup", {"backup_check": {"verdict": "FAIL"}}, passed, False),
            ("missing backup", {"backups": []}, passed, False),
            ("bad restore", {"restores": [{"backup": "backup1", "exit": 1}]}, passed, False),
            ("missing restore", {"backup_check": {**passed, "restored_and_passed": 0}, "restores": []}, passed, False),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "jmeter").mkdir()
            (root / "jmeter/results.jtl").write_text("timeStamp,elapsed,label,success\n"
                                                     "0,10,stats,true\n1200,10,stats,true\n14000,10,stats,true\n")
            for i, (label, changes, checks, accepted) in enumerate(cases):
                with self.subTest(label=label):
                    (root / "windows.json").write_text(json.dumps({**window, **changes}))
                    (root / "jmeter/checks.json").write_text(json.dumps(checks))
                    report = root / f"report-{i}.json"
                    result = subprocess.run([sys.executable, script, root, "--out-json", report], capture_output=True)
                    self.assertEqual(result.returncode == 0, accepted, result.stderr)
                    self.assertEqual(report.exists(), accepted)


if __name__ == "__main__":
    unittest.main()
