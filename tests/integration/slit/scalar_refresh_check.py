#!/usr/bin/env python3
"""Run against the dedicated SIMSLIT simulation IOC after startup."""
import argparse
import time
import epics

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--prefix", default="SIMSLIT:")
parser.add_argument("--idle", type=float, default=3.0)
args = parser.parse_args()
base = args.prefix + "PlcTest-"
if not args.prefix.startswith("SIMSLIT"):
    parser.error("Use the dedicated SIMSLIT simulation namespace")

def read(name):
    value = epics.caget(base + name, timeout=3, use_monitor=False)
    if value is None:
        raise RuntimeError("Cannot read " + base + name)
    return value

def wait_for(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("Timed out waiting for expected PLC value")

# Do not create CA channels before the initial idle interval.
time.sleep(args.idle)
first = read("Counter")
assert first > 0
internal = read("InternalEcho")
assert internal > 0
wait_for(lambda: read("Counter") > first and read("InternalEcho") > internal)
# Verify asynchronous monitor delivery, not just explicit reads.
samples = []
pv = epics.PV(base + "Counter", auto_monitor=True)
callback = pv.add_callback(lambda value=None, **kw: samples.append(value))
try:
    wait_for(lambda: len(set(v for v in samples if v is not None)) >= 3)
finally:
    pv.remove_callback(callback)
    pv.disconnect()

original = read("Input")
try:
    for value in (5, -3, 0):
        assert epics.caput(base + "Input", value, wait=True, timeout=3) == 1
        wait_for(lambda: abs(read("Output") - 2 * value) < 1e-9)
finally:
    epics.caput(base + "Input", original, wait=True, timeout=3)
print("PASS: scalar readback, monitor, internal counter and write/read")
