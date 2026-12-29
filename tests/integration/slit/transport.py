"""Communication boundary for slit acceptance tests.

Client is the existing EPICS implementation. Keep its semantics unchanged;
other backends must implement get, put and close, including write completion.
Logical PV names still require a backend-specific mapping.
"""
import math
import threading
from typing import Protocol


class Transport(Protocol):
    def get(self, name): ...
    def put(self, name, value, *, wait=True, notify=True): ...
    def close(self): ...


class Client:
    def __init__(self, factory, timeout=1):
        self.factory, self.timeout, self.pvs = factory, timeout, {}

    def pv(self, name):
        if name not in self.pvs:
            pv = self.factory(name, auto_monitor=False)
            self.pvs[name] = pv
            if not pv.wait_for_connection(timeout=self.timeout):
                raise RuntimeError('cannot connect: ' + name)
        return self.pvs[name]

    def get(self, name):
        pv = self.pv(name)
        # A connected CA channel can occasionally time out under IOC load.
        # Retry only missing read replies, never motion writes, nonfinite
        # values, or disconnected channels. Keep the extra delay bounded.
        for attempt in range(2):
            value = pv.get(use_monitor=False, timeout=self.timeout)
            if value is not None:
                if not math.isfinite(value):
                    raise RuntimeError('nonfinite numeric PV: ' + name)
                return value
            if not pv.connected:
                raise RuntimeError('numeric PV disconnected: ' + name)
        raise RuntimeError(f'cannot read numeric PV: {name}, connected={pv.connected}, '
                           f'two read attempts, timeout={self.timeout}s per attempt')

    def put(self, name, value, *, wait=True, notify=True):
        pv = self.pv(name)
        if not pv.connected or not pv.write_access:
            raise RuntimeError(f'write refused: {name}, connected={pv.connected}, write_access={pv.write_access}')
        complete = threading.Event() if not wait and notify else None
        extra = {'use_complete': True, 'callback': lambda **_kwargs: complete.set()} if complete is not None else {}
        status = pv.put(value, wait=wait, timeout=self.timeout, **extra)
        if status != 1:
            raise RuntimeError(f'write failed: {name}, value={value!r}, result={status!r}, '
                               f'wait={wait}, timeout={self.timeout}s')
        return complete

    def close(self):
        for pv in self.pvs.values():
            pv.disconnect()


