"""Strict conversion of a resolved configuration fragment to native commands.

This is not an IOC shell interpreter. Unsupported statements must be handled
explicitly before conversion; never silently drop configuration.
"""
import ast
import math
import operator
import re

MACRO = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?:=([^{}]*))?\}')
CALC_MACRO = re.compile(r'\$\{([^{}]+)\}')
CONFIG = re.compile(r'ecmcConfigOrDie\s+"(Cfg\.[^\r\n]+)"\s*')

ENV_SET = re.compile(r'epicsEnvSet\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?\s*,\s*(.*?)\s*\)')
ENV_UNSET = re.compile(r'epicsEnvUnset\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?\s*\)')

CALC = re.compile(r'ecmcEpicsEnvSetCalc\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?\s*,\s*([\'"])(.*?)\2\s*\)')
IF = re.compile(r'ecmcIf\(\s*"([^"]+)"\s*(?:,\s*([A-Za-z_]\w*)\s*,\s*([A-Za-z_]\w*)\s*)?\)')
END_IF = re.compile(r'ecmcEndIf\(\s*(?:([A-Za-z_]\w*)\s*,\s*([A-Za-z_]\w*)\s*)?\)')
COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
           ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub,
          ast.Mult: operator.mul, ast.Div: operator.truediv,
          ast.Mod: operator.mod}
FUNCTIONS = {'ceil': math.ceil, 'floor': math.floor, 'abs': abs,
             'min': min, 'max': max,
             'clamp': lambda x, lo, hi: min(max(x, lo), hi)}


def calculate(expression):
    """Evaluate only finite numeric arithmetic and explicitly allowed functions."""
    if len(expression) > 1024:
        raise ValueError('calculation too long')

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            value = BINARY[type(node.op)](visit(node.left), visit(node.right))
        elif (isinstance(node, ast.Compare) and len(node.ops) == 1
              and type(node.ops[0]) in COMPARE):
            value = int(COMPARE[type(node.ops[0])](visit(node.left), visit(node.comparators[0])))
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            value = visit(node.operand)
            if isinstance(node.op, ast.USub):
                value = -value
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in FUNCTIONS and not node.keywords):
            value = FUNCTIONS[node.func.id](*(visit(arg) for arg in node.args))
        else:
            raise ValueError('unsupported calculation syntax')
        if not math.isfinite(value):
            raise ValueError('non-finite calculation')
        return value

    try:
        return visit(ast.parse(expression, mode='eval').body)
    except (SyntaxError, ArithmeticError, TypeError, RecursionError) as error:
        raise ValueError('invalid calculation: ' + expression) from error


def expand(line, macros):
    def replace(match):
        name, default = match.groups()
        if name in macros:
            return str(macros[name])
        if default is not None:
            return default
        raise ValueError('unresolved macro: ' + name)
    # Resolve innermost substitutions first, with bounded recursion.
    result = line
    for _ in range(32):
        expanded = MACRO.sub(replace, result)
        if expanded == result:
            # Only numeric expressions are allowed in non-name macro bodies.
            def replace_calculation(match):
                expression = match.group(1)
                if MACRO.fullmatch(match.group(0)):
                    return match.group(0)
                return format(calculate(expression), '.17g')
            expanded = CALC_MACRO.sub(replace_calculation, result)
            if expanded == result:
                break
        result = expanded
        if len(result) > 65536:
            raise ValueError('macro expansion too large')
    else:
        raise ValueError('macro expansion depth exceeded')
    if '${' in result or '$(' in result:
        raise ValueError('unsupported or recursive macro: ' + result)
    if '\n' in result or '\r' in result:
        raise ValueError('multiline expansion is not supported')
    return result


def convert_fragment(text, macros=None):
    """Return parser commands in original order, without starting runtime."""
    macros = dict(macros or {})
    commands = []
    conditions = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            # Skip inactive prefixed statements before expanding their arguments.
            for names, selected in reversed(conditions):
                for index, name in enumerate(names):
                    prefix = '${' + name + '}'
                    if line.startswith(prefix):
                        line = line[len(prefix):].lstrip() if index == selected else ''
                        break
                if not line:
                    break
            if not line:
                continue
            line = expand(line, macros)
            match = IF.fullmatch(line)
            if match:
                expression, yes, no = match.groups()
                names = (yes or 'IF_TRUE', no or 'IF_FALSE')
                if names[0] == names[1] or any(n in macros for n in names) or any(
                        n in active for active, _ in conditions for n in names):
                    raise ValueError('conditional flag collision')
                conditions.append((names, 0 if calculate(expression) else 1))
                continue
            match = END_IF.fullmatch(line)
            if match:
                yes, no = match.groups()
                names = (yes or 'IF_TRUE', no or 'IF_FALSE')
                if not conditions or conditions[-1][0] != names:
                    raise ValueError('unmatched ecmcEndIf')
                conditions.pop()
                continue
            if line.startswith('ecmcExit'):
                raise ValueError('configuration requested exit')
            match = CALC.fullmatch(line)
            if match:
                name, _, expression = match.groups()
                macros[name] = format(calculate(expression), '.17g')
                continue
            match = ENV_SET.fullmatch(line)
            if match:
                name, value = match.groups()
                if value.startswith(('"', "'")):
                    if len(value) < 2 or value[-1] != value[0] or value[0] in value[1:-1]:
                        raise ValueError('unsupported quoted variable value')
                    value = value[1:-1]
                elif any(char in value for char in ',()"\''):
                    raise ValueError('unsupported unquoted variable value')
                macros[name] = value
                continue
            match = ENV_UNSET.fullmatch(line)
            if match:
                macros.pop(match.group(1), None)
                continue
            match = CONFIG.fullmatch(line)
            if not match:
                raise ValueError('unsupported statement: ' + line)
            commands.append(match.group(1))
        except ValueError as error:
            raise ValueError(f'line {number}: {error}') from error
    if conditions:
        raise ValueError('unterminated ecmcIf')
    return commands
