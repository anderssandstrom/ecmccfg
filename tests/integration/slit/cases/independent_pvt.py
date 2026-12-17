"""Independent PVT online acceptance, dedicated simulation IOC only."""
import math
import unittest
import slit_sequence
from slit_sequence import row

class IndependentPVTTests(unittest.TestCase):
    # Reuse the existing guarded sequence fixture without inheriting its tests.
    pv = slit_sequence.SequenceTests.pv
    get = slit_sequence.SequenceTests.get
    put = slit_sequence.SequenceTests.put
    fresh = slit_sequence.SequenceTests.fresh
    read_step = slit_sequence.SequenceTests.read_step
    write_step = slit_sequence.SequenceTests.write_step
    wait = slit_sequence.SequenceTests.wait
    reset = slit_sequence.SequenceTests.reset
    restore = slit_sequence.SequenceTests.restore
    configure = slit_sequence.SequenceTests.configure
    start = slit_sequence.SequenceTests.start

    def setUp(self):
        self.rig.guard()
        self.rig.prepare(self.loop)
        slit_sequence.SequenceTests.setUp(self)
        # Stop sequence motion before the normal sequence restore cleanup.
        self.addCleanup(self.stop_motion)

    def stop_motion(self):
        try:
            self.reset()
        finally:
            errors = self.rig.stop_all()
            self.assertFalse(errors, str(errors))

    def scalar(self, suffix):
        name = self.rig.prefix + suffix
        self.rig.client.put(name + ".PROC", 1)
        return self.rig.client.get(name)

    def array(self, suffix):
        name = self.rig.prefix + suffix
        self.rig.client.put(name + ".PROC", 1)
        value = self.rig.client.pv(name).get(use_monitor=False, timeout=2)
        self.assertIsNotNone(value)
        return [float(v) for v in value]

    def load(self, payload, valid=True):
        name = self.rig.prefix + "PVT-Load"
        self.assertLessEqual(len(payload), self.rig.client.get(name + ".NELM"))
        try:
            self.rig.client.put(name, payload)
        except RuntimeError:
            if valid:
                raise
        status = self.scalar("PVT-LoadStatus")
        if valid:
            self.assertEqual(status, 0)
            self.assertEqual(self.rig.client.get(name + ".SEVR"), 0)
        else:
            self.assertNotEqual(status, 0)

    def payload(self, names, ident=30, distance=.08):
        data = [ident, len(names)]
        for name in names:
            axis = self.rig.profile["axes"][name]
            origin = self.rig.get(name, "-PosAct")
            for target in (origin, origin + distance):
                self.assertLess(abs(target), .7)
                self.assertLess(self.rig.get(name, "-CfgDLLM-RB"), target)
                self.assertLess(target, self.rig.get(name, "-CfgDHLM-RB"))
            data.extend([axis, 0, 8, 3, 0, origin, 0,
                         1200, origin + distance, 0, 2400, origin, 0])
        return data

    def execute(self, ident, names, triggers=True, blocking=True):
        origins = {a:self.rig.get(a, "-PosAct") for a in names}
        rows = {1:row(20, Enable=1, TimeoutMs=12000,
                      Args=f"profile={ident};wait={int(blocking)}")}
        if triggers:
            rows[0] = row(21, Enable=1, Position=300, Velocity=500,
                          Acceleration=4, Deceleration=100)
            if not blocking:
                rows[2] = row(23, Enable=1, TimeoutMs=8000)
        if not blocking:
            rows[3] = row(22, Enable=1, TimeoutMs=12000)
        self.configure(rows)
        self.start()
        excursion = {a:0.0 for a in names}
        def done():
            self.assertEqual(self.fresh("ErrorId"), 0)
            for a in names:
                self.rig.check_native_error(a)
                p = self.rig.get(a, "-PosAct")
                self.assertLess(abs(p), .7)
                excursion[a] = max(excursion[a], abs(p-origins[a]))
            return self.fresh("State")==3 and all(
                not self.rig.get(a, "-Busy") for a in names)
        self.wait(done, "independent PVT completes", 18)
        for a in names:
            self.assertGreater(excursion[a], .025, "motion must be observed")
            self.assertAlmostEqual(self.rig.get(a, "-PosAct"), origins[a], delta=.025)
        self.rig.kinematics()

    def readback(self, ident, names):
        prefix = self.rig.prefix
        self.rig.client.put(prefix+"PVT-DAQ-Profile", ident)
        self.rig.client.put(prefix+"PVT-DAQ-Read", 1)
        self.assertEqual(self.rig.client.get(prefix+"PVT-DAQ-Read.SEVR"), 0)
        self.assertEqual(self.scalar("PVT-DAQ-Valid"), 1)
        self.assertEqual(self.scalar("PVT-DAQ-Count"), 4)
        self.assertEqual(self.scalar("PVT-DAQ-AxisCount"), len(names))
        run = self.scalar("PVT-DAQ-Run")
        self.assertGreater(run, 0)
        times = self.array("PVT-DAQ-Time")
        axes = self.array("PVT-DAQ-Axes")
        pos = self.array("PVT-DAQ-PosAct")
        err = self.array("PVT-DAQ-PosErr")
        self.assertEqual(axes, [self.rig.profile["axes"][a] for a in names])
        self.assertEqual(len(times), 4)
        self.assertEqual(len(pos), 4*len(names))
        self.assertEqual(len(err), len(pos))
        for actual, expected in zip(times, (.3,.8,1.3,1.8)):
            self.assertAlmostEqual(actual, expected, delta=.005)
        self.assertTrue(all(math.isfinite(v) for v in pos+err))
        for i in range(len(names)):
            samples = pos[4*i:4*i+4]
            self.assertGreater(max(samples)-min(samples), .015)
        return run

    def test_online_two_axis_triggered_acquisition(self):
        names = ("TR_LO","TR_HI")
        self.load(self.payload(names))
        self.execute(30,names,blocking=False)
        run = self.readback(30,names)
        self.assertEqual(self.readback(30,names),run, "repeat read must not rerun")

    def test_invalid_load_preserves_profile(self):
        names = ("TR_LO",)
        payload = self.payload(names,ident=31)
        self.load(payload)
        invalid = list(payload)
        invalid[9] = 0  # duplicate second knot time
        self.load(invalid,valid=False)
        self.execute(31,names)
        self.readback(31,names)

    def test_online_replacement(self):
        names = ("TR_HI",)
        self.load(self.payload(names,ident=31))
        self.execute(31,names)
        first = self.readback(31,names)
        self.reset()
        self.load(self.payload(names,ident=31,distance=.1))
        self.execute(31,names)
        self.assertNotEqual(self.readback(31,names),first)
