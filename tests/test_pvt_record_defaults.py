"""Keep optional PVT waveform defaults small and consistent."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PVTRecordDefaults(unittest.TestCase):
    def test_compact_defaults(self):
        db = (ROOT / "db/core/ecmcPVTReadback.db").read_text()
        script = (ROOT / "scripts/addPVTReadback.cmd").read_text()
        expected = dict(MAX_AXES=4, MAX_SAMPLES=256, MAX_VALUES=1024, MAX_LOAD=3090)
        for name, value in expected.items():
            self.assertIn(f"$({name}={value})", db)
            self.assertIn(f"${{{name}={value}}}", script)
        self.assertEqual(expected["MAX_VALUES"], expected["MAX_AXES"] * expected["MAX_SAMPLES"])
        self.assertEqual(expected["MAX_LOAD"], 2 + expected["MAX_AXES"] * (4 + 3 * 256))
        self.assertEqual(len(re.findall(r'record\(waveform,', db)), 5)
        self.assertNotIn('field(SCAN,".1 second")', db)

if __name__ == "__main__":
    unittest.main()
