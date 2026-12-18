from pathlib import Path
import json
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "scripts/jinja2/templates/controller.jinja2").read_text()


class ControllerNotchConfigTests(unittest.TestCase):
    def test_omitted_notch_preserves_legacy_output(self):
        self.assertIn("(controller.notch is defined)", TEMPLATE)

    def test_notch_is_emitted_as_one_atomic_command(self):
        self.assertEqual(TEMPLATE.count("SetAxisCntrlNotch"), 1)
        command = next(line for line in TEMPLATE.splitlines()
                       if "SetAxisCntrlNotch" in line)
        for value in ("controller.notch.frequency", "controller.notch.Q",
                      "controller.notch.enabled"):
            self.assertIn(value, command)

    def test_ecb_schema_exposes_same_three_values(self):
        schema = json.loads((ROOT / "scripts/jinja2/ecbSchema.json").read_text())
        axis = schema["axis"] if "axis" in schema else schema
        text = json.dumps(axis)
        for key in ("controller.notch.enabled", "controller.notch.frequency",
                    "controller.notch.Q"):
            self.assertIn(key, text)


if __name__ == "__main__":
    unittest.main()
