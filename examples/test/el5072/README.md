# EL5072 inductive position sensor

The Beckhoff EL5072 supports LVDT, RVDT and inductive half-bridge
sensors. Its nominal measurement resolution is 24 bits. For a linear
sensor the terminal calculates position in nanometers (1 count = 1 nm)
from the sensor parameters and outputs it as a signed 32-bit integer.

## Solartron AS/25/G example

[el5072_solartron_as-25-g.script](el5072_solartron_as-25-g.script)
configures channel 2 in four-wire mode for a sensor calibrated at
3 V RMS, 5 kHz, sensitivity 21.99 mV/V/mm and +/-25 mm.

| Wire | CH2 terminal | Signal |
| --- | ---: | --- |
| Red | 5 | Excitation + |
| Blue | 13 | Excitation - |
| White | 6 | Signal + |
| Green | 14 | Signal - |
| Yellow | - | Center tap, insulated and disconnected |
| Screen | Shield/FE | Cable shield |

Excitation voltage and frequency are common to both channels.
Connection type, impedance, sensitivity and range are per-channel
settings. The example uses high input impedance; verify the scaling
against a known displacement because the sensor was calibrated with
a 50 kOhm load. Increase the overall sensor range if the mechanical
travel exceeds +/-25 mm. Check position direction before using the
sensor for motion feedback.

The startup example uses local module versions (`sandst_a`); adjust
these to match your installation.

## ECMC encoder scaling

The hardware configuration uses `S32_TO_U32`, which adds 2^31
(2147483648) to the signed position. This moves the counter overflow
away from zero without losing resolution.

For millimeters, the absolute encoder offset must compensate for
that conversion:

```yaml
encoder:
  unit: mm
  numerator: 1
  denominator: 1000000
  type: 1
  bits: 32
  absBits: 32
  absOffset: -2147.483648
  position: ec0.s$(ENC_SID).positionActual${ENC_CH=02}
```

Add any mechanical zero correction to `absOffset` separately.
The 32-bit encoder width describes the data representation, not
the physical measurement resolution.

## Hardware PV scaling

The EL5072 database now displays signed positions in mm by default
for both channels: actual position, latch position, position command
and command readback. The conversion is

`position_mm = (unsigned_counts - 2147483648) / 1000000`.

The underlying ECMC EtherCAT entries are unchanged. The hardware PV
scaling is independent of the motion encoder YAML configuration.

To restore the previous unsigned raw-count PV convention:

```bash
${SCRIPTEXEC} ${ecmccfg_DIR}addSlave.cmd, "SLAVE_ID=7,HW_DESC=EL5072,MACROS='ASLO=1,AOFF=0,EGU=Counts'"
```

These records use `asynFloat64`, which applies `ASLO` and `AOFF`
(not the record fields `ESLO` and `EOFF`). The old ESLO/EOFF
startup macro names are supported as aliases.

If a client writes a position command or uses alarm thresholds in
raw counts, update it for mm or restore the previous scaling.

## References

- [Beckhoff EL5072 position output](https://infosys.beckhoff.com/content/1033/el5072/8004902667.html)
- [LVDT wiring](https://infosys.beckhoff.com/content/1033/el5072/9829997323.html)
- [CoE configuration](https://infosys.beckhoff.com/content/1033/el5072/8124121227.html)
