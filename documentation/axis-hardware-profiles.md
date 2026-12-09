# Axis hardware profiles

## Native expansion and installed profiles (v11.2.4_RC1)

Both IOC YAML loaders call `ecmcExpandHardwareProfiles` before the selected configuration backend. YAML without selectors retains its original filename. Profile YAML is expanded into a temporary file under `ECMC_TMP_DIR`; explicit fields override defaults, and the temporary file is removed after processing. The native resolver uses only the C++ standard library and existing IOC interfaces.

Installed `hwProfile*.profile` files are discovered in `ecmccfg_DIR`: exact hardware script first, exact component second, then the most specific matching component pattern in `hwProfiles.index`. The files use simple key=value lines and conditional sections. The native resolver reads registered OPT channel capabilities. Both ECB and Jinja can consume the expanded YAML; full backend parity and IOC testing are required before release.

### EL72xx limit inputs

For OPT scripts, if INFO2=INPUTS is selected, forward defaults to `binaryInputs01.1` and backward to `binaryInputs01.0`. Otherwise, if TP=1, forward defaults to `touchProbeStatus01.15` and backward to `touchProbeStatus01.7` (live input levels, not latch flags). If both PDOs are mapped, Info2 takes precedence. With neither available, supply explicit limit links. EL7211-9014_STD also supports the Info2 mapping. Use `input.limit.swap: true` or explicit links to match actual wiring; verify direction and active levels before enabling motion.

## Configuration

Use `drive.slave` and `encoder.slave` to select registered hardware; optional master and channel default to the current master and channel 1. Inputs inherit the drive selection unless separately selected. Explicit fields take precedence. For EL7062 incremental feedback, select `encoder.feedback: incremental`; index homing requires the touch-probe mapping. See the [Hugo hardware profile manual](../hugo/content/manual/motion_cfg/hardware_profiles.md) for defaults, examples and commissioning checks.

## Native regression tests

```sh
g++ -std=c++11 -Isrc tests/hardware_profile_core.cpp -o /tmp/hp-core && /tmp/hp-core
g++ -std=c++11 -Isrc tests/hardware_profile_yaml.cpp -o /tmp/hp-yaml && /tmp/hp-yaml
```

The native C++ resolver is the only hardware-profile implementation. Offline tests compile a test-only adapter to the production expander; the existing ECB and Jinja backends consume its expanded YAML. Legacy YAML is not rewritten. No extra runtime dependency is required.
