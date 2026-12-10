"""Capture a real pytest JUnit run with code identity for the local QA explorer."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from workflow.evaluate import ROOT


def capture(output):
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    digest = hashlib.sha256()
    files = sorted(
        [
            ROOT / "dashboard.py",
            *ROOT.glob("workflow/*.py"),
            *ROOT.glob("tests/*.py"),
            *ROOT.glob("sql/*.sql"),
        ]
    )
    for path in files:
        digest.update(
            path.relative_to(ROOT).as_posix().encode() + b"\0" + path.read_bytes()
        )
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "tests.xml"
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--junitxml", str(path)], cwd=ROOT
        )
        tree = ET.parse(path)
    tests = []
    for case in tree.iter("testcase"):
        status = next(
            (
                tag
                for tag in ("failure", "error", "skipped")
                if case.find(tag) is not None
            ),
            "passed",
        )
        tests.append(
            dict(
                test=case.attrib.get("classname", "") + "::" + case.attrib["name"],
                status=status,
            )
        )
    record = dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        base_commit=commit,
        code_sha256=digest.hexdigest(),
        python=platform.python_version(),
        platform=platform.system(),
        exit_code=result.returncode,
        tests=tests,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2, ensure_ascii=True), encoding="utf-8")
    return result.returncode


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=ROOT / "docs/qa/latest.json")
    raise SystemExit(capture(p.parse_args().output))
