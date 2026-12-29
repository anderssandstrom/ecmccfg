"""Strict conversion of a resolved configuration fragment to native commands.

This is not an IOC shell interpreter. Unsupported statements must be handled
explicitly before conversion; never silently drop configuration.
"""
import re

MACRO = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?:=([^{}]*))?\}')
CONFIG = re.compile(r'ecmcConfigOrDie\s+"(Cfg\.[^\r\n]+)"\s*')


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
            match = CONFIG.fullmatch(line)
            if not match:
                raise ValueError('unsupported statement: ' + line)
            commands.append(match.group(1))
        except ValueError as error:
            raise ValueError(f'line {number}: {error}') from error
    return commands
