"""Explicit mappings for common ECMC axis fields, not EPICS motor records.

Bit writes require a serialized read/modify/write of the native control word.
The transport must reject unmapped names rather than invent values.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Field:
    parameter: str
    bit: Optional[int] = None
    writable: bool = False


AXIS_FIELDS = {
    '-PosAct': Field('actpos'),
    '-PosSet': Field('setpos'),
    '-VelAct': Field('actvel'),
    '-ErrId': Field('errorid'),
    '-WrnId': Field('warningid'),
    '-MtnCmd': Field('command', writable=True),
    '-MtnCmdData': Field('cmddata', writable=True),
    '-TgtPosCmd': Field('targpos', writable=True),
    '-TgtVelCmd': Field('targvelo', writable=True),
    '-EnaCmd': Field('control', 0, True),
    '-ExeCmd': Field('control', 1, True),
    '-StpCmd': Field('control', 2, True),
    '-EnaCmd-RB': Field('status', 0),
    '-EnaAct': Field('status', 1),
    '-ExeCmd-RB': Field('status', 2),
    '-Busy': Field('status', 3),
    '-AtTarget': Field('status', 4),
    '-LimFwd': Field('status', 6),
    '-LimBwd': Field('status', 7),
    '-HomeSwitch': Field('status', 8),
    '-Homed': Field('status', 9),
    '-InStartup': Field('status', 16),
    '-Blocked': Field('status', 23),
}


def resolve_axis_field(axis_id, suffix):
    if not isinstance(axis_id, int) or axis_id < 0:
        raise ValueError('invalid ECMC axis ID')
    field = AXIS_FIELDS[suffix]
    return Field(f'ax{axis_id}.{field.parameter}', field.bit, field.writable)
