"""Strict conversion of a resolved configuration fragment to native commands.

This is not an IOC shell interpreter. Unsupported statements must be handled
explicitly before conversion; never silently drop configuration.
"""
import re

MACRO = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?:=([^{}]*))?\}')
CONFIG = re.compile(r'ecmcConfigOrDie\s+"(Cfg\.[^\r\n]+)"\s*')

ENV_SET = re.compile(r'epicsEnvSet\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?\s*,\s*(.*?)\s*\)')
ENV_UNSET = re.compile(r'epicsEnvUnset\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?\s*\)')


def expand(line, macros):
    def replace(match):
        name, default = match.groups()
        if name in macros:
            return str(macros[name])
        if default is not None:
            return default
        raise ValueError('unresolved macro: ' + name)
    result = MACRO.sub(replace, line)
    if '${' in result or '$(' in result:
        raise ValueError('unsupported or nested macro: ' + result)
    if '\n' in result or '\r' in result:
        raise ValueError('multiline expansion is not supported')
    return result


def convert_fragment(text, macros=None):
    """Return parser commands in original order, without starting runtime."""
    macros = dict(macros or {})
    commands = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            line = expand(line, macros)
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
    return commands
