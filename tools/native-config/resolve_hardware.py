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
CONVERSION_PROFILES = {**PROFILES, "EL7041": "hardware/Beckhoff_7XXX/EL/ecmcEL7041.cmd"}
SHARED = {"ecmcEX70XX.cmd": "hardware/Beckhoff_7XXX/ecmcEX70XX.cmd", "ecmcEX2008.cmd": "hardware/Beckhoff_2XXX/ecmcEX2008.cmd"}
MACRO = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}")

def resolve_hardware(profile, position, *, verify=True, root=ROOT, conversion_metadata=None):
    profiles = PROFILES if conversion_metadata is None else CONVERSION_PROFILES
    if profile not in profiles or type(position) is not int or not 0 <= position <= 65535:
        raise ValueError("Unsupported profile or slave position")
    env = {"ECMC_EC_SLAVE_NUM": str(position)}
    commands = []

    def expand(line):
        result = MACRO.sub(lambda m: env[m[1]], line)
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
                match = re.fullmatch(r'ecmcConfigOrDie "(Cfg\.[^"]+)"', line)
                if match:
                    commands.append(expand(match[1]))
                    continue
                match = re.fullmatch(r'\$\{SCRIPTEXEC\} \$\{ecmccfg_DIR\}([\w.-]+\.cmd)(?: "(RESET=true)")?', line)
                if match:
                    name = match[1]
                    if match[2] and name != "slaveVerify.cmd":
                        raise ValueError("Unsupported include options")
                    if name == "slaveVerify.cmd":
                        if match[2]:
                            if conversion_metadata is None:
                                raise ValueError("Reset requires explicit engineering policy")
                            conversion_metadata["legacyResetRequested"] = True
                        # Only the default verification path is supported.
                        # Read the canonical command, not a duplicated mapping.
                        source = (root / "scripts/slaveVerify.cmd").read_text()
                        matches = re.findall(r'^\$\{SLAVE_VERIFY\}ecmcConfigOrDie "(Cfg\.EcSlaveVerify\([^"]+\))"\s*$', source, re.M)
                        if len(matches) != 1:
                            raise ValueError("Unsupported slaveVerify definition")
                        if verify:
                            commands.append(expand(matches[0]))
                    elif name in SHARED:
                        read(SHARED[name], depth + 1)
                    else:
                        raise ValueError("Unsupported include")
                    continue
                raise ValueError("Unsupported statement")
            except (ValueError, KeyError) as exc:
                raise ValueError(f"{relative}:{number}: {exc}") from exc

    read(profiles[profile])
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
