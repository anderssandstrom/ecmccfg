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
            return client.pv(root+name)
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
        def diagnostics(stage):
            print('PLC vector diagnostics: '+stage, flush=True)
            for name in ('Static','Global','StaticWrite','GlobalWrite',
                         'Input','Echo','SharedEcho','InternalEcho'):
                fields = ('','NELM','NORD','STAT','SEVR','DTYP','INP','OUT') if name in (
                    'Static','Global','StaticWrite','GlobalWrite') else ('','STAT','SEVR')
                for field in fields:
                    suffix = name + ('.'+field if field else '')
                    try:
                        obj = pv(suffix)
                        val = obj.get(use_monitor=False, timeout=1)
                        print(f'  {suffix}: {val!r}', flush=True)
                    except Exception as exc:
                        print(f'  {suffix}: {exc!r}', flush=True)
        diagnostics('before processing')
        for name in ('Static', 'Global'):
            try:
                client.put(root+name+'.PROC', 1)
            except Exception as exc:
                print(f'{name}.PROC failed: {exc!r}', flush=True)
        diagnostics('after processing')
        for name in ('Static', 'Global'):
            r.wait(lambda: len(read(name)) == 3, name+' initial three-element waveform', 5)
            self.assertEqual(client.get(root+name+'.NORD'), 3)
        saved = {name: read(name) for name in ('Static', 'Global')}
        self.assertEqual(len(saved['Static']), 3)
        self.assertEqual(len(saved['Global']), 3)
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
