# Central commissioning excitation

Set `ECMC_EXCITE_ENABLE=1` **before** `require ecmccfg`. Default is 0.
Startup configures the core manager, then loads `ecmcExc.db` once using the IOC
prefix. Axis loading never creates excitation records. A core without
`Cfg.SetExcEnable` is supported with excitation disabled; explicit opt-in on
an incompatible core fails before loading central records.

Use matching ECMC, ECMCCFG and configuration GUI versions (v11.2.5_RC2 or
later versions supporting this interface). The legacy `ECMC_AX_EXCITE_ENABLE` macro and
per-axis excitation interface are superseded. No YAML or ECB schema changes
are required. Existing non-excitation axis configurations are unchanged.

Records: `<IOC>:MCU-Excite-{Axis,Mode,Amp,Freq,EndFreq,Duration,RampTime,MinPos,
MaxPos,MaxVel,MaxAcc,MaxLag,Validate,Execute,Stop,State,AbortReason,Progress,
Pos,Vel,Acc}` plus existing clearance diagnostics. Commands take the expected
axis ID, not boolean 1. Selection clears limits; write a complete envelope
after selecting the axis. All command records are passive, PINI=NO.


## Reference step and smooth move

Mode 0 is sine, 1 is the existing smooth move, 2 is linear chirp, and 3 is
reference step. Mode 3 requires the updated core and database (Mode.DRVH=3).
Rebuild/restart the IOC after updating the engineering submodules.

The reference step has a baseline for the first quarter of Duration, a
one-IOC-cycle jump to +Amp, a plateau for half of Duration, and a one-cycle
return followed by observation for the final quarter. RampTime is ignored.
Velocity feed-forward is suppressed during this test and its controlled stop.
The step reference has zero trajectory velocity/acceleration feed-forward.
Actual velocity remains available in the encoder sampler channel.
Step edges bypass reference MaxVel/MaxAcc derivative admission. Instead,
MaxVel bounds measured velocity and the controller's CSV output; MaxAcc bounds
measured encoder acceleration. Exceeding measured-motion limits requests a
stop; an invalid or over-limit controller output is not sent and disables the
axis. Abort reasons 25 and 26 identify velocity/output and acceleration limits.
Existing following-error, position, interlock, feedback and drive protections
remain active. The amplitude plus initial position error must fit MaxLag.

Stopping clearance is recalculated from measured velocity and acceleration,
and a step abort seeds the existing stop trajectory from measured position,
velocity and acceleration rather than reference-edge derivatives. These
commissioning checks are not certified safety limits. Noise in measured
velocity can cause the acceleration check to reject a run.

The GUI previews the sampled step and refuses incompatible Mode records
before execution. Old version-1
parameter files with mode=step load as smooth moves; version-2 files distinguish
the two. Step analysis reports 10–90% actual-position rise time and settling
time from the reference edge, measured before the return edge. Smooth-move
analysis explicitly includes the commanded ramp.
