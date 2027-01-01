#!/usr/bin/env python3
"""Engineering-host prototype: resolve simple hardware scripts, never run on the IOC."""
import argparse
import ast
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

def integer_expression(expression):
    """Restricted integer/affine timing evaluation; never execute Python code."""
    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return None, node.value
        if isinstance(node, ast.Name) and node.id in ("cycleNs", "halfCycleNs"):
            return node.id, 0
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            base, value = walk(node.operand)
            if isinstance(node.op, ast.USub):
                if base:
                    raise ValueError("Unsupported negative symbolic timing")
                value = -value
            return base, value
        if isinstance(node, ast.BinOp):
            left_base, left = walk(node.left)
            right_base, right = walk(node.right)
            if isinstance(node.op, ast.Add) and not (left_base and right_base):
                return left_base or right_base, left + right
            if isinstance(node.op, ast.Sub) and not right_base:
                return left_base, left - right
            if isinstance(node.op, ast.Div) and not right_base and right:
                if left_base == "cycleNs" and left == 0 and right == 2:
                    return "halfCycleNs", 0
                if not left_base and left % right == 0:
                    return None, left // right
        raise ValueError("Unsupported integer/timing expression")
    try:
        base, offset = walk(ast.parse(expression.strip(), mode="eval").body)
    except SyntaxError as exc:
        raise ValueError("Unsupported integer/timing expression") from exc
    if not -(1 << 31) <= offset < 1 << 31:
        raise ValueError("Integer/timing expression outside signed range")
    return (base + (f"{offset:+d}" if offset else "")) if base else str(offset)

def boolean_expression(expression):
    """Evaluate only literal comparisons and boolean combinations."""
    expression = expression.strip()
    # Legacy ECMC also accepts a single '=' in numeric equality comparisons.
    equality = re.fullmatch(r"(-?\d+)\s*=\s*(-?\d+)", expression)
    if equality:
        expression = f"{equality[1]} == {equality[2]}"
    def literal(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, str):
            return node.value
        if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and
                isinstance(node.operand, ast.Constant) and type(node.operand.value) is int):
            return -node.operand.value
        raise ValueError("Unsupported conditional operand")
    def walk(node):
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = literal(node.left), literal(node.comparators[0])
            if type(left) is not type(right):
                raise ValueError("Mixed conditional operand types")
            op = node.ops[0]
            if type(left) is str and not isinstance(op, (ast.Eq, ast.NotEq)):
                raise ValueError("Unsupported string ordering comparison")
            if isinstance(op, ast.Eq):
                return left == right
            if isinstance(op, ast.NotEq):
                return left != right
            if isinstance(op, ast.Lt):
                return left < right
            if isinstance(op, ast.LtE):
                return left <= right
            if isinstance(op, ast.Gt):
                return left > right
            if isinstance(op, ast.GtE):
                return left >= right
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            values = [walk(item) for item in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        raise ValueError("Unsupported conditional expression")
    try:
        return walk(ast.parse(expression, mode="eval").body)
    except SyntaxError as exc:
        raise ValueError("Unsupported conditional expression") from exc

def resolve_hardware(profile, position, *, verify=True, root=ROOT, conversion_metadata=None,
                     parameters=None):
    profiles = PROFILES if conversion_metadata is None else CONVERSION_PROFILES
    conversion = conversion_metadata is not None
    if type(position) is not int or not 0 <= position <= 65535:
        raise ValueError("Unsupported slave position")
    def find_script(name, include=False):
        # Engineering only: resolve an exact basename, never guess an ambiguous include.
        matches = sorted((root / "hardware").rglob(name))
        if include:
            matches += sorted((root / "scripts").rglob(name))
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
    if parameters:
        if not conversion:
            raise ValueError("Parameters are engineering conversion only")
        for key, value in parameters.items():
            value = str(value)
            if (not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key) or
                    key in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE") or
                    not re.fullmatch(r"[A-Za-z0-9_.+-]+", value)):
                raise ValueError("Unsupported conversion parameter: " + key)
            env[key] = value
    commands = []
    conditional_names = set()

    def expand(line, depth=0):
        if not conversion:
            result = MACRO.sub(lambda m: env[m[1]], line)
        else:
            # Match balanced macro braces; resolve a nested default only when
            # its outer macro is absent. Never expand shell substitutions.
            if depth > 16:
                raise ValueError("Macro nesting limit exceeded")
            parts = []
            cursor = 0
            while True:
                start = line.find("${", cursor)
                if start < 0:
                    parts.append(line[cursor:])
                    break
                parts.append(line[cursor:start])
                end = start + 2
                level = 1
                while end < len(line) and level:
                    if line.startswith("${", end):
                        level += 1
                        end += 2
                        continue
                    if line[end] == "}":
                        level -= 1
                    end += 1
                if level:
                    raise ValueError("Unterminated macro")
                name, separator, default = line[start+2:end-1].partition("=")
                if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
                    raise ValueError("Unsupported macro name")
                if name in env:
                    parts.append(env[name])
                elif separator:
                    parts.append(expand(default, depth+1))
                else:
                    raise KeyError(name)
                cursor = end
            result = "".join(parts)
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
                if conversion:
                    # Prefixes produced by an evaluated ternary may disable a
                    # line or issue an explicit failure, never run a shell.
                    prefix = re.match(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}", line)
                    if prefix and prefix[1] in env and prefix[1] in conditional_names:
                        line = (env[prefix[1]] + line[prefix.end():]).strip()
                        if not line or line.startswith("#"):
                            continue
                    if line.startswith("ecmcExit"):
                        raise ValueError("Canonical configuration rejected: " + line)
                    setting = re.fullmatch(r'epicsEnvSet\(\s*(?:"([^"]+)"|([^,\s]+))\s*(?:,\s*|\s+)(?:"([^"]*)"|([^,\s()]+))\s*\)', line)
                    if setting:
                        key = expand(setting[1] if setting[1] is not None else setting[2])
                        value = expand(setting[3] if setting[3] is not None else setting[4])
                        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key):
                            raise ValueError("Unsupported environment name")
                        if key in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"):
                            raise ValueError("Hardware script changes a topology-owned macro: " + key)
                        if key == "ECMC_EC_STARTUP_DELAY":
                            conversion_metadata["delaySeconds"] = int(value, 0)
                        env[key] = value
                        conditional_names.discard(key)
                        continue
                    ternary = re.fullmatch(r'ecmcEpicsEnvSetCalcTernary\(\s*(\w+)\s*,\s*"([^"]*)"\s*,\s*(?:"([^"]*)"|([^,()]+))\s*,\s*(?:"([^"]*)"|([^,()]+))\s*\)', line)
                    if ternary:
                        if ternary[1] in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"):
                            raise ValueError("Conditional changes a topology-owned macro")
                        truth = boolean_expression(expand(ternary[2]))
                        quoted, bare = (ternary[3], ternary[4]) if truth else (ternary[5], ternary[6])
                        env[ternary[1]] = expand(quoted if quoted is not None else bare.strip())
                        conditional_names.add(ternary[1])
                        continue
                match = re.fullmatch(r'epicsEnvSet\("(\w+)"\s+"([^"]*)"\)', line)
                if match:
                    env[match[1]] = expand(match[2])
                    continue
                if conversion:
                    # A narrowly supported integer channel format used by shared PDO scripts.
                    formatted = re.fullmatch(r'ecmcEpicsEnvSetCalc\("([A-Za-z_][A-Za-z_0-9]*)",\s*([^,]+),\s*"%02x"\)', line)
                    if formatted:
                        if formatted[1] in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"):
                            raise ValueError("Calculation changes a topology-owned macro")
                        value = expand(formatted[2]).strip()
                        if not re.fullmatch(r'(?:[0-9]+|0[xX][0-9a-fA-F]+)', value):
                            raise ValueError("Unsupported channel format expression")
                        number_value = int(value, 16 if value.lower().startswith("0x") else 10)
                        if not 0 <= number_value <= 255:
                            raise ValueError("Channel outside byte range")
                        env[formatted[1]] = f"{number_value:02x}"
                        conditional_names.discard(formatted[1])
                        continue
                    # Map the canonical measured cycle to a symbolic value;
                    # other arithmetic is restricted to integers/affine timing.
                    calc = re.fullmatch(r'ecmcEpicsEnvSetCalc\("([A-Za-z_][A-Za-z_0-9]*)",\s*(?:"([^"]+)"|([^",]+))\)', line)
                    if calc:
                        if calc[1] in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"):
                            raise ValueError("Calculation changes a topology-owned macro")
                        expression = (calc[2] if calc[2] is not None else calc[3]).strip()
                        if expression.replace(" ", "") == "1000/${ECMC_EC_SAMPLE_RATE=1000}*1E6":
                            env[calc[1]] = "cycleNs"
                        else:
                            env[calc[1]] = integer_expression(expand(expression))
                        conditional_names.discard(calc[1])
                        continue
                    unset = re.fullmatch(r"epicsEnvUnset\(([A-Za-z_][A-Za-z_0-9]*)\)", line)
                    if unset:
                        if unset[1] in ("ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"):
                            raise ValueError("Unset changes a topology-owned macro")
                        env.pop(unset[1], None)
                        conditional_names.discard(unset[1])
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
                            find_script(check[1], include=True)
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
                        if set(options) & {"ECMC_EC_SLAVE_NUM", "ECMC_EC_SAMPLE_RATE"}:
                            raise ValueError("Include changes a topology-owned macro")
                        saved = {key: env.get(key) for key in options}
                        saved_conditional_names = conditional_names.intersection(options)
                        conditional_names.difference_update(options)
                        env.update(options)
                        try:
                            read(SHARED[name] if name in SHARED else find_script(name, include=True), depth + 1)
                        finally:
                            for key, value in saved.items():
                                if value is None:
                                    env.pop(key, None)
                                else:
                                    env[key] = value
                            conditional_names.difference_update(options)
                            conditional_names.update(saved_conditional_names)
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
