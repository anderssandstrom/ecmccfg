"""Central database loading is opt-in, single-instance and independent of axes."""
from pathlib import Path
import re
import unittest
ROOT=Path(__file__).resolve().parents[1]
class CentralExcitationTests(unittest.TestCase):
    def test_startup_opt_in(self):
        text=(ROOT/'startup.cmd').read_text()
        self.assertIn('${ECMC_EXCITE_ENABLE=0}',text)
        self.assertEqual(text.count('dbLoadRecords("ecmcExc.db"'),1)
        self.assertLess(text.index('Cfg.SetExcEnable(1)'),text.index('dbLoadRecords("ecmcExc.db"'))
        self.assertNotIn('ecmcAxisExc.db',(ROOT/'motion/ecmc_axis-records.cmd').read_text())
    def test_no_legacy_per_axis_excitation_in_templates(self):
        for path in (ROOT/'scripts/jinja2/templates').rglob('*.jinja2'):
            with self.subTest(template=path.name):
                text=path.read_text()
                for obsolete in ('ecmcAxisExc.db', 'Cfg.SetAxisExcEnable(', 'ECMC_AX_EXCITE_ENABLE'):
                    self.assertNotIn(obsolete,text)
    def test_interface(self):
        text=(ROOT/'db/core/ecmcExc.db').read_text()
        names=re.findall(r'record\([^,]+,"\$\{P\}MCU-Excite-([^"]+)"',text)
        required='Axis Mode Amp Freq EndFreq Duration RampTime MinPos MaxPos MaxVel MaxAcc MaxLag Validate Execute Stop State AbortReason Progress Pos Vel Acc'.split()
        self.assertTrue(set(required)<=set(names))
        self.assertEqual(len(names),len(set(names)))
        self.assertNotIn('ax$(AXIS_NO)',text)
        self.assertNotIn('field(PINI,"YES")',text)

    def test_reference_step_mode_range(self):
        text=(ROOT/'db/core/ecmcExc.db').read_text()
        mode=text[text.index('record(ao,"${P}MCU-Excite-Mode")'):]
        mode=mode[mode.index('field(DESC'):mode.index('\n}')]
        self.assertIn('field(DRVH,"3")',mode)
        self.assertIn('3 step',mode)
