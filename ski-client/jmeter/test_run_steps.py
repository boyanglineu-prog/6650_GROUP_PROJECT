"""Exercise the real step runner with a stand-in for a single mixed run."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class StepRunnerTest(unittest.TestCase):
    def test_child_exit_and_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("run_steps.sh", "summarize_steps.py"):
                shutil.copy(Path(__file__).with_name(name), root)
            (root / "run_mixed.sh").write_text('''
mkdir -p "$3"
echo '{"target_rps":10,"achieved_rps":5,"steady":{"TOTAL":{"p99_ms":20}}}' > "$3/summary.json"
echo '{"verdict":"PASS"}' > "$3/checks.json"
exit "$CHILD_STATUS"
''')
            for code in (0, 1, 2, 3):
                with self.subTest(code=code):
                    result = subprocess.run(["bash", root / "run_steps.sh", f"run{code}", "--rates", "10 20"],
                                            env={**os.environ, "CHILD_STATUS": str(code)}, capture_output=True)
                    self.assertEqual(result.returncode, code, result.stderr)
                    report = next(root.glob(f"results/run{code}_*/steps.json"))
                    self.assertEqual(len(json.loads(report.read_text())["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
