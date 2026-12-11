"""Check safety profiling record links and backwards-compatible loading."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

class TestSafetyProfile(unittest.TestCase):
    def test_records(self):
        db = (ROOT / "db/core/ecmcSafetyProfile.db").read_text()
        records = dict(re.findall(r'record\(\w+,"\$\(P\)([^"]+)"\)\s*\{([^}]+)\}', db))
        expected = {
            "MCU-SafetyProfileEnable": "ENABLE",
            "MCU-SafetyProfileReset": "RESET",
            "MCU-SafetyProfileCount": "COUNT",
            "MCU-SafetyExeAvg": "EXE_AVG",
            "MCU-SafetyExeMax": "EXE_MAX",
            "MCU-SafetyExeMin": "EXE_MIN",
        }
        self.assertEqual(set(records), set(expected))
        for name, suffix in expected.items():
            self.assertIn('@asyn($(PORT=ecmcRTLog),16,1)RTLOG_PLUGIN_PROFILE_' + suffix, records[name])
            if name.startswith("MCU-SafetyExe"):
                self.assertIn('field(EGU,"ns")', records[name])

    def test_capability_gate(self):
        startup = (ROOT / "startup.cmd").read_text()
        general = (ROOT / "general/general.cmd").read_text()
        self.assertIn('SAFETY_PROFILE=1', startup)
        self.assertIn('${ECMC_SAFETY_PROFILE=1}=1 and ${ECMC_SAFETY_PROFILE_SUPPORTED=0}=1', general)
        self.assertIn('${ECMC_TEMP_SAFETY_PROFILE_CMD}dbLoadRecords("ecmcSafetyProfile.db"', general)

if __name__ == "__main__":
    unittest.main()
