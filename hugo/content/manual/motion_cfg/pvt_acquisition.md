---
title: Independent PVT acquisition
---
Enable the optional readback before iocInit using `addPVTReadback.cmd`. The existing ecmcRTLog port is reused. Select a compiled profile with `PVT-DAQ-Profile`, execute the sequence and wait for completion, then write 1 to `PVT-DAQ-Read`. Read Count, AxisCount, Run, Valid, Time (seconds), Axes, PosAct and PosErr. Position and error arrays are axis-major: index = axis_index * Count + trigger_index. Partial results after abort are invalid but may be inspected. Readback is on demand, outside RT. Configure MAX_VALUES to accommodate the largest scan; ensure the Channel Access array byte limit is sufficient (eight bytes per double). The snapshot is shared; serialize read requests from multiple clients. No records are loaded by default.

## Online trajectory loading

No predefined profile is required when the optional PVT infrastructure is enabled. Write a complete float64 array to `PVT-Load` and wait for put completion. Check `PVT-LoadStatus` (zero on success). All values are numeric, including integer headers. Format:

```text
profile_id, axis_count,
axis_id, relative, acquisition_samples, point_count,
time_ms, position, velocity, ...,
[next axis header and points ...]
```

Profile IDs 0–31; relative is 0 or 1; 2–4096 points per axis; acquisition capacity at most 4096. Times must start at zero and increase strictly; all axes must have the same end time. Position is in configured axis units, velocity in units/s. A successful load replaces the profile atomically, or creates it if new. Invalid or busy loads preserve the previous profile. Example: profile 2, one axis 5, relative, 100 acquisition samples, two points:

```python
payload = [2, 1, 5, 1, 100, 2, 0, 0, 0, 1000, 0.1, 0]
# caput(prefix + 'PVT-Load', payload, wait=True)
```

Loading does not execute motion. Use a sequence Move PVT step referencing the loaded profile. Configure MAX_LOAD to hold the entire payload (2 + sum(4 + 3*point_count)); the default accommodates four axes with 256 points each. Ensure EPICS_CA_MAX_ARRAY_BYTES is large enough for the configured records on both client and IOC. Serialize load and readback requests from multiple clients.

## Default waveform capacities

The optional records default to MAX_AXES=4, MAX_SAMPLES=256, MAX_VALUES=1024 and MAX_LOAD=3090. This is 43,152 bytes (about 42.1 KiB) of waveform payload storage, excluding record overhead and internal trajectory/snapshot storage. MAX_LOAD limits the complete encoded profile, not the point count of each individual axis. Increase the startup macros together for larger scans; internal ECMC profile limits are unchanged. A readback that exceeds the EPICS waveform capacities can be truncated; check returned lengths against Count and AxisCount before using the results.

For example, for eight axes with 1000 points and acquisition samples each:

```bash
${SCRIPTEXEC} ${ecmccfg_DIR}addPVTReadback.cmd, "MAX_AXES=8,MAX_SAMPLES=1000,MAX_VALUES=8000,MAX_LOAD=24034"
```
