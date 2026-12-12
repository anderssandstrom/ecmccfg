# Position-loop autotune (development)

This is a proposed interface, not an implemented IOC configuration. No startup commands or records are installed by this change.

Initial target: ECMC CSV outer position controller. Drive velocity/current gains remain unchanged. Pure CSP, external trajectory and coupled axes are excluded initially.

Configuration must be opt-in per axis and default disabled. Require explicit maximum displacement, velocity, acceleration and following error; enforce configured soft limits and existing interlocks. No automatic enabling, homing or gain writes. Require enabled, homed, stationary, fault-free axis with valid feedback, local trajectory ownership and exclusive commissioning ownership. Reject concurrent motion commands. Account for controller deadband and feedforward in identification; do not silently alter either.

Proposed interface (names not finalized): configure waveform, start, abort, state, progress, failure reason, RT cycle counter and capture status. Use existing command serialization and acquisition infrastructure. Capture applied position reference, actual position, position error, controller output, actual velocity and cycle index synchronously. Reject incomplete or clipped captures. A controlled abort must use the existing motion stop path; never drop a nonzero excitation offset abruptly. Hardware faults retain existing priority and behavior.

No new RT threads. Keep inactive path minimal. Validate using simulation first, then bounded hardware commissioning. Gain proposals remain offline until explicit user approval and independent validation; no automatic EEPROM writes.
