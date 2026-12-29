import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("offline_hardware", Path(__file__).resolve().parents[1] / "tools/native-config/resolve_hardware.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class OfflineHardwareTests(unittest.TestCase):
    def test_coupler(self):
        self.assertEqual(module.resolve_hardware("EK1100", 0), [
            "Cfg.EcSlaveVerify(0,0,0x2,0x044c2c52)",
            "Cfg.EcAddSlave(0,0,0x2,0x044c2c52)",
            "Cfg.EcSetSlavePortWiringCheckEnable(0,1)",
        ])

    def test_outputs(self):
        commands = module.resolve_hardware("EL2008", 5)
        self.assertEqual(commands[0], "Cfg.EcSlaveVerify(0,5,0x2,0x07d83052)")
        self.assertEqual(len(commands), 17)
        for i in range(8):
            self.assertEqual(commands[1+2*i], f"Cfg.EcAddEntryDT(5,0x2,0x07d83052,1,0,0x{0x1600+i:x},0x{0x7000+16*i:x},0x1,B1,binaryOutput{i+1:02d})")
            self.assertEqual(commands[2+2*i], f"Cfg.EcAddEntryAlias(5,binaryOutput{i+1:02d},BO{i+1:02d})")
        self.assertEqual(module.resolve_hardware("EL2008", 5, verify=False), commands[1:])

    def test_invalid(self):
        for profile, position in [("EL7041", 1), ("EK1100", -1), ("EK1100", True)]:
            with self.assertRaises(ValueError):
                module.resolve_hardware(profile, position)

    def test_bus(self):
        commands = module.resolve_bus(["EK1100", "EL2008"])
        self.assertEqual(commands, ["Cfg.EcSetMaster(0)"] +
                         module.resolve_hardware("EK1100", 0) +
                         module.resolve_hardware("EL2008", 1) +
                         ["Cfg.EcApplyConfig(1)"])
        self.assertEqual(len(commands), 22)
        self.assertFalse(any("$" in command for command in commands))
        with self.assertRaises(ValueError):
            module.resolve_bus([])
        with self.assertRaises(ValueError):
            module.resolve_bus(["EK1100", "unsupported"])

    def test_startup_composition(self):
        import subprocess
        import sys
        import tempfile
        script = Path(__file__).resolve().parents[1] / "tools/native-config/generate_bus.py"
        with tempfile.TemporaryDirectory() as directory:
            fragment = Path(directory) / "axis.cmd"
            fragment.write_text('ecmcConfigOrDie "Cfg.CreateAxis(1,1,0)"\n')
            args = [sys.executable, str(script), "EK1100", "EL2008", "--axis-fragment", str(fragment)]
            result = subprocess.run(args, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.splitlines(), module.resolve_bus(["EK1100", "EL2008"]) + ["Cfg.CreateAxis(1,1,0)"])
            fragment.write_text('ecmcConfigOrDie "Cfg.CreateAxis(${MISSING},1,0)"\n')
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
