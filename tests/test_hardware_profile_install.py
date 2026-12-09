"""Check the native profile files in the installed flat layout."""
from pathlib import Path
import shutil
import tempfile
import unittest
from native_profile_fixture import expand_native

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


class InstalledNativeProfiles(unittest.TestCase):
    def test_flat_install(self):
        self.assertIn("SCRIPTS+=$(wildcard ./scripts/*)", (ROOT / "GNUmakefile").read_text())
        self.assertFalse(list((SCRIPTS / "jinja2").glob("hwProfile*.jinja2")))
        with tempfile.TemporaryDirectory() as directory:
            for source in SCRIPTS.glob("hwProfile*"):
                shutil.copy(source, directory)
            for component in ("EL7041", "EL7062", "EL7211_OCT", "EL5021",
                              "EL5042", "EL5101", "EL5102", "EL5112_ABC"):
                with self.subTest(component=component):
                    result = expand_native({"encoder": {"slave": 7}},
                                           {"ECMC_HW_M0_S7": component}, directory)
                    self.assertEqual(result["encoder"]["position"], "ec0.s7.positionActual01")
