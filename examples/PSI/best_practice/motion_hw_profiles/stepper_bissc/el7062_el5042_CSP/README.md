# ED7062 / EL5042 — CSP

Use `startup.cmd` in this directory. ED7062 channel 1 at slave 19, EL5042 channel 1 at slave 9, EL2819 at slave 2. The external BiSS-C encoder is used for position feedback; the internal counter is configured as the CSP drive encoder. See the YAML for scaling and calibration. Verify travel limits, tuning and actual limit polarity before enabling motion.

Older EL7062 firmware reportedly has a CSV internal-counter discontinuity on disable; see the [original example](../../../motion/stepper_bissc/el7062_el5042/README.md). The adjacent CSV example is for commissioning with external position feedback.
