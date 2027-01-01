#!/usr/bin/env python3
"""Generate declarative hardware descriptions from canonical ECMC snippets."""
import argparse
from pathlib import Path
import re
import yaml
from resolve_hardware import ROOT, CONVERSION_PROFILES, resolve_hardware

# Core datatype names, including the additional types supported for offline planning.
PDO_TYPES = {"B1", "B2", "B3", "B4", "U8", "S8", "U16", "S16",
             "U32", "S32", "U64", "S64", "F32", "F64",
             "S8_TO_U8", "S16_TO_U16", "S32_TO_U32", "S64_TO_U64"}

def bounded(value, maximum):
    number = int(value, 0)
    if not 0 <= number <= maximum:
        raise ValueError("Field outside range: " + value)
    return number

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
    names = set()
    identified = False

    def identity(vendor, product):
        vendor, product = HexInt(bounded(vendor, 0xffffffff)), HexInt(bounded(product, 0xffffffff))
        if "vendor" in result and (result["vendor"], result["product"]) != (vendor, product):
            raise ValueError("Conflicting hardware identity")
        result.update(vendor=vendor, product=product)

    def reserve_name(name):
        if not re.fullmatch(r"[A-Za-z0-9_]+", name) or name in names:
            raise ValueError("Invalid or duplicate PDO name: " + name)
        names.add(name)

    for command in commands:
        match = re.fullmatch(r"Cfg\.(\w+)\((.*)\)", command)
        if not match:
            raise ValueError(command)
        op, args = match[1], match[2].split(",")
        if op in ("EcSlaveVerify", "EcAddSlave"):
            if len(args) != 4 or args[:2] != ["0", "0"]:
                raise ValueError("Unsupported hardware identity command: " + command)
            identity(args[2], args[3])
            identified = True
        elif op == "EcSetSlavePortWiringCheckEnable":
            if len(args) != 2 or args[0] != "0" or args[1] not in ("0", "1"):
                raise ValueError("Unsupported port wiring check: " + command)
            result["portWiringCheck"] = args[1] == "1"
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
            if args[0] != "0" or dtype not in PDO_TYPES or direction not in ("1", "2"):
                raise ValueError("Unsupported PDO mapping: " + command)
            identity(vendor, product)
            key = bounded(sm, 15), {"1": "output", "2": "input"}[direction]
            if any(other[0] == key[0] and other != key for other in groups):
                raise ValueError("Conflicting sync manager direction")
            group = groups.setdefault(key, {"id": key[0], "direction": key[1], "entries": []})
            entry = dict(name=name, pdo=HexInt(bounded(pdo, 65535)), index=HexInt(bounded(index, 65535)),
                         subindex=HexInt(bounded(subindex, 255)), type=dtype)
            if options == ["0"]:
                entry["updateInRealtime"] = False
            reserve_name(name)
            entries[name] = entry
            group["entries"].append(entry)
        elif op == "EcAddEntryAlias":
            position, name, alias = args
            if position != "0" or name not in entries:
                raise ValueError("Invalid PDO alias target: " + command)
            reserve_name(alias)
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
    if not identified:
        raise ValueError("Missing explicit hardware identity (standalone script required)")
    # New conversions are catalog/planning artifacts until physically qualified.
    # Preserve the four existing profiles and their established safety policy.
    if profile not in CONVERSION_PROFILES:
        result["offlineOnly"] = True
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
