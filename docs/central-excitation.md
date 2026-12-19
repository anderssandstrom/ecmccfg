# Central commissioning excitation

Set `ECMC_EXCITE_ENABLE=1` **before** `require ecmccfg`. Default is 0.
Startup configures the core manager, then loads `ecmcExc.db` once using the IOC
prefix. Axis loading never creates excitation records. A core without
`Cfg.SetExcEnable` is supported with excitation disabled; explicit opt-in on
an incompatible core fails before loading central records.

Use matching autotune branches. The legacy `ECMC_AX_EXCITE_ENABLE` macro and
per-axis excitation interface are superseded. No YAML or ECB schema changes
are required. Existing non-excitation axis configurations are unchanged.

Records: `<IOC>:MCU-Excite-{Axis,Mode,Amp,Freq,EndFreq,Duration,RampTime,MinPos,
MaxPos,MaxVel,MaxAcc,MaxLag,Validate,Execute,Stop,State,AbortReason,Progress,
Pos,Vel,Acc}` plus existing clearance diagnostics. Commands take the expected
axis ID, not boolean 1. Selection clears limits; write a complete envelope
after selecting the axis. All command records are passive, PINI=NO.
