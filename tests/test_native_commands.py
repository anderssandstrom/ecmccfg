"""Fail-closed conversion of resolved ECMC configuration fragments."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/jinja2'))
from native_commands import calculate, convert_fragment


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
        for line in ('dbLoadRecords("a.db")',
                     'ecmcConfigOrDie "Cfg.CreateAxis(${MISSING},2)"',
                     'ecmcConfigOrDie "Cfg.CreateAxis($(AX),2)"',
                     '@start', 'ecmcConfig "Cfg.CreateAxis(5,2)"'):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'line 1:'):
                convert_fragment(line, {'AX': 5})

    def test_nested_macro_names(self):
        source = 'ecmcConfigOrDie "Cfg.SetAxisVel(5,${VEL_${AX}})"'
        self.assertEqual(convert_fragment(source, {'AX': 5, 'VEL_5': 2}),
                         ['Cfg.SetAxisVel(5,2)'])

    def test_calculated_nested_macro(self):
        source = '\n'.join([
            'epicsEnvSet(AX,${${AX=-1}+1})',
            'ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"',
            'epicsEnvSet(AX,${${AX}+1})',
            'ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"',
        ])
        self.assertEqual(convert_fragment(source),
                         ['Cfg.CreateAxis(0,2)', 'Cfg.CreateAxis(1,2)'])
        self.assertEqual(convert_fragment(source, {'AX': 4}),
                         ['Cfg.CreateAxis(5,2)', 'Cfg.CreateAxis(6,2)'])

    def test_recursive_macro_rejected(self):
        source = 'ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"'
        for macros in ({'AX': '${AX}'}, {'AX': '${B}', 'B': '${AX}'}):
            with self.subTest(macros=macros), self.assertRaises(ValueError):
                convert_fragment(source, macros)

    def test_conditional_prefixes(self):
        source = '\n'.join([
            'ecmcIf("${AX}>0",YES,NO)',
            '${YES}ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"',
            '${NO}ecmcConfigOrDie "Cfg.CreateAxis(${MISSING},2)"',
            'ecmcEndIf(YES,NO)',
            'ecmcConfigOrDie "Cfg.SetAxisVel(${AX},1)"',
        ])
        self.assertEqual(convert_fragment(source, {'AX': 5}),
                         ['Cfg.CreateAxis(5,2)', 'Cfg.SetAxisVel(5,1)'])

    def test_default_conditional_flags(self):
        source = '\n'.join(['ecmcIf("0")', '${IF_TRUE}ecmcExit : error',
                            '${IF_FALSE}ecmcConfigOrDie "Cfg.CreateAxis(0,2)"',
                            'ecmcEndIf()'])
        self.assertEqual(convert_fragment(source), ['Cfg.CreateAxis(0,2)'])
        with self.assertRaisesRegex(ValueError, 'unterminated ecmcIf'):
            convert_fragment('ecmcIf("1")')
        for bad in ('ecmcEndIf()', 'ecmcExit : error'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                convert_fragment(bad)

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

    def test_calculated_variables(self):
        source = '\n'.join([
            "ecmcEpicsEnvSetCalc(KI,'10*1000/(200*${RATE})')",
            "ecmcEpicsEnvSetCalc(CYCLES,'ceil(1.5*${RATE}/1000)')",
            'ecmcConfigOrDie "Cfg.SetAxisCntrlKi(5,${KI})"',
            'ecmcConfigOrDie "Cfg.SetAxisMonPosLagTime(5,${CYCLES})"',
        ])
        result = convert_fragment(source, {'RATE': 1000})
        self.assertAlmostEqual(float(result[0].split(',')[1][:-1]), .05)
        self.assertEqual(result[1], 'Cfg.SetAxisMonPosLagTime(5,2)')

    def test_restricted_calculations(self):
        self.assertEqual(calculate('clamp(-1,0,1)'), 0)
        self.assertEqual(calculate('floor(3.9)'), 3)
        for expression in ('1/0', '1e999', '2**100', 'True',
                           '__import__("os")', 'x.y', '[1,2]', 'ceil()'):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                calculate(expression)

    def test_reject_multiline_macro(self):
        with self.assertRaises(ValueError):
            convert_fragment('ecmcConfigOrDie "Cfg.CreateAxis(${AX},2)"',
                             {'AX': '5\n@start'})


if __name__ == '__main__':
    unittest.main()
