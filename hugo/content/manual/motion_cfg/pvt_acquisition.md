---
title: Independent PVT acquisition
---
Enable the optional readback before iocInit using `addPVTReadback.cmd`. The existing ecmcRTLog port is reused. Select a compiled profile with `PVT-DAQ-Profile`, execute the sequence and wait for completion, then write 1 to `PVT-DAQ-Read`. Read Count, AxisCount, Run, Valid, Time (seconds), Axes, PosAct and PosErr. Position and error arrays are axis-major: index = axis_index * Count + trigger_index. Partial results after abort are invalid but may be inspected. Readback is on demand, outside RT. Configure MAX_VALUES to accommodate the largest scan; ensure the Channel Access array byte limit is sufficient (eight bytes per double). The snapshot is shared; serialize read requests from multiple clients. No records are loaded by default.
