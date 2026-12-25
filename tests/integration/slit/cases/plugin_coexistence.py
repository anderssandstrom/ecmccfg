"""Opt-in simultaneous Safety and DAQ acceptance tests."""
import unittest
from .daq import DAQSession


class PluginCoexistenceTests(unittest.TestCase):
    def test_daq_continues_during_safety_trip(self):
        r = self.rig
        r.guard()
        d = DAQSession(r)
        command = r.prefix+'SIM:ec0:s23:binaryInput01'
        feedback = r.prefix+'SIM:ec0:s24:binaryOutput01'
        # Require both plugins; a missing record must fail the selected test.
        r.client.get(feedback)
        def cleanup():
            try:
                r.client.put(command, 0)
                self.assertEqual(r.stop_all(), [])
            finally:
                d.stop()
                r.client.put(command, 1)
        self.addCleanup(cleanup)
        r.client.put(command, 1)
        r.prepare(self.loop)
        d.start()
        r.put('TR_LO', '.VELO', .15)
        origin = r.get('TR_LO', '-PosAct')
        target = origin + (.5 if origin <= 0 else -.5)
        r.start_move('TR_LO', target)
        r.wait(lambda: abs(r.get('TR_LO', '-VelAct')) > .04,
               'motion before safety trip', 8)
        before = d.frame('Motion')
        r.client.put(command, 0)
        r.wait(lambda: r.get('TR_LO', '-EnaAct') == 0
               and r.get('TR_HI', '-EnaAct') == 0
               and r.client.get(feedback) == 1,
               'Safety disables blades while DAQ enabled', 10)
        stopped = r.get('TR_LO', '-PosAct')
        self.assertGreater(abs(stopped-target), .03)
        d.fresh('Motion', before)
        d.fresh('Hardware', d.frame('Hardware'))
        r.assert_stays(lambda: abs(r.get('TR_LO', '-PosAct')-stopped) < .015,
                       'no motion replay during acquisition', .5)
        d.stationary()
        r.client.put(command, 1)
        r.reset()
        r.move('TR_LO', origin)
        d.stationary()

    def test_daq_continues_during_excitation_safety_trip(self):
        from excitation.check import check
        r = self.rig
        r.guard()
        d = DAQSession(r)
        command = r.prefix+'SIM:ec0:s23:binaryInput01'
        feedback = r.prefix+'SIM:ec0:s24:binaryOutput01'
        r.client.get(feedback)
        def cleanup():
            try:
                r.client.put(command, 0)
                self.assertEqual(r.stop_all(), [])
            finally:
                d.stop()
                r.client.put(command, 1)
        self.addCleanup(cleanup)
        r.client.put(command, 1)
        r.prepare(self.loop)
        self.assertEqual(r.stop_all(), [])
        def get(key): return r.client.get(r.prefix+key)
        def put(key, value): return r.client.put(r.prefix+key, value)
        axis = 'TR_LO'
        axis_id = int(r.get(axis, '-Id'))
        put('MCU-Excite-Axis', axis_id)
        r.wait(lambda: get('MCU-Excite-Axis') == axis_id, 'excitation selection')
        origin = r.get(axis, '-PosAct')
        self.assertLess(abs(origin), .02)
        for key, value in dict(MinPos=origin-.1, MaxPos=origin+.1,
                               MaxVel=.05, MaxAcc=.5, MaxLag=.02).items():
            put('MCU-Excite-'+key, value)
        d.start()
        def trip():
            before = d.frame('Motion')
            r.client.put(command, 0)
            r.wait(lambda: r.get(axis, '-EnaAct') == 0
                   and r.get('TR_HI', '-EnaAct') == 0
                   and r.client.get(feedback) == 1,
                   'Safety disables axes during excitation', 10)
            d.fresh('Motion', before)
            d.fresh('Hardware', d.frame('Hardware'))
            d.stationary()
        check(get, put, axis, ('protective_stop',), .003, 10,
              protective_stop=trip)
