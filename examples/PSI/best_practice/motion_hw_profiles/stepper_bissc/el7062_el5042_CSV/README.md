# ED7062 / EL5042 — CSV

Same hardware and stage calibration as the adjacent CSP example, with centralized ECMC position control and velocity setpoints. ED7062 channel 1 (slave 19), EL5042 channel 1 (slave 9), EL2819 (slave 2). No secondary open-loop encoder is required. The drive scaling assumes 1 mm/rev and 8000 rev/s full scale; verify against the installed drive configuration. Controller gains are initial commissioning values, not validated CSV tuning.

Older EL7062 firmware reportedly exhibits an internal-counter jump on disable in CSV. Verify firmware and behaviour on the actual terminal. Verify scaling, limit polarity and travel limits before enabling motion; soft limits in the copied configuration are disabled pending commissioning.
