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
        for key, value in dict(MinPos=origin-.1, MaxPos=origin+.1,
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
