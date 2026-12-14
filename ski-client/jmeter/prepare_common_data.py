"""Select a 70% stats / 30% swipes dataset for a baseline comparison."""
import json
import subprocess
import sys
from pathlib import Path

from make_test_data import PROFILES, sha256


def comparison_data(source, scratch):
    generator = Path(__file__).with_name("make_test_data.py")
    manifest = source / "manifest.json"
    settings = None
    if not manifest.is_file():
        if source.exists() or source.name not in PROFILES:
            raise ValueError(f"missing workload manifest: {manifest}")
        args = ["--profile", source.name]
    else:
        settings = json.loads(manifest.read_text())
        preload_hash = settings["files"]["preload.csv"]["sha256"]
        if sha256(source / "preload.csv") != preload_hash:
            raise ValueError(f"preload.csv does not match {manifest}")
        if settings["mix_percent"] == [70, 0, 30]:
            if sha256(source / "requests.csv") != settings["files"]["requests.csv"]["sha256"]:
                raise ValueError(f"requests.csv does not match {manifest}")
            return source
        args = [
            "--profile", settings["profile"], "--seed", str(settings["seed"]),
            "--read-skiers", str(settings["read_skiers"][1]), "--hot", str(settings["hot_skiers"]),
            "--preload", str(settings["preload"]["swipes"]), "--requests", str(settings["requests"]["rows"]),
        ]

    subprocess.run([sys.executable, str(generator), *args, "--mix", "70,0,30", "--out", str(scratch)],
                   stdout=sys.stderr, check=True)
    if settings is not None:
        generated = json.loads((scratch / "manifest.json").read_text())
        if (generated["files"]["preload.csv"]["sha256"] != preload_hash
                or generated["lift_table_sha256"] != settings["lift_table_sha256"]):
            raise ValueError("Regenerated test data differs from the original preload or lift table. "
                             "Generate a 70,0,30 profile using the original inputs.")
    return scratch


if __name__ == "__main__":
    try:
        print(comparison_data(Path(sys.argv[1]), Path(sys.argv[2])))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
