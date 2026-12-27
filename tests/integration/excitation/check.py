#!/usr/bin/env python3
"""Explicit live acceptance test for a dedicated CSV simulation axis."""
import argparse
import math
import time
import os

ACTIVE = (1, 2, 3, 5, 7)
TERMINAL = (0, 4, 6)

def check(get, put, axis, cases, amplitude, duration, other_axis=None, concurrent_move=None, protective_stop=None):
    def g(key): return get(axis + "-" + key)
    def p(key, value): return put(axis + "-" + key, value)
    def e(key): return get("MCU-Excite-" + key)
    def w(key, value): return put("MCU-Excite-" + key, value)
    def selected():
        # Process the input record to read the actual driver backing value.
        w("Axis-RB.PROC", 1)
        return e("Axis-RB")
    def require(ok, message):
        if not ok: raise AssertionError(message)
    def wait(predicate, description, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(): return
            time.sleep(.05)
        raise AssertionError(f"{description}: state={e('State')}, reason={e('AbortReason')}, busy={g('Busy')}, error={g('ErrId')}")
    require(get("MCU-Cfg-Sim-Mode") == 1, "Refusing motion outside simulation")
    require(g("Busy") == 0 and g("ErrId") == 0 and e("State") in TERMINAL,
            "Dedicated axis must be idle, error-free and not exciting")
    axis_id = int(g("Id"))
    require(axis_id > 0 and selected() == axis_id,
            "Select the dedicated axis and configure its envelope in the GUI first")
    keys = ("Mode","MinPos","MaxPos","MaxVel","MaxAcc","MaxLag","Amp","Freq","Duration","RampTime")
    original = {key:e(key) for key in keys}
    original_enable = g("EnaAct")
    require(original_enable == 0, "Start with drive disabled")
    require(original["MinPos"] < original["MaxPos"] and original["MaxVel"] > 0
            and original["MaxAcc"] > 0 and original["MaxLag"] > 0,
            "Configure and validate protection limits in GUI first")
    origin = g("PosAct")
    require(original["MinPos"] + amplitude < origin < original["MaxPos"] - amplitude,
            "Insufficient configured position window")
    settings = dict(original, Mode=0, Amp=amplitude, Freq=1., Duration=duration, RampTime=0.)
    def configure(values):
        for key,value in values.items(): w(key,value)
    def validate(reason=0):
        w("Validate",axis_id)
        # Explicitly process the diagnostic record, as the GUI does.
        w("AbortReason.PROC",1)
        actual = e("AbortReason")
        if actual != reason:
            diagnostics = {}
            for key in ("BoundVel", "BoundAcc", "StopDec", "StopJerk", "StopMargin",
                        "EffectiveLo", "EffectiveHi", "Origin", "MinPos", "MaxPos",
                        "Amp", "Freq", "RampTime", "MaxLag"):
                try:
                    diagnostics[key] = e(key)
                except Exception as error:
                    diagnostics[key] = str(error)
            for key in ("PosAct", "PosSet", "Homed", "CfgDLLM-RB", "CfgDHLM-RB"):
                try:
                    diagnostics[axis + "-" + key] = g(key)
                except Exception as error:
                    diagnostics[axis + "-" + key] = str(error)
            raise AssertionError(f"Expected validation reason {reason}, got {actual}; "
                                 f"diagnostics={diagnostics}")
        require(g("Busy") == 0, "Validation caused motion")
    def start():
        w("Execute",axis_id)
        wait(lambda:e("State") in ACTIVE,"excitation start")
    def finish():
        wait(lambda:e("State") == 4 and g("Busy") == 0,"published Complete state",duration+15)
        require(e("AbortReason") == 0 and g("ErrId") == 0,"Unexpected fault at completion")
        require(abs(e("Progress")-100)<.01,"Progress did not reach 100")
        time.sleep(1.2)
        require(e("State")==4,"Complete state did not persist")
    def power_off():
        p("EnaCmd",0)
        wait(lambda:g("EnaAct")==0,"drive disabled")
    def manual():
        p("EnaCmd",1)
        wait(lambda:g("EnaAct")==1,"manual enable")
    def rejected(key, value):
        # CA may report a failed write or acknowledge record processing with
        # an asyn alarm. Verify the observable state in either case.
        try: w(key, value)
        except RuntimeError: pass
        actual = selected()
        require(actual == axis_id,
                f"Unexpected axis selection: requested={value}, accepted={actual}, "
                f"command record={e('Axis')}, state={e('State')}")
        if key == "Axis":
            print(f"Rejected axis request {value}: accepted={actual}, "
                  f"command record={e('Axis')}", flush=True)
            # Output VAL is the request, not the accepted driver selection.
            # The explicit input readback above is authoritative.

    try:
        configure(settings)
        if "ownership" in cases:
            require(other_axis is not None, "Ownership test requires --other-axis")
            other_id = int(get(other_axis + "-Id"))
            require(other_id > 0 and other_id != axis_id, "Distinct second axis required")
            require(get(other_axis + "-Busy") == 0 and get(other_axis + "-EnaAct") == 0,
                    "Second axis must be idle and disabled")
            rejected("Execute", other_id)
            require(g("Busy") == 0 and get(other_axis + "-Busy") == 0,
                    "Wrong-axis command caused motion")
            manual()
            validate()
            start()
            rejected("Axis", other_id)
            rejected("Stop", other_id)
            require(e("State") in ACTIVE, "Wrong-axis command interrupted excitation")
            require(get(other_axis + "-Busy") == 0 and get(other_axis + "-EnaAct") == 0,
                    "Rejected ownership request activated second axis")
            finish()
            power_off()
            w("Axis", other_id)
            wait(lambda:selected() == other_id, "idle ownership transfer")
            require(all(e(key) == 0 for key in ("MinPos","MaxPos","MaxVel","MaxAcc","MaxLag")),
                    "Axis selection inherited protection limits")
            w("Axis", axis_id)
            wait(lambda:selected() == axis_id, "restore original selection")
            configure(settings)
            print("PASS central ownership and envelope reset",flush=True)
        if "protective_stop" in cases:
            require(protective_stop is not None, "Protective stop callback required")
            manual()
            validate()
            start()
            protective_stop()
            wait(lambda:e("State")==6 and g("Busy")==0 and g("EnaAct")==0,
                 "protective stop aborts excitation")
            print("PASS protective stop during excitation",flush=True)
        if "concurrent" in cases:
            require(concurrent_move is not None, "Concurrent motion callback required")
            manual()
            validate()
            start()
            concurrent_move()
            require(e("State") in ACTIVE, "Excitation interrupted by other axis")
            finish()
            power_off()
            print("PASS concurrent ordinary axis motion",flush=True)
        if "disable" in cases:
            manual()
            validate()
            start()
            wait(lambda:e("State")==2,"active waveform")
            power_off()
            wait(lambda:e("State")==6 and g("Busy")==0,
                 "disable abort and idle")
            require(g("ErrId")==0,"Disable raised axis error")
            require(abs(e("Vel"))<1e-9 and abs(e("Acc"))<1e-9,
                    "Stale excitation derivatives after disable")
            manual()
            for _ in range(20):
                require(e("State") not in ACTIVE and g("Busy")==0,
                        "Re-enable restarted excitation")
                time.sleep(.05)
            validate()
            start()
            finish()
            power_off()
            print("PASS disable abort and explicit restart",flush=True)
        if "repeat" in cases:
            for index in range(5):
                manual()
                validate()
                start()
                finish()
                power_off()
                print(f"PASS consecutive excitation {index+1}/5",flush=True)
        if "auto" in cases:
            power_off()
            validate()
            start()
            finish()
            wait(lambda:g("EnaAct")==0,"automatic disable",90)
            print("PASS auto-enable/disable",flush=True)
        if "stop" in cases:
            for phase in (1,2,3):
                manual()
                validate()
                start()
                wait(lambda:e("State")==phase,f"phase {phase}",duration+5)
                w("Stop",axis_id)
                wait(lambda:e("State")==6 and g("Busy")==0,"published Aborted state")
                require(g("ErrId")==0,"STOP raised axis error")
                power_off()
                print(f"PASS STOP phase {phase}",flush=True)
        if "invalid" in cases:
            manual()
            # Keep the allowed protection limits unchanged.
            w("Freq",1000)
            validate(24)
            configure(settings)
            power_off()
            print("PASS excessive frequency rejected without motion",flush=True)
    finally:
        # Always request a stop and disable; restore settings only when idle.
        try:
            if selected() == axis_id: w("Stop",axis_id)
        finally:
            p("EnaCmd",0)
        wait(lambda:g("Busy")==0 and g("EnaAct")==0,"cleanup idle and disabled")
        if selected() != axis_id:
            w("Axis",axis_id)
            wait(lambda:selected() == axis_id,"restore original selection")
        configure(original)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",action="store_true")
    parser.add_argument("--prefix",default="SIMIOC:")
    parser.add_argument("--axis",default="M1")
    parser.add_argument("--other-axis",help="Second idle, disabled simulation axis for ownership test")
    parser.add_argument("--amplitude",type=float,default=.003)
    parser.add_argument("--duration",type=int,default=10)
    parser.add_argument("--case",choices=("repeat","auto","stop","invalid","ownership","disable"),action="append")
    args=parser.parse_args()
    cases=args.case or ("repeat","auto","stop","invalid")
    if "ownership" in cases and not args.other_axis:
        parser.error("--case ownership requires --other-axis")
    if not args.run:
        print("Plan only:",args.prefix+args.axis,cases)
        return
    if not args.prefix.startswith("SIM") or not args.prefix.endswith(":"):
        parser.error("A dedicated SIM prefix ending in ':' is required")
    if not math.isfinite(args.amplitude) or not 0<args.amplitude<=.05 or not 6<=args.duration<=60:
        parser.error("Use amplitude in (0,.05] and duration 6–60 seconds")
    os.environ.setdefault("EPICS_CA_AUTO_ADDR_LIST","NO")
    os.environ.setdefault("EPICS_CA_ADDR_LIST","127.0.0.1")
    from epics import PV
    pvs={}
    def pv(key):
        if key not in pvs: pvs[key]=PV(args.prefix+key,auto_monitor=False)
        return pvs[key]
    def get(key):
        value=pv(key).get(use_monitor=False,timeout=2)
        if value is None or not math.isfinite(value): raise RuntimeError("Cannot read "+key)
        return value
    def put(key,value):
        if pv(key).put(value,wait=True,timeout=2)!=1: raise RuntimeError("Cannot write "+key)
    check(get,put,args.axis,cases,args.amplitude,args.duration,args.other_axis)

if __name__=="__main__":
    main()
