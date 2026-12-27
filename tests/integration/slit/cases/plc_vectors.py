"""Persistent PLC vector and EPICS array acceptance tests."""
import queue
import time
from .base import SlitCase


class PLCVectorTests(SlitCase):
    def test_vectors(self):
        r = self.rig
        client = r.client
        root = r.prefix + 'PLCVectorTest:'
        self.assertEqual(client.get(r.prefix+'MCU-Cfg-Sim-Mode'), 1)
        self.assertEqual(client.get(root+'Schema'), 1)
        def pv(name):
            base, sep, field = name.partition('.')
            if base in ('Static', 'Global'):
                base += '-RB'
            elif base in ('StaticWrite', 'GlobalWrite'):
                base = base[:-5]
            return client.pv(root+base+sep+field)
        def read(name):
            value = None
            for _ in range(2):
                value = pv(name).get(use_monitor=False, timeout=client.timeout)
                if value is not None:
                    break
            self.assertIsNotNone(value, name)
            return tuple(value) if name in ('Static', 'Global') else value
        def write(name, value):
            self.assertEqual(pv(name).put(value, wait=True, timeout=client.timeout), 1, name)
        original = read('Input')
        # Exercise explicit reads as well as interrupt-driven array updates.
        for name in ('Static', 'Global'):
            client.put(root+name+'-RB.PROC', 1)
        for name in ('Static', 'Global'):
            r.wait(lambda: len(read(name)) == 3, name+' initial three-element waveform', 5)
            self.assertEqual(client.get(root+name+'-RB.NORD'), 3)
        saved = {name: read(name) for name in ('Static', 'Global')}
        self.assertEqual(len(saved['Static']), 3)
        self.assertEqual(len(saved['Global']), 3)
        self.assertEqual(saved['Static'], (1, original, 3))
        self.assertEqual(saved['Global'], (4, original+1, 6))
        events = {name: queue.Queue() for name in ('Echo','SharedEcho','Static','Global')}
        monitors = {}
        callbacks = {}
        try:
            for name, q in events.items():
                monitors[name] = pv(name)
                monitors[name].auto_monitor = True
                self.assertTrue(monitors[name].wait_for_connection(timeout=5))
                callbacks[name] = monitors[name].add_callback(
                    lambda value=None, q=q, **kw: q.put(value))
            initial = read('InternalEcho')
            r.wait(lambda: read('InternalEcho') > initial, 'unlinked vector advances', 3)
            for value in (17.25, -9.5, 42.125):
                if value == original:
                    value += .5
                for q in events.values():
                    while True:
                        try: q.get_nowait()
                        except queue.Empty: break
                write('Input', value)
                r.wait(lambda: read('Echo') == value, 'scalar input reaches PLC echo', 5)
                expected = dict(Echo=value, SharedEcho=value+1,
                                Static=(saved['Static'][0],value,saved['Static'][2]),
                                Global=(saved['Global'][0],value+1,saved['Global'][2]))
                for name, target in expected.items():
                    deadline = time.monotonic()+5
                    while True:
                        try:
                            observed = events[name].get(timeout=max(0,deadline-time.monotonic()))
                        except queue.Empty:
                            self.fail(f'Missing monitor: {name}, fresh read={read(name)!r}, expected={target!r}')
                        if name in ('Static','Global') and observed is not None:
                            observed = tuple(observed)
                        if observed is not None and observed == target:
                            break
                        self.assertLess(time.monotonic(), deadline, name)
                    self.assertEqual(read(name), target)
            for name, payload, expected in (
                ('Static',[11,99,-13],(11,value,-13)),
                ('Global',[-21,99,23],(-21,value+1,23))):
                write(name+'Write', payload)
                r.wait(lambda: read(name)==expected, name+' array write', 5)
                time.sleep(.1)
                self.assertEqual(read(name), expected)
        finally:
            for name, index in callbacks.items():
                monitors[name].remove_callback(index)
                monitors[name].auto_monitor = False
            try:
                for name, values in saved.items():
                    write(name+'Write', list(values))
            finally:
                write('Input', original)

    def test_sampling_interval(self):
        """Check producer scan increments, not host callback arrival jitter."""
        r = self.rig
        client = r.client
        root = r.prefix + 'PLCVectorTest:'
        self.assertEqual(client.get(r.prefix+'MCU-Cfg-Sim-Mode'), 1)
        self.assertEqual(client.get(root+'Schema'), 1)
        names = ('ScalarFast', 'ScalarSlow', 'VectorFast', 'VectorSlow')
        events = {name: queue.Queue() for name in names}
        monitors = {}
        callbacks = {}
        try:
            for name in names:
                pv = monitors[name] = client.pv(root+name)
                pv.auto_monitor = True
                self.assertTrue(pv.wait_for_connection(timeout=5), name)
                callbacks[name] = pv.add_callback(
                    lambda value=None, q=events[name], **kw: q.put(value))
            time.sleep(.5)
            for q in events.values():
                while True:
                    try: q.get_nowait()
                    except queue.Empty: break
            time.sleep(4)
            for name, q in events.items():
                values = []
                while True:
                    try: value = q.get_nowait()
                    except queue.Empty: break
                    if value is None:
                        continue
                    if name.startswith('Vector') and hasattr(value, '__len__'):
                        value = value[0]
                    value = float(value)
                    if not values or value != values[-1]:
                        values.append(value)
                expected = 2 if name.endswith('Fast') else 20
                self.assertGreaterEqual(len(values), 8, (name, values))
                steps = [b-a for a,b in zip(values, values[1:])]
                self.assertTrue(all(step >= expected for step in steps),
                                (name, expected, steps))
                # Allow dropped CA events, but require most intervals to
                # match the requested cadence exactly (10 ms producer).
                matching = sum(step == expected for step in steps)
                self.assertGreaterEqual(matching/len(steps), .7,
                                        (name, expected, steps))
                print(f'{name}: {len(values)} events, {matching}/{len(steps)} '
                      f'intervals of {expected*10} ms')
        finally:
            for name, index in callbacks.items():
                monitors[name].remove_callback(index)
                monitors[name].auto_monitor = False
