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
        axis = 'TR_LO'
        axis_id = int(r.get(axis, '-Id'))
        def dec_trace(stage):
            transport = r.open_text_commands()
            try:
                values = {key: r.text_command(f'GetAxis{key}({axis_id})', query=True)
                          for key in ('Dec', 'EmergDeceleration')}
                values.update({key: r.get(axis, key) for key in
                               ('.VELO', '.ACCL', '-PosAct', '-Homed')})
                print(f'\n{self.loop} {stage}: {values}', flush=True)
                return values
            finally:
                r.close_text_commands(transport)
        dec_trace('before prepare')
        r.prepare(self.loop)
        dec_trace('after prepare')
        self.assertEqual(r.stop_all(), [])
        def get(key): return r.client.get(r.prefix+key)
        def put(key, value): return r.client.put(r.prefix+key, value)
        axis = 'TR_LO'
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
        put('MCU-Excite-Axis', axis_id)
        r.wait(lambda: get('MCU-Excite-Axis') == axis_id, 'excitation selection')
        origin = r.get(axis, '-PosAct')
        self.assertLess(abs(origin), .02)
        for key, value in dict(MinPos=origin-.25, MaxPos=origin+.25,
                               MaxVel=.05, MaxAcc=.5, MaxLag=.02).items():
            put('MCU-Excite-'+key, value)
        dec_trace('after reference and envelope')
        d.start()
        original = dec_trace('before excitation')['EmergDeceleration']
        def trip():
            dec_trace('before safety trip')
            before = d.frame('Motion')
            r.client.put(command, 0)
            r.wait(lambda: r.get(axis, '-EnaAct') == 0
                   and r.get('TR_HI', '-EnaAct') == 0
                   and r.client.get(feedback) == 1,
                   'Safety disables axes during excitation', 10)
            d.fresh('Motion', before)
            d.fresh('Hardware', d.frame('Hardware'))
            d.stationary()
            dec_trace('after safety trip')
        check(get, put, axis, ('protective_stop',), .003, 10,
              protective_stop=trip)
        r.client.put(command, 1)
        r.wait(lambda: abs(dec_trace('recovery')['EmergDeceleration'] - original)
               <= 1e-8 * max(1., abs(original)),
               'restore original emergency deceleration', 5)
