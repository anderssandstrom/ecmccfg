#!/usr/bin/env python3
"""Generate declarative hardware descriptions from canonical ECMC snippets."""
import argparse
from pathlib import Path
import re
import yaml
from resolve_hardware import ROOT, PROFILES, resolve_hardware

class HexInt(int):
    """Integer rendered as a YAML hexadecimal scalar."""

class HardwareDumper(yaml.SafeDumper):
    pass

HardwareDumper.add_representer(
    HexInt, lambda dumper, value: dumper.represent_scalar(
        "tag:yaml.org,2002:int", f"0x{value:x}"))

def convert(profile, root=ROOT):
    commands = resolve_hardware(profile, 0, root=root)
    result = {"syncManagers": []}
    groups = {}
    entries = {}
    for command in commands:
        match = re.fullmatch(r"Cfg\.(\w+)\((.*)\)", command)
        if not match:
            raise ValueError(command)
        op, args = match[1], match[2].split(",")
        if op in ("EcSlaveVerify", "EcAddSlave"):
            result.update(vendor=HexInt(args[2], 0), product=HexInt(args[3], 0))
        elif op == "EcSetSlavePortWiringCheckEnable":
            result["portWiringCheck"] = bool(int(args[1], 0))
        elif op == "EcAddEntryDT":
            _, vendor, product, direction, sm, pdo, index, subindex, dtype, name, *options = args
            if options:
                raise ValueError("Unsupported entry options: " + command)
            result.update(vendor=HexInt(vendor, 0), product=HexInt(product, 0))
            key = int(sm, 0), {"1": "output", "2": "input"}[direction]
            group = groups.setdefault(key, {"id": key[0], "direction": key[1], "entries": []})
            entry = dict(name=name, pdo=HexInt(pdo, 0), index=HexInt(index, 0),
                         subindex=HexInt(subindex, 0), type=dtype)
            if name in entries:
                raise ValueError("Duplicate entry: " + name)
            entries[name] = entry
            group["entries"].append(entry)
        elif op == "EcAddEntryAlias":
            _, name, alias = args
            entries[name].setdefault("aliases", []).append(alias)
        else:
            raise ValueError("Unsupported command: " + command)
    if "vendor" not in result or "product" not in result:
        raise ValueError("Missing hardware identity")
    result["syncManagers"] = list(groups.values())
    return {"version": 1, "type": profile, **result}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("profiles", nargs="*", choices=list(PROFILES))
    args = parser.parse_args()
    descriptions = {name: convert(name) for name in args.profiles or PROFILES}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, description in descriptions.items():
        (args.output / (name + ".yaml")).write_text(yaml.dump(description, Dumper=HardwareDumper, sort_keys=False))

if __name__ == "__main__":
    main()
