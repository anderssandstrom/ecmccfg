"""Bounded command cancellation on real slit hardware; no injected faults."""
import time
import unittest

from slit_recovery import motor_idle


NAMES = (
    'test_pending_lo_stop',
    'test_pending_hi_disable',
    'test_pending_center_stop',
    'test_pending_center_disable',
    'test_pending_lo_stop_reset',
    'test_pending_hi_stop_reset',
)


class LifecycleTests(unittest.TestCase):
    def cancel(self, axis, disable=False, reset=False, repeats=1):
        rig = self.rig
        axes = tuple(rig.profile['axes'])
        tolerance = rig.profile['tolerance']
        with rig.native_configuration(axis):
            for index in range(repeats):
                rig.stop_and_disable_axes()
                positions = {a: rig.get(a, '-PosAct') for a in axes}
                origin = positions[axis]
                target = rig.origins[axis] + rig.profile['step']/2
                recovery = rig.origins[axis] - rig.profile['step']/2
                rig.validate_target(axis, target)
                rig.validate_target(axis, recovery)
                self.assertGreater(abs(target-origin), 2*tolerance)
                self.assertEqual(rig.text_command(
                    f'GetAxisEnableAutoEnable({rig.profile["axes"][axis]})', query=True), 1)
                for field, value in (('-ExeCmd', 0), ('-MtnCmd', 3),
                                     ('-MtnCmdData', 0),
                                     ('-TgtVelCmd', rig.profile['velocity']),
                                     ('-TgtPosCmd', target)):
                    rig.native_put(axis, field, value)
                # Validate via native_put before triggering. Observe a queued
                # request, not merely an already moving axis with Busy high.
                rig.native_put(axis, '-ExeCmd', 1, expected=target)
                def pending():
                    return (rig.get(axis, '-Busy') == 1
                            and rig.get(axis, '-EnaAct') == 0
                            and abs(rig.get(axis, '-VelAct')) < .005
                            and abs(rig.get(axis, '-PosAct')-origin) <= tolerance)
                rig.wait(pending, axis+' pending auto-enable before motion', 3)
                if disable:
                    rig.native_put(axis, '-EnaCmd', 0)
                else:
                    rig.put(axis, '.STOP', 1)
                def terminal():
                    return (motor_idle(rig, axes)
                            and (not disable or
                                 (rig.get(axis, '-EnaAct') == 0
                                  and rig.get(axis, '-EnaCmd-RB') == 0)))
                rig.wait(terminal, axis+' cancelled pending request reaches standstill', 10)
                stopped = {a: rig.get(a, '-PosAct') for a in axes}
                self.assertGreater(abs(stopped[axis]-target), tolerance)
                def hold(seconds):
                    end = time.monotonic()+seconds
                    while time.monotonic() < end:
                        rig.healthy()
                        self.assertTrue(terminal(), 'cancelled request restarted')
                        for a, position in stopped.items():
                            self.assertAlmostEqual(rig.get(a, '-PosAct'), position,
                                                   delta=tolerance)
                        time.sleep(.02)
                hold(.6)
                if reset:
                    # No STOP, SYNC or new target between reset and the hold.
                    # Only reset a healthy stationary axis; no fault injection.
                    rig.client.put(rig.prefix+axis+'-RstCmd', 1)
                    hold(.6)
                rig.trace.append({'action': 'pending startup cancelled',
                                  'axis': axis, 'disable': disable, 'reset': reset,
                                  'cycle': index, 'target': target,
                                  'snapshot': rig.snapshot()})
                rig.sync_motor(axis)
                rig.native_move(axis, recovery, recovery)
                rig.native_move(axis, rig.origins[axis], rig.origins[axis])

    def test_pending_lo_stop(self): self.cancel('TR_LO')
    def test_pending_hi_disable(self): self.cancel('TR_HI', disable=True)
    def test_pending_center_stop(self): self.cancel('CENTERY', repeats=3)
    def test_pending_center_disable(self): self.cancel('CENTERY', disable=True, repeats=3)
    def test_pending_lo_stop_reset(self): self.cancel('TR_LO', reset=True)
    def test_pending_hi_stop_reset(self): self.cancel('TR_HI', reset=True)
