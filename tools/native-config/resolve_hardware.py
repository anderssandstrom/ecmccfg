#!/usr/bin/env python3
"""Engineering-host prototype: resolve simple hardware scripts, never run on the IOC."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {
    "EK1100": "hardware/Beckhoff_couplers/ecmcEK1100.cmd",
    "EL2008": "hardware/Beckhoff_2XXX/EL/ecmcEL2008.cmd",
}
CONVERSION_PROFILES = {**PROFILES, "EL7041": "hardware/Beckhoff_7XXX/EL/ecmcEL7041.cmd",
                       "EL7211-9014_CSP_ALL": "hardware/Beckhoff_7XXX/EL/ecmcEL7211-9014_CSP_ALL.cmd"}
SHARED = {"ecmcEX70XX.cmd": "hardware/Beckhoff_7XXX/ecmcEX70XX.cmd", "ecmcEX2008.cmd": "hardware/Beckhoff_2XXX/ecmcEX2008.cmd"}
MACRO = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}")
DEFAULT_MACRO = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)(?:=([^{}$]*))?\}")

def resolve_hardware(profile, position, *, verify=True, root=ROOT, conversion_metadata=None):
    profiles = PROFILES if conversion_metadata is None else CONVERSION_PROFILES
    conversion = conversion_metadata is not None
    if type(position) is not int or not 0 <= position <= 65535:
        raise ValueError("Unsupported slave position")
    def find_script(name):
        # Engineering only: resolve an exact basename, never guess an ambiguous include.
        matches = sorted((root / "hardware").rglob(name))
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous hardware script: " + name)
        return matches[0].relative_to(root)
    if profile in profiles:
        source_path = profiles[profile]
    elif conversion and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", profile):
        source_path = find_script("ecmc" + profile + ".cmd")
    else:
        raise ValueError("Unsupported profile")
    env = {"ECMC_EC_SLAVE_NUM": str(position)}
    commands = []

    def expand(line):
        def lookup(match):
            if match[1] in env:
                return env[match[1]]
            if conversion and match[2] is not None:
                return match[2]
            raise KeyError(match[1])
        result = DEFAULT_MACRO.sub(lookup, line) if conversion else MACRO.sub(lambda m: env[m[1]], line)
        if "$" in result:
            raise ValueError("Unresolved macro")
        return result

    def read(relative, depth=0):
        if depth > 4:
            raise ValueError("Hardware include depth exceeded")
        for number, raw in enumerate((root / relative).read_text().splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            try:
                match = re.fullmatch(r'epicsEnvSet\("(\w+)"\s+"([^"]*)"\)', line)
                if match:
                    env[match[1]] = expand(match[2])
                    continue
                if conversion:
                    # A narrowly supported integer channel format used by shared PDO scripts.
                    formatted = re.fullmatch(r'ecmcEpicsEnvSetCalc\("([A-Za-z_][A-Za-z_0-9]*)",\s*([^,]+),\s*"%02x"\)', line)
                    if formatted:
                        value = expand(formatted[2]).strip()
                        if not re.fullmatch(r'(?:[0-9]+|0[xX][0-9a-fA-F]+)', value):
                            raise ValueError("Unsupported channel format expression")
                        number_value = int(value, 16 if value.lower().startswith("0x") else 10)
                        if not 0 <= number_value <= 255:
                            raise ValueError("Channel outside byte range")
                        env[formatted[1]] = f"{number_value:02x}"
                        continue
                    # Only these two sample-period expressions are currently representable.
                    # Unknown calculations must fail instead of guessing device timings.
                    calc = re.fullmatch(r'ecmcEpicsEnvSetCalc\("([A-Za-z_][A-Za-z_0-9]*)",([^"]+)\)', line)
                    if calc:
                        expression = calc[2].replace(" ", "")
                        if expression == "1000/${ECMC_EC_SAMPLE_RATE=1000}*1E6":
                            env[calc[1]] = "cycleNs"
                        elif expand(expression) == "cycleNs/2":
                            env[calc[1]] = "halfCycleNs"
                        else:
                            raise ValueError("Unsupported sample timing expression")
                        continue
                    unset = re.fullmatch(r"epicsEnvUnset\(([A-Za-z_][A-Za-z_0-9]*)\)", line)
                    if unset:
                        env.pop(unset[1], None)
                        continue
                    setting = re.fullmatch(r'epicsEnvSet\(ECMC_EC_STARTUP_DELAY,([^,]+)\)', line)
                    if setting:
                        conversion_metadata["delaySeconds"] = int(expand(setting[1]), 0)
                        continue
                match = re.fullmatch(r'ecmcConfigOrDie "(Cfg\.[^"]+)"', line)
                if match:
                    commands.append(expand(match[1]))
                    continue
                if conversion:
                    check = re.fullmatch(r'ecmcFileExist\(\$\{ecmccfg_DIR\}([\w.-]+\.cmd),\s*1\)', line)
                    if check:
                        if check[1] == "slaveVerify.cmd":
                            if not (root / "scripts/slaveVerify.cmd").is_file():
                                raise ValueError("Missing slaveVerify.cmd")
                        else:
                            find_script(check[1])
                        continue
                include_pattern = (r'\$\{SCRIPTEXEC\}\s+\$\{ecmccfg_DIR\}([\w.-]+\.cmd)(?:\s+"([^"]*)")?'
                                   if conversion else
                                   r'\$\{SCRIPTEXEC\} \$\{ecmccfg_DIR\}([\w.-]+\.cmd)(?: "(RESET=true)")?')
                match = re.fullmatch(include_pattern, line)
                if match:
                    name = match[1]
                    options = {}
                    if match[2]:
                        for argument in expand(match[2]).split(","):
                            option = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*)=([A-Za-z0-9_.+-]+)", argument.strip())
                            if not option or option[1] in options:
                                raise ValueError("Unsupported or duplicate include option")
                            options[option[1]] = option[2]
                    if options and not conversion:
                        raise ValueError("Reset requires explicit engineering policy")
                    if name == "slaveVerify.cmd":
                        if set(options) - {"RESET"} or options.get("RESET", "false") not in ("true", "false", "0", "1"):
                            raise ValueError("Unsupported slaveVerify options")
                        if options.get("RESET") in ("true", "1"):
                            conversion_metadata["legacyResetRequested"] = True
                        # Only the default verification path is supported.
                        # Read the canonical command, not a duplicated mapping.
                        source = (root / "scripts/slaveVerify.cmd").read_text()
                        matches = re.findall(r'^\$\{SLAVE_VERIFY\}ecmcConfigOrDie "(Cfg\.EcSlaveVerify\([^"]+\))"\s*$', source, re.M)
                        if len(matches) != 1:
                            raise ValueError("Unsupported slaveVerify definition")
                        if verify:
                            commands.append(expand(matches[0]))
                    elif name in SHARED or conversion:
                        # SCRIPTEXEC arguments apply only to this include. Keep ordinary
                        # epicsEnvSet side effects but restore overridden argument macros.
                        saved = {key: env.get(key) for key in options}
                        env.update(options)
                        try:
                            read(SHARED[name] if name in SHARED else find_script(name), depth + 1)
                        finally:
                            for key, value in saved.items():
                                if value is None:
                                    env.pop(key, None)
                                else:
                                    env[key] = value
                    else:
                        raise ValueError("Unsupported include")
                    continue
                # Keep the unsupported operation visible in the engineering audit.
                operation = re.match(r"[A-Za-z_][A-Za-z_0-9]*", line)
                raise ValueError("Unsupported statement: " + (operation[0] if operation else "macro/shell expression"))
            except (ValueError, KeyError) as exc:
                raise ValueError(f"{relative}:{number}: {exc}") from exc

    read(source_path)
    return commands

def resolve_bus(slaves, *, verify=True, root=ROOT):
    """Resolve one master (0), in physical bus order, before applying configuration."""
    if not slaves:
        raise ValueError("At least one slave is required")
    commands = ["Cfg.EcSetMaster(0)"]
    for position, profile in enumerate(slaves):
        commands.extend(resolve_hardware(profile, position, verify=verify, root=root))
    commands.append("Cfg.EcApplyConfig(1)")
    return commands

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("position", type=int)
    parser.add_argument("--skip-verification", action="store_true")
    args = parser.parse_args()
    print("\n".join(resolve_hardware(args.profile, args.position, verify=not args.skip_verification)))

if __name__ == "__main__":
    main()
