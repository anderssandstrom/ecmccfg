"""Central excitation acceptance on the guarded simulation slit."""
import unittest
from excitation.check import check
from .plc_communication import PLCCommunicationTests


class ExcitationTests(unittest.TestCase):
    def test_central_ownership(self):
        r = self.rig
        r.guard()
        self.addCleanup(lambda: self.assertEqual(r.stop_all(), []))
        r.prepare(self.loop)
        self.assertEqual(r.stop_all(), [])
        axis = 'TR_LO'
        other = 'TR_HI'
        # Encoder selection in prepare() can invalidate the home reference.
        # Establish a stationary reference before excitation preflight.
        if not r.get(axis, '-Homed'):
            position = r.get(axis, '-PosAct')
            saved = {key: r.get(axis, key) for key in
                     ('-HomPos', '-MtnCmd_.DISA', '-MtnCmd_.DISV')}
            try:
                r.put(axis, '-MtnCmd_.DISV', 1)
                r.put(axis, '-MtnCmd_.DISA', 1)
                r.put(axis, '-EnaCmd', 1)
                r.wait(lambda: r.get(axis, '-EnaAct') == 1, 'enable for reference', 6)
                r.put(axis, '-HomPos', position)
                r.put(axis, '-ExeCmd', 0)
                r.put(axis, '-MtnCmd', 10)
                r.put(axis, '-MtnCmdData', 15)
                r.put(axis, '-ExeCmd', 1)
                r.wait(lambda: r.get(axis, '-Homed') == 1
                       and r.get(axis, '-Busy') == 0, 'stationary reference', 10)
                self.assertAlmostEqual(r.get(axis, '-PosAct'), position, delta=.003)
            finally:
                r.put(axis, '-ExeCmd', 0)
                r.put(axis, '-EnaCmd', 0)
                for key, value in saved.items():
                    r.put(axis, key, value)
            r.wait(lambda: r.get(axis, '-EnaAct') == 0, 'disable after reference', 10)
        axis_id = int(r.get(axis, '-Id'))
        def get(key):
            return r.client.get(r.prefix + key)
        def put(key, value):
            return r.client.put(r.prefix + key, value)
        put('MCU-Excite-Axis', axis_id)
        r.wait(lambda: get('MCU-Excite-Axis') == axis_id,
               'central excitation selection')
        origin = r.get(axis, '-PosAct')
        self.assertLess(abs(origin), .02)
        # Dedicated profile: +/-1 mm soft limits, 1 mm/s^2 trajectory
        # acceleration and .04 mm following-error tolerance.
        for key, value in dict(MinPos=origin-.25, MaxPos=origin+.25,
                               MaxVel=.05, MaxAcc=.5, MaxLag=.02).items():
            put('MCU-Excite-' + key, value)
        plc = PLCCommunicationTests('test_plc_long_scalar_writes')
        plc.rig = r
        original = plc.echo(plc.local)
        def concurrent_move():
            r.move(other, .05)
            self.assertAlmostEqual(r.get(other, '-PosAct'), .05, delta=.01)
            self.assertEqual(r.get(other, '-ErrId'), 0)
            try:
                for value in (123.125, -456.25):
                    plc.write(plc.local, value)
                    self.assertIn(get('MCU-Excite-State'), (1, 2, 3))
            finally:
                plc.write(plc.local, original)
        check(get, put, axis, ('ownership', 'disable', 'concurrent'),
              .003, 10, other, concurrent_move)
