"""Hardware-free checks for EL5072 signed position PV defaults."""
from pathlib import Path
import re
import unittest
from test_ex72xx_opt import expand

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db/Beckhoff_5XXX/ecmcEL5072-chX.template"
EXAMPLE = ROOT / "examples/test/el5072/el5072_solartron_as-25-g.script"


class EL5072PositionRecords(unittest.TestCase):
    def test_position_records_use_consistent_mm_scaling(self):
        records = dict(re.findall(
            r'record\((?:ai|ao),"\$\{ECMC_P\}Enc\$\{CH_ID\}-([^"]+)"\)\{(.*?)^\}',
            DB.read_text(), re.MULTILINE | re.DOTALL))
        for name in ("PosAct", "LtchPosAct", "PosCmd", "PosCmd-RB"):
            with self.subTest(record=name):
                body = records[name]
                self.assertIn('CMD=UINT32TOFLOAT64', body)
                self.assertIn('field(DTYP, "asynFloat64")', body)
                self.assertNotIn('field(ESLO,', body)
                self.assertNotIn('field(EOFF,', body)
                self.assertIn('field(ASLO, "$(ASLO=$(ESLO=0.000001))")', body)
                self.assertIn('field(AOFF, "$(AOFF=$(EOFF=-2147.483648))")', body)
                self.assertIn('field(EGU,  "$(EGU=mm)")', body)
                self.assertIn('field(PREC, "$(PREC=3)")', body)
                scale_macro = re.search(r'field\(ASLO, "([^"]+)"\)', body)[1]
                offset_macro = re.search(r'field\(AOFF, "([^"]+)"\)', body)[1]
                scale = float(expand(scale_macro, {}))
                offset = float(expand(offset_macro, {}))
                for macros in ({'ASLO': '1', 'AOFF': '0'},
                               {'ESLO': '1', 'EOFF': '0'}):
                    self.assertEqual(float(expand(scale_macro, macros)), 1)
                    self.assertEqual(float(expand(offset_macro, macros)), 0)
                self.assertEqual(float(expand(scale_macro, {'ASLO': '2', 'ESLO': '1'})), 2)
                for signed in (-25_000_000, 0, 25_000_000):
                    raw = signed + 2**31
                    value = raw * scale + offset
                    self.assertAlmostEqual(value, signed / 1e6, places=9)
                    self.assertEqual(round((value - offset) / scale), raw)

    def test_solartron_channel2_startup_sdos(self):
        writes = re.findall(
            r'^ecmcConfigOrDie "Cfg\.EcAddSdoDT\(\$\{ECMC_EC_SLAVE_NUM\},([^)]*)\)"',
            EXAMPLE.read_text(), re.MULTILINE)
        self.assertEqual(writes, [
            '0x8011,0x12,4,U16',
            '0x8011,0x13,0,U16',
            '0x8001,0x14,5000,U16',
            '0x8001,0x15,3000,U16',
            '0x8011,0x16,21.99,F32',
            '0x8011,0x18,25.0,F32',
            '0x8000,0x08,1,U8',
        ])


if __name__ == "__main__":
    unittest.main()
