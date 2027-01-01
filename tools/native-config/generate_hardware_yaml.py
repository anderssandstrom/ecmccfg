#!/usr/bin/env python3
"""Generate declarative hardware descriptions from canonical ECMC snippets."""
import argparse
from pathlib import Path
import re
import yaml
from resolve_hardware import ROOT, CONVERSION_PROFILES, resolve_hardware

class HexInt(int):
    """Integer rendered as a YAML hexadecimal scalar."""

class HardwareDumper(yaml.SafeDumper):
    pass

HardwareDumper.add_representer(
    HexInt, lambda dumper, value: dumper.represent_scalar(
        "tag:yaml.org,2002:int", f"0x{value:x}"))

def convert(profile, root=ROOT):
    metadata = {}
    commands = resolve_hardware(profile, 0, root=root, conversion_metadata=metadata)
    result = {"syncManagers": []}
    startup = {}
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
        elif op in ("EcAddEntryDT", "EcAddEntryComplete"):
            _, vendor, product, direction, sm, pdo, index, subindex, dtype, name, *options = args
            if op == "EcAddEntryComplete":
                if dtype not in ("16", "32", "64"):
                    raise ValueError("Unsupported legacy bit width: " + command)
                if options:
                    if name not in ("0", "1") or len(options) != 1:
                        raise ValueError("Unsupported legacy signed entry: " + command)
                    dtype, name, options = ("S" if name == "1" else "U") + dtype, options[0], []
                else:
                    dtype = "U" + dtype
            if options not in ([], ["0"], ["1"]):
                raise ValueError("Unsupported entry options: " + command)
            result.update(vendor=HexInt(vendor, 0), product=HexInt(product, 0))
            key = int(sm, 0), {"1": "output", "2": "input"}[direction]
            group = groups.setdefault(key, {"id": key[0], "direction": key[1], "entries": []})
            entry = dict(name=name, pdo=HexInt(pdo, 0), index=HexInt(index, 0),
                         subindex=HexInt(subindex, 0), type=dtype)
            if options == ["0"]:
                entry["updateInRealtime"] = False
            if name in entries:
                raise ValueError("Duplicate entry: " + name)
            entries[name] = entry
            group["entries"].append(entry)
        elif op == "EcAddEntryAlias":
            _, name, alias = args
            entries[name].setdefault("aliases", []).append(alias)
        elif op == "EcSetSlaveNeedSDOSettings" and args == ["0", "1", "1"]:
            result["requiresSdoSettings"] = True
        elif op in ("EcWriteSdo", "EcAddSdo") and len(args) == 5 and args[0] == "0":
            _, index, subindex, value, width = args
            if width not in ("1", "2", "4"):
                raise ValueError("Unsupported SDO width: " + command)
            width = int(width)
            value = value if value == "cycleNs" else int(value, 0)
            if value == "cycleNs":
                if op != "EcAddSdo" or width != 4:
                    raise ValueError("Unsupported symbolic SDO: " + command)
            elif not 0 <= value < 1 << (8 * width):
                raise ValueError("SDO outside datatype: " + command)
            key = "immediateSdo" if op == "EcWriteSdo" else "queuedSdo"
            startup.setdefault(key, []).append(dict(index=HexInt(index, 0), subindex=HexInt(subindex, 0),
                                                    type="U" + str(8 * width), value=value))
        elif op == "EcSlaveConfigDC" and len(args) == 6 and args[0] == "0":
            if args[2:] != ["cycleNs", "halfCycleNs", "0", "0"] or "dc" in startup:
                raise ValueError("Unsupported DC timing: " + command)
            startup["dc"] = {"assignActivate": HexInt(args[1], 0)}
        elif op == "EcSlaveConfigWatchDog" and len(args) == 3 and args[0] == "0":
            if "watchdog" in startup:
                raise ValueError("Duplicate watchdog: " + command)
            startup["watchdog"] = {"divider": int(args[1], 0), "intervals": int(args[2], 0)}
        else:
            raise ValueError("Unsupported command: " + command)
    if "vendor" not in result or "product" not in result:
        raise ValueError("Missing hardware identity")
    # Explicit engineering validation policy, separate from the legacy command extraction.
    policy_file = root / "hardware/native/policies" / (profile + ".yaml")
    if policy_file.is_file():
        policy = yaml.safe_load(policy_file.read_text())
        if set(policy) != {"motorSettings"} or not result.get("requiresSdoSettings"):
            raise ValueError("Unsupported hardware policy: " + profile)
        result["motorSettings"] = policy["motorSettings"]
        if metadata.get("legacyResetRequested"):
            result["motorSettings"]["allowReset"] = True
    elif metadata.get("legacyResetRequested"):
        startup["resetRequired"] = True
    if "delaySeconds" in metadata:
        startup["delaySeconds"] = metadata["delaySeconds"]
    if startup:
        result["startup"] = startup
    result["syncManagers"] = list(groups.values())
    return {"version": 1, "type": profile, **result}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("profiles", nargs="*")
    args = parser.parse_args()
    descriptions = {name: convert(name) for name in args.profiles or CONVERSION_PROFILES}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, description in descriptions.items():
        (args.output / (name + ".yaml")).write_text(yaml.dump(description, Dumper=HardwareDumper, sort_keys=False))

if __name__ == "__main__":
    main()
