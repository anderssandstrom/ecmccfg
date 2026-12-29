#!/usr/bin/env python3
"""Generate a resolved bus command file on the engineering host."""
import argparse
from pathlib import Path
import sys

# Engineering-host only; reuse the existing strict fragment converter.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/jinja2'))
from native_commands import convert_fragment
from resolve_hardware import PROFILES, resolve_bus

def generate_startup(profiles, axis_fragments=(), verify=True):
    commands = resolve_bus(profiles, verify=verify)
    for fragment in axis_fragments:
        commands.extend(convert_fragment(fragment))
    return commands


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="+", choices=list(PROFILES),
                        help="Hardware profiles in physical bus order")
    parser.add_argument("--skip-verification", action="store_true")
    parser.add_argument('--axis-fragment', action='append', type=Path, default=[],
                        help='Rendered native axis fragment (repeat in axis order)')
    args = parser.parse_args()
    try:
        commands = generate_startup(args.profiles,
                                    [p.read_text(encoding='utf-8') for p in args.axis_fragment],
                                    verify=not args.skip_verification)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print("\n".join(commands))

if __name__ == "__main__":
    main()
