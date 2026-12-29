#!/usr/bin/env python3
"""Generate a resolved bus command file on the engineering host."""
import argparse
from resolve_hardware import PROFILES, resolve_bus

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="+", choices=list(PROFILES),
                        help="Hardware profiles in physical bus order")
    parser.add_argument("--skip-verification", action="store_true")
    args = parser.parse_args()
    print("\n".join(resolve_bus(args.profiles, verify=not args.skip_verification)))

if __name__ == "__main__":
    main()
