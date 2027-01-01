#!/usr/bin/env python3
"""Inventory canonical hardware scripts and report conversion coverage offline."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import yaml

from generate_hardware_yaml import convert, HardwareDumper
from resolve_hardware import ROOT

PROFILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*")

def audit(root=ROOT, output=None):
    """Report each .cmd, including helpers and unsupported/ambiguous names.

    A successful conversion describes the default profile only. It is not
    evidence of hardware execution, startup ordering parity or qualification.
    """
    sources = sorted((root / "hardware").rglob("*.cmd"))
    candidates = {}
    for path in sources:
        name = path.stem
        if name.startswith("ecmc") and PROFILE_NAME.fullmatch(name[4:]):
            candidates.setdefault(name[4:], []).append(path)
    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
    records = []
    for path in sources:
        profile = path.stem[4:]
        row = {"source": path.relative_to(root).as_posix(), "profile": profile}
        records.append(row)
        if path not in candidates.get(profile, []):
            row.update(status="unsupported", reason="Not a standalone profile filename")
        elif len(candidates[profile]) != 1:
            row.update(status="unsupported", reason="Ambiguous hardware script basename")
        else:
            try:
                description = convert(profile, root=root)
            except (ValueError, KeyError, OSError, TypeError, yaml.YAMLError) as exc:
                row.update(status="unsupported", reason=str(exc))
                continue
            row.update(status="converted", offlineOnly=description.get("offlineOnly", False),
                       entries=sum(len(group["entries"]) for group in description["syncManagers"]))
            if output is not None:
                (output / (profile + ".yaml")).write_text(
                    yaml.dump(description, Dumper=HardwareDumper, sort_keys=False))
    counts = Counter(row["status"] for row in records)
    return {"total": len(records), "converted": counts["converted"],
            "unsupported": counts["unsupported"], "profiles": records}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Optional directory for generated catalogs")
    args = parser.parse_args()
    report = audit(output=args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Hardware scripts: {report['total']}; converted: {report['converted']}; "
          f"unsupported: {report['unsupported']}")
    if not report["total"] or not report["converted"]:
        raise SystemExit("Hardware audit found no usable profiles")

if __name__ == "__main__":
    main()
