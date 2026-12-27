"""SIM-only FFT acceptance against a deterministic cycle-synchronous PLC sine."""
import math
import time
import unittest


class FFTTests(unittest.TestCase):
    def setUp(self):
        self.rig.guard()
        self.client = self.rig.client
        self.prefix = self.rig.prefix + 'Plugin-FFT0-'
        self.addCleanup(self.stop)
        self.stop()
        self.put('Mode-RB', 2)

    def put(self, suffix, value):
        self.client.put(self.prefix + suffix, value)

    def stop(self):
        self.put('Enable', 0)
        self.put('Trigg', 0)

    def acquire(self):
        pv = self.client.pv(self.prefix + 'Spectrum-Amp-Act')
        pv.get(use_monitor=False, timeout=self.client.timeout)
        previous = pv.timestamp
        self.put('Enable', 1)
        self.put('Trigg', 1)
        result = None
        def ready():
            nonlocal result
            result = pv.get(use_monitor=False, timeout=self.client.timeout)
            return (result is not None and len(result) == 129
                    and pv.timestamp != previous and float(result[8]) > .4)
        self.rig.wait(ready, 'FFT sine spectrum published', 5)
        return tuple(float(v) for v in result)

    def test_triggered_spectrum(self):
        self.assertEqual(self.client.get(self.prefix + 'NFFT'), 256)
        spectrum = self.acquire()
        self.assertTrue(all(math.isfinite(v) for v in spectrum))
        self.assertAlmostEqual(spectrum[8], .5, delta=.02)
        self.assertLess(max(v for k, v in enumerate(spectrum) if k != 8), .03)
        # Client.get() validates scalar PVs only; read the waveform directly.
        rate = self.client.get(self.prefix + 'SampleRate-Act')
        pv = self.client.pv(self.prefix + 'Spectrum-X-Axis-Act')
        axis = None

        def axis_ready():
            nonlocal axis
            axis = pv.get(use_monitor=False, timeout=self.client.timeout)
            return (axis is not None and len(axis) == 129
                    and all(math.isfinite(float(v)) for v in axis)
                    and abs(float(axis[8]) - rate * 8 / 256) <= .001)

        self.rig.wait(axis_ready, 'FFT frequency axis published', 5)
        for k, frequency in enumerate(axis):
            self.assertAlmostEqual(float(frequency), rate * k / 256, delta=.001)

    def test_repeated_trigger(self):
        self.acquire()
        time.sleep(.4)
        self.put('Trigg', 0)
        self.acquire()

    def test_spectrum_during_excitation(self):
        from excitation.check import check
        r = self.rig
        self.addCleanup(lambda: self.assertEqual(r.stop_all(), []))
        r.prepare(self.loop)
        self.assertEqual(r.stop_all(), [])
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
        def get(key): return r.client.get(r.prefix+key)
        def put(key, value): return r.client.put(r.prefix+key, value)
        axis_id = int(r.get(axis, '-Id'))
        put('MCU-Excite-Axis', axis_id)
        r.wait(lambda: get('MCU-Excite-Axis') == axis_id, 'excitation selection')
        origin = r.get(axis, '-PosAct')
        self.assertLess(abs(origin), .02)
        for key, value in dict(MinPos=origin-.25, MaxPos=origin+.25,
                               MaxVel=.05, MaxAcc=.5, MaxLag=.02).items():
            put('MCU-Excite-'+key, value)
        def acquire_during_motion():
            spectrum = self.acquire()
            self.assertTrue(all(math.isfinite(v) for v in spectrum))
            self.assertAlmostEqual(spectrum[8], .5, delta=.02)
            self.assertLess(max(v for k, v in enumerate(spectrum) if k != 8), .03)
            self.assertIn(get('MCU-Excite-State'), (1, 2, 3))
        check(get, put, axis, ('concurrent',), .003, 10,
              concurrent_move=acquire_during_motion)
        self.stop()
        spectrum = self.acquire()
        self.assertAlmostEqual(spectrum[8], .5, delta=.02)
