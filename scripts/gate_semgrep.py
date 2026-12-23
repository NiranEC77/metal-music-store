#!/usr/bin/env python3
"""Fail CI on injection findings. Leave Flask audit findings as artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

INJECTION_MARKERS = (
    "injection",
    "sql",
    "xss",
    "command-injection",
    "code-injection",
    "nan-injection",
)


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "semgrep.json")
    doc = json.loads(path.read_text(encoding="utf-8"))
    results = doc.get("results") or []
    blocking = []
    baseline = []
    for row in results:
        check = str(row.get("check_id") or "")
        extra = row.get("extra") or {}
        severity = str(extra.get("severity") or "")
        item = {
            "check_id": check,
            "path": row.get("path"),
            "severity": severity,
            "message": extra.get("message"),
        }
        if any(marker in check.lower() for marker in INJECTION_MARKERS):
            blocking.append(item)
        else:
            baseline.append(item)
    print(f"semgrep findings total={len(results)} injection={len(blocking)} baseline_audit={len(baseline)}")
    for item in baseline:
        print("baseline", item["check_id"], item["path"])
    if blocking:
        for item in blocking:
            print("BLOCK", item["check_id"], item["path"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
