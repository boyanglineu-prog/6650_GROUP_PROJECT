import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from make_test_data import sha256
from prepare_common_data import comparison_data


class CommonDataTest(unittest.TestCase):
    def test_legacy_profile_matches_explicit_comparison(self):
        generator = Path(__file__).with_name("make_test_data.py")
        with tempfile.TemporaryDirectory() as work:
            original, explicit, automatic = (Path(work) / name for name in ("original", "explicit", "automatic"))
            args = [sys.executable, str(generator), "--profile", "local", "--seed", "27", "--read-skiers", "20",
                    "--hot", "3", "--preload", "100", "--requests", "300"]
            subprocess.run([*args, "--out", original], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([*args, "--out", explicit, "--mix", "70,0,30"], check=True, stdout=subprocess.DEVNULL)
            previous = json.loads((original / "manifest.json").read_text())

            self.assertEqual(comparison_data(original, automatic), automatic)
            self.assertEqual(comparison_data(explicit, Path(work) / "unused"), explicit)
            self.assertEqual((automatic / "manifest.json").read_bytes(), (explicit / "manifest.json").read_bytes())
            self.assertEqual(sha256(automatic / "preload.csv"), sha256(original / "preload.csv"))
            self.assertEqual(sha256(original / "requests.csv"), previous["files"]["requests.csv"]["sha256"])
            with (automatic / "requests.csv").open() as rows:
                self.assertEqual({row["op"] for row in csv.DictReader(rows)}, {"stats", "swipe"})


if __name__ == "__main__":
    unittest.main()
