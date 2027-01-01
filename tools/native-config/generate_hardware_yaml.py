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

MAX_COMMAND_INT = (1 << 31) - 1

def signed_command_int(value):
    number = int(value, 0)
    if not -(1 << 31) <= number <= MAX_COMMAND_INT:
        raise ValueError("Value outside signed command range: " + value)
    return number

def timing_value(value, nonnegative=False):
    symbolic = re.fullmatch(r"(cycleNs|halfCycleNs)([+-]\d+)?", value)
    if symbolic:
        offset = int(symbolic[2] or "0")
        if not -(1 << 31) <= offset <= MAX_COMMAND_INT:
            raise ValueError("Timing offset outside signed command range: " + value)
        return {"base": symbolic[1], "offsetNs": offset} if offset else symbolic[1]
    result = signed_command_int(value)
    if nonnegative and result < 0:
        raise ValueError("Negative DC cycle: " + value)
    return result

class HexInt(int):
    """Integer rendered as a YAML hexadecimal scalar."""

class HardwareDumper(yaml.SafeDumper):
    pass

HardwareDumper.add_representer(
    HexInt, lambda dumper, value: dumper.represent_scalar(
        "tag:yaml.org,2002:int", f"0x{value:x}"))

def convert(profile, root=ROOT, parameters=None):
    metadata = {}
    commands = resolve_hardware(profile, 0, root=root, conversion_metadata=metadata, parameters=parameters)
    result = {"syncManagers": []}
    startup = {}
    groups = {}
    entries = {}
    names = set()
    identified = False
    required_channels = set()
    sdo_addresses = {"immediateSdo": set(), "queuedSdo": set()}
    sum_check_addresses = set()

    def endpoint_timing(direction):
        if direction not in ("1", "2"):
            raise ValueError("Invalid endpoint timing direction")
        return startup.setdefault("timing", {}).setdefault({"1": "output", "2": "input"}[direction], {})

    def set_timing(direction, key, value):
        endpoint = endpoint_timing(direction)
        if key in endpoint:
            raise ValueError("Duplicate endpoint timing declaration: " + key)
        endpoint[key] = value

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
                # Mirrors the core's three overloads: width/name, width/sign/name,
                # and width/name/updateInRealtime. Bitfields ignore signedness.
                if dtype not in ("1", "2", "3", "4", "8", "16", "32", "64"):
                    raise ValueError("Unsupported legacy bit width: " + command)
                signed = False
                if options and name in ("0", "1"):
                    if len(options) != 1:
                        raise ValueError("Unsupported legacy signed entry: " + command)
                    signed, name, options = name == "1", options[0], []
                dtype = ("B" if int(dtype) <= 4 else "S" if signed else "U") + dtype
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
        elif op == "EcSetSlaveNeedSDOSettings":
            if len(args) != 3 or args[0] != "0" or args[2] != "1":
                raise ValueError("Unsupported SDO channel requirement: " + command)
            # One-based channel range from the shared ECMC core.
            if not re.fullmatch(r"[0-9]+", args[1]):
                raise ValueError("Invalid SDO requirement channel: " + command)
            channel = int(args[1], 10)
            if not 1 <= channel <= 256:
                raise ValueError("Invalid SDO requirement channel: " + command)
            required_channels.add(channel)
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
            address = bounded(index, 65535), bounded(subindex, 255)
            if not address[0] or address[0] == 0x1011 or address in sdo_addresses[key]:
                raise ValueError("Invalid or duplicate startup SDO address: " + command)
            sdo_addresses[key].add(address)
            startup.setdefault(key, []).append(dict(index=HexInt(address[0]), subindex=HexInt(address[1]),
                                                    type="U" + str(8 * width), value=value))
        elif op == "EcSlaveConfigDC" and len(args) == 6 and args[0] == "0":
            if "dc" in startup:
                raise ValueError("Duplicate DC configuration: " + command)
            activate = bounded(args[1], 65535)
            if not activate:
                raise ValueError("Invalid DC activation: " + command)
            dc = {"assignActivate": HexInt(activate)}
            # Preserve the compact legacy catalog when it describes the same timings.
            timings = [timing_value(value, index in (0, 2)) for index, value in enumerate(args[2:])]
            if timings != ["cycleNs", "halfCycleNs", 0, 0]:
                dc.update(zip(("sync0CycleNs", "sync0ShiftNs", "sync1CycleNs", "sync1ShiftNs"), timings))
            startup["dc"] = dc
        elif op == "EcSetSlaveTimingSource" and len(args) == 3 and args[0] == "0":
            if args[2] not in ("0", "1", "2") or (args[2] != "0" and "dc" not in startup):
                raise ValueError("Invalid endpoint timing source: " + command)
            set_timing(args[1], "source", {"0": "cycleOnly", "1": "sync0", "2": "sync1"}[args[2]])
        elif op == "EcSetSlaveTimingOverride" and len(args) == 5 and args[0] == "0":
            set_timing(args[1], "override", {"cycleOffset": signed_command_int(args[2]),
                                             "eventOffsetNs": timing_value(args[3]),
                                             "uncertaintyNs": bounded(args[4], MAX_COMMAND_INT)})
        elif op == "EcSetSlaveTimingUpdateDivisor" and len(args) == 3 and args[0] == "0":
            divisor = bounded(args[2], MAX_COMMAND_INT)
            if not divisor:
                raise ValueError("Invalid timing update divisor: " + command)
            set_timing(args[1], "updateDivisor", divisor)
        elif op == "EcAddStartupSdoU32SumCheck" and len(args) == 7 and args[0] == "0":
            first = bounded(args[1], 65535), bounded(args[2], 255)
            second = bounded(args[3], 65535), bounded(args[4], 255)
            max_each, max_sum = bounded(args[5], MAX_COMMAND_INT), bounded(args[6], MAX_COMMAND_INT)
            addresses = tuple(sorted((first, second)))
            if (first[0] in (0, 0x1011) or second[0] in (0, 0x1011) or first == second or
                    not max_each or max_sum < max_each or addresses in sum_check_addresses):
                raise ValueError("Invalid or duplicate U32 sum check: " + command)
            sum_check_addresses.add(addresses)
            startup.setdefault("u32SumChecks", []).append({
                "first": {"index": HexInt(first[0]), "subindex": HexInt(first[1])},
                "second": {"index": HexInt(second[0]), "subindex": HexInt(second[1])},
                "maxEach": max_each, "maxSum": max_sum})
        elif op == "EcSlaveConfigWatchDog" and len(args) == 3 and args[0] == "0":
            if "watchdog" in startup:
                raise ValueError("Duplicate watchdog: " + command)
            divider, intervals = bounded(args[1], 65535), bounded(args[2], 65535)
            if not intervals:
                raise ValueError("Invalid watchdog intervals: " + command)
            startup["watchdog"] = {"divider": divider, "intervals": intervals}
        else:
            raise ValueError("Unsupported command: " + command)
    if not identified:
        raise ValueError("Missing explicit hardware identity (standalone script required)")
    # New conversions are catalog/planning artifacts until physically qualified.
    # Preserve the four existing profiles and their established safety policy.
    if profile not in CONVERSION_PROFILES or parameters:
        result["offlineOnly"] = True
    # Preserve the old catalog syntax for a single required channel 1.
    if required_channels == {1}:
        result["requiresSdoSettings"] = True
    elif required_channels:
        result["requiredSdoChannels"] = sorted(required_channels)
    # Explicit engineering validation policy, separate from legacy command extraction.
    policy_file = root / "hardware/native/policies" / (profile + ".yaml")
    reset_requested = metadata.get("legacyResetRequested", False)
    if policy_file.is_file():
        policy = yaml.safe_load(policy_file.read_text())
        if not isinstance(policy, dict):
            raise ValueError("Unsupported hardware policy: " + profile)
        if set(policy) == {"motorSettings"} and required_channels == {1}:
            result["motorSettings"] = policy["motorSettings"]
            if reset_requested:
                result["motorSettings"]["allowReset"] = True
                reset_requested = False
        elif set(policy) == {"motorSettingsByChannel"}:
            policies = policy["motorSettingsByChannel"]
            if (not isinstance(policies, dict) or not policies or
                    any(type(channel) is not int or channel not in required_channels for channel in policies)):
                raise ValueError("Motor policy channel lacks SDO guard: " + profile)
            result["motorSettingsByChannel"] = policies
        else:
            raise ValueError("Unsupported hardware policy: " + profile)
    if reset_requested:
        startup["resetRequired"] = True
    if "delaySeconds" in metadata:
        delay = metadata["delaySeconds"]
        if not 0 <= delay <= 3600:
            raise ValueError("Startup delay outside catalog range")
        startup["delaySeconds"] = delay
    if startup:
        result["startup"] = startup
    result["syncManagers"] = list(groups.values())
    return {"version": 1, "type": profile, **result}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("profiles", nargs="*")
    parser.add_argument("--define", action="append", default=[], metavar="NAME=VALUE",
                        help="Set an engineering conversion macro (write to a separate output directory)")
    args = parser.parse_args()
    parameters = {}
    for definition in args.define:
        key, separator, value = definition.partition("=")
        if not separator or key in parameters:
            parser.error("Expected unique --define NAME=VALUE")
        parameters[key] = value
    descriptions = {name: convert(name, parameters=parameters) for name in args.profiles or CONVERSION_PROFILES}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, description in descriptions.items():
        (args.output / (name + ".yaml")).write_text(yaml.dump(description, Dumper=HardwareDumper, sort_keys=False))

if __name__ == "__main__":
    main()
