"""Hardware-free checks of the shared native axis mapping and transport."""
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'integration'))
from slit.native_mapping import resolve_axis_field
from slit.opcua_transport import OpcUaClient

assert resolve_axis_field(5, '-PosAct').parameter == 'ax5.actpos'
assert resolve_axis_field(6, '-Busy').bit == 3
assert resolve_axis_field(6, '-StpCmd').bit == 2

class Node:
    def __init__(self, value, kind):
        self.value, self.kind = value, kind
        self.writes = []
    def read_value(self):
        return self.value
    def read_data_type_as_variant_type(self):
        return self.kind
    def write_value(self, variant):
        self.value = variant.Value
        self.writes.append(variant.Value)

names = ('Double', 'Float', 'Int32', 'UInt32', 'Int64', 'UInt64',
         'Int16', 'UInt16', 'SByte', 'Byte')
types = SimpleNamespace(**{name: name for name in names})
ua = SimpleNamespace(VariantType=types,
                     Variant=lambda value, kind: SimpleNamespace(Value=value, kind=kind))
nodes = {'ax5.control': Node(0x80, types.Int32),
         'ax5.status': Node(8, types.UInt32),
         'ax5.actpos': Node(1.25, types.Double),
         'ax5.targpos': Node(0., types.Double)}
client = OpcUaClient.__new__(OpcUaClient)
client.prefix, client.axes, client.fields = 'TEST:', {'TR_LO': 5}, {}
client.lock = threading.RLock()
client.node = nodes.__getitem__

def rejects(exception, fn):
    try:
        fn()
    except exception:
        return
    raise AssertionError('expected ' + exception.__name__)

with patch.dict(sys.modules, {'asyncua': SimpleNamespace(ua=ua)}):
    assert client.get('TEST:TR_LO-Busy') == 1
    assert client.get('TEST:TR_LO-PosAct') == 1.25
    client.put('TEST:TR_LO-EnaCmd', 1)
    client.put('TEST:TR_LO-ExeCmd', 1)
    client.put('TEST:TR_LO-ExeCmd', 0)
    assert nodes['ax5.control'].writes == [0x81, 0x83, 0x81]
    client.put('TEST:TR_LO-TgtPosCmd', 2)
    assert nodes['ax5.targpos'].value == 2.0
    rejects(ValueError, lambda: client.put('TEST:TR_LO-TgtPosCmd', float('nan')))
    rejects(ValueError, lambda: client.put('TEST:TR_LO-EnaCmd', 2))
    rejects(RuntimeError, lambda: client.put('TEST:TR_LO-PosAct', 9))
    rejects(KeyError, lambda: client.get('TEST:TR_LO.VAL'))
    rejects(NotImplementedError, lambda: client.put('TEST:TR_LO-EnaCmd', 1, wait=False))
    assert nodes['ax5.control'].writes == [0x81, 0x83, 0x81]
    assert nodes['ax5.targpos'].writes == [2.0]

print('Native mapping: status bits, typed writes, control preservation and rejected unsupported operations.')
