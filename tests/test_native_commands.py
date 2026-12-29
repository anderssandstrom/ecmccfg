"""Fail-closed conversion of resolved ECMC configuration fragments."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/jinja2'))
from native_commands import convert_fragment


class NativeCommandsTests(unittest.TestCase):
    def test_order_and_macros(self):
        source = '# comment\necmcConfigOrDie "Cfg.CreateAxis(${AX},2)"\n' \
                 'ecmcConfigOrDie "Cfg.SetAxisVel(${AX},${VEL=1})"\n'
        self.assertEqual(convert_fragment(source, {'AX': 5}),
                         ['Cfg.CreateAxis(5,2)', 'Cfg.SetAxisVel(5,1)'])

    def test_preserve_inner_quotes(self):
        self.assertEqual(convert_fragment(
            'ecmcConfigOrDie "Cfg.LinkEcEntryToObject("ec0.s1.x","ax5.health")"'),
            ['Cfg.LinkEcEntryToObject("ec0.s1.x","ax5.health")'])

    def test_reject_unsupported(self):
        for line in ('ecmcIf("1")', 'dbLoadRecords("a.db")',
                     'ecmcConfigOrDie "Cfg.CreateAxis(${MISSING},2)"',
                     'ecmcConfigOrDie "Cfg.CreateAxis(${${AX}+1},2)"',
                     'ecmcConfigOrDie "Cfg.CreateAxis($(AX),2)"',
                     '@start', 'ecmcConfig "Cfg.CreateAxis(5,2)"'):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'line 1:'):
                convert_fragment(line, {'AX': 5})

    def test_local_variables(self):
        source = '\n'.join([
            'epicsEnvSet(AX,5)',
            'epicsEnvSet("VEL","2.5")',
            'ecmcConfigOrDie "Cfg.SetAxisVel(${AX},${VEL})"',
            'epicsEnvUnset(VEL)',
            'ecmcConfigOrDie "Cfg.SetAxisVel(${AX},${VEL=1})"',
        ])
        initial = {'AX': 9}
        self.assertEqual(convert_fragment(source, initial),
                         ['Cfg.SetAxisVel(5,2.5)', 'Cfg.SetAxisVel(5,1)'])
        self.assertEqual(initial, {'AX': 9})

    def test_reject_complex_assignment(self):
        for line in ('epicsEnvSet(AX,1,2)', 'epicsEnvSet(AX,calc(1))'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                convert_fragment(line)

    def test_reject_multiline_macro(self):
        with self.assertRaises(ValueError):
            convert_fragment('ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"',
                             {'AX': '5\n@start'})


if __name__ == '__main__':
    unittest.main()
