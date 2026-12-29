"""Synchronous OPC UA transport for shared native ECMC test operations.

Optional dependency: asyncua. A successful write acknowledges the UA service,
not completion of a motion. Motor-record put-notify is deliberately unsupported.
Use a dedicated test runtime with exclusive command ownership.
"""
import math
import threading

from slit.native_mapping import Field, resolve_axis_field


class OpcUaClient:
    def __init__(self, endpoint, prefix, axes, *, fields=None, timeout=1,
                 namespace='urn:ecmc'):
        from asyncua.sync import Client
        self.timeout = timeout
        self.prefix = prefix
        self.axes = dict(axes)
        self.fields = dict(fields or {})
        self.lock = threading.RLock()
        self.nodes = {}
        self.client = Client(endpoint, timeout=timeout)
        self.client.connect()
        try:
            self.ns = self.client.get_namespace_index(namespace)
        except Exception:
            self.client.disconnect()
            raise

    def resolve(self, name):
        if name in self.fields:
            return self.fields[name]
        for axis in sorted(self.axes, key=len, reverse=True):
            root = self.prefix + axis
            if name.startswith(root + '-'):
                return resolve_axis_field(self.axes[axis], name[len(root):])
        raise KeyError('no native mapping for ' + name)

    def node(self, parameter):
        from asyncua import ua
        if parameter not in self.nodes:
            self.nodes[parameter] = self.client.get_node(
                ua.NodeId(parameter, self.ns))
        return self.nodes[parameter]

    def get(self, name):
        field = self.resolve(name)
        with self.lock:
            value = self.node(field.parameter).read_value()
        if field.bit is not None:
            return (int(value) >> field.bit) & 1
        if isinstance(value, (int, float)) and not math.isfinite(value):
            raise RuntimeError('nonfinite native value: ' + name)
        return value

    def put(self, name, value, *, wait=True, notify=True):
        from asyncua import ua
        if not wait and notify:
            raise NotImplementedError('motor-record put-notify is EPICS-specific')
        field = self.resolve(name)
        if not field.writable:
            raise RuntimeError('write refused: ' + name)
        with self.lock:
            node = self.node(field.parameter)
            if field.bit is not None:
                if value not in (0, 1):
                    raise ValueError('control bit requires 0 or 1')
                current = int(node.read_value())
                mask = 1 << field.bit
                value = (current | mask) if value else (current & ~mask)
            kind = node.read_data_type_as_variant_type()
            if kind in (ua.VariantType.Double, ua.VariantType.Float):
                value = float(value)
                if not math.isfinite(value):
                    raise ValueError('nonfinite native write')
            elif kind in (ua.VariantType.Int32, ua.VariantType.UInt32,
                          ua.VariantType.Int64, ua.VariantType.UInt64,
                          ua.VariantType.Int16, ua.VariantType.UInt16,
                          ua.VariantType.SByte, ua.VariantType.Byte):
                if int(value) != value:
                    raise ValueError('integer parameter requires integer value')
                value = int(value)
            node.write_value(ua.Variant(value, kind))
        return None

    def close(self):
        with self.lock:
            self.client.disconnect()
            self.nodes.clear()
