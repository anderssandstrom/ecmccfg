# Motion best-practice examples using hardware profiles

Parallel copy of [../motion/](../motion/README.md), with the same directory
structure, hardware and component configuration, application-specific YAML
parameters and PLCs. The hardware profile selections replace standard drive
and encoder PDO links where supported. Explicit status, control, limits,
latches, calibration, scaling, polarity and safety-related overrides are
retained when appropriate.

Use ECMCCFG v11.2.4_RC1 for the native hardware profile expansion. Both IOC loaders now expand selectors before invoking the configured backend. The native resolver is shared by both backends; no Jinja hardware-profile resolver remains. Some examples still use HP_* selector macros. Review module versions and actual rack positions before starting hardware.

| Example | Profile usage |
| --- | --- |
| pvt/el7041_0052 | EL7041 drive and internal encoder |
| stepper_bissc/el7041_el5042 | EL7041 and EL5042 |
| stepper_bissc/el7062_el5042_CSP | EL7062 CSP and EL5042 |
| stepper_bissc/el7062_el5042_CSV | ED7062 CSV and EL5042 (external position feedback) |
| stepper_bissc_hw_subst | EL7041 and EL5042, substitution-based hardware |
| stepper_bissc_no_mr | EL7041 and EL5042, motor record disabled |
| stepper_incremental/el7047_el5102 | EL7047 and EL5102 |
| stepper_incremental/el7047_el5112 | EL7047 and EL5112 ABC index homing |
| stepper_incremental/ex7062_CSP | EL7062 CSP and incremental encoder |
| stepper_incremental/ex7062_CSV | ED7062 CSV (registered EL7062 component) |
| stepper_openloop_asr | EL7041, autosave/restore |
| stepper_openloop_mr_rtry_bissc | EL7041 and EL5042, motor-record retry |
| syncs/mirror | Physical EL7041/EL5042 axes; explicit virtual axes |
| syncs/slit | Physical EL7041 axes; explicit virtual axes |
| servo/csv | EP7211-0034_STD CSV (registered EL7211_OCT component), absolute encoder |
| smaract/mcs2 | Retained explicit: no MCS2 profile |

The offline parity test `python -m pytest -vv tests/test_motion_profile_parity.py`
compares the generated executable commands for both trees. The explicit comparison references account for documented changes to optional inputs, diagnostic defaults, unused status links and the new CSV example. All other executable commands are compared strictly.

The original examples are available for reference and comparison. These are
example configurations, not a certification of machine safety or live
hardware operation. Verify all generated links and actual hardware before
enabling motion.

See [axis hardware profiles](../../../../documentation/axis-hardware-profiles.md)
for details.

## Reading and overriding profile defaults

The YAML examples show the settings supplied by the hardware profile as
commented-out YAML under the corresponding drive, encoder and input sections.
These comments are documentation only: the native resolver supplies the live
values at IOC startup. Existing explicit settings (including calibration and
diagnostic overrides) take precedence and are not repeated as defaults.

Uncomment a setting at its documented indentation to override it. Where an
entire input, limit or latch mapping is commented out, uncomment the required
parent mapping as well, without duplicating an existing mapping. The PDO
suffixes illustrate the indicated example channel; adapt them if changing
channels or hardware. Limit links shown with an active `swap: true` already
reflect the swap; when overriding both links explicitly, remove the swap
setting to retain that assignment. Always verify explicit links against the
actual hardware. The resolver remains the source of truth.

## Commissioning and safety

These examples illustrate configuration patterns, not verified machine limits.
Before enabling motion, verify engineering-unit scaling, encoder direction,
limit-switch assignment and polarity, travel range, motor currents, and
following-error and velocity thresholds on the actual hardware. Where software
limits remain disabled, no validated travel range is assumed; establish it
before enabling motion. Constant ONE links are placeholders, not protective
inputs. Software monitoring is not a substitute for independent safety systems.

The enabled velocity monitoring thresholds are illustrative (including 1080
deg/s for the 720 deg/s EL7062 examples). Adjust to the physical machine.
The autosave example uses degrees and the startup gate; existing saved values
must be checked for unit compatibility before restoring them.

### EtherCAT master selection

Omit `drive.master` and `encoder.master` to use the current `ECMC_EC_MASTER_ID` (fallback 0). Explicit EtherCAT links in YAML can use `ec$(ECMC_EC_MASTER_ID=0).s...`. Specify a master explicitly only when selecting a different master.

For an EL7062 internal open-loop counter, select the same slave and channel for drive and encoder, and set `encoder.feedback: openloop`. Use `input.limit.swap: true` to exchange inherited forward/backward limit inputs. Always validate the actual limit polarity and scaling before motion; ONE links are placeholders, not physical end-stop protection.
