---
title: Independent PVT acquisition
---
Enable the optional readback before iocInit using `addPVTReadback.cmd`. The existing ecmcRTLog port is reused. Select a compiled profile with `PVT-DAQ-Profile`, execute the sequence and wait for completion, then write 1 to `PVT-DAQ-Read`. Read Count, AxisCount, Run, Valid, Time (seconds), Axes, PosAct and PosErr. Position and error arrays are axis-major: index = axis_index * Count + trigger_index. Partial results after abort are invalid but may be inspected. Readback is on demand, outside RT. Configure MAX_VALUES to accommodate the largest scan; ensure the Channel Access array byte limit is sufficient (eight bytes per double). The snapshot is shared; serialize read requests from multiple clients. No records are loaded by default.

## Online trajectory upload

No predefined profile is required when the optional PVT infrastructure is enabled. Write a complete float64 array to `PVT-Upload` and wait for put completion. Check `PVT-UploadStatus` (zero on success). All values are numeric, including integer headers. Format:

```text
profile_id, axis_count,
axis_id, relative, acquisition_samples, point_count,
time_ms, position, velocity, ...,
[next axis header and points ...]
````

Profile IDs 0–31; relative is 0 or 1; 2–4096 points per axis; acquisition capacity at most 4096. Times must start at zero and increase strictly; all axes must have the same end time. Position is in configured axis units, velocity in units/s. A successful upload replaces the profile atomically, or creates it if new. Invalid or busy uploads preserve the previous profile. Example: profile 2, one axis 5, relative, 100 acquisition samples, two points:

```python
payload = [2, 1, 5, 1, 100, 2, 0, 0, 0, 1000, 0.1, 0]
# caput(prefix + 'PVT-Upload', payload, wait=True)
```

Upload does not execute motion. Use a sequence Move PVT step referencing the uploaded profile. Configure MAX_UPLOAD to hold the entire payload (2 + sum(4 + 3*point_count)); the default accommodates 16 axes with 4096 points each. Ensure EPICS_CA_MAX_ARRAY_BYTES is large enough for the configured records on both client and IOC. Serialize upload and readback requests from multiple clients.
