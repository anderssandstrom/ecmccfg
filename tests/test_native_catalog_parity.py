"""Engineering-only mapping parity regression; no production Python dependency."""
import re
import sys
import unittest
import tempfile
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/native-config"))
from resolve_hardware import resolve_hardware, PROFILES


def normalize(command):
    return re.sub(r"0x[0-9a-fA-F]+", lambda m: str(int(m[0], 16)), command)


def catalog_commands(profile, position):
    vendor, product = profile["vendor"], profile["product"]
    commands = [f"Cfg.EcSlaveVerify(0,{position},{vendor},{product})"]
    if not profile["entries"]:
        commands.append(f"Cfg.EcAddSlave(0,{position},{vendor},{product})")
    if profile.get("portWiringCheck"):
        commands.append(f"Cfg.EcSetSlavePortWiringCheckEnable({position},1)")
    for entry in profile["entries"]:
        direction = {"output": 1, "input": 2}[profile["direction"]]
        commands.append(
            f"Cfg.EcAddEntryDT({position},{vendor},{product},{direction},"
            f"{profile['syncManager']},{entry['pdo']},{entry['index']},"
            f"{entry['subindex']},{entry['type']},{entry['name']})")
        commands.append(f"Cfg.EcAddEntryAlias({position},{entry['name']},{entry['alias']})")
    return commands


class NativeCatalogParity(unittest.TestCase):
    def test_canonical_mapping(self):
        catalog = yaml.safe_load((ROOT / "hardware/native/profiles.yaml").read_text())
        self.assertEqual(catalog["version"], 1)
        self.assertEqual(set(catalog["profiles"]), set(PROFILES))
        for name, profile in catalog["profiles"].items():
            for position in (0, 1, 17):
                with self.subTest(profile=name, position=position):
                    self.assertEqual(catalog_commands(profile, position),
                                     [normalize(c) for c in resolve_hardware(name, position)])

    def test_generated_yaml(self):
        from generate_hardware_yaml import convert, HardwareDumper
        catalog = yaml.safe_load((ROOT / "hardware/native/profiles.yaml").read_text())
        for name, old in catalog["profiles"].items():
            with self.subTest(profile=name):
                serialized = yaml.dump(convert(name), Dumper=HardwareDumper, sort_keys=False)
                self.assertIn("vendor: 0x", serialized)
                self.assertIn("product: 0x", serialized)
                generated = yaml.safe_load(serialized)
                checked_in = ROOT / "hardware/native/beckhoff" / (name + ".yaml")
                self.assertEqual(generated, yaml.safe_load(checked_in.read_text()))
                self.assertEqual(generated["version"], 1)
                self.assertEqual(generated["type"], name)
                self.assertEqual(generated["vendor"], old["vendor"])
                self.assertEqual(generated["product"], old["product"])
                self.assertEqual(generated.get("portWiringCheck", False),
                                 old.get("portWiringCheck", False))
                flattened = []
                for group in generated["syncManagers"]:
                    self.assertEqual(group["id"], old["syncManager"])
                    self.assertEqual(group["direction"], old["direction"])
                    for entry in group["entries"]:
                        entry = dict(entry)
                        aliases = entry.pop("aliases")
                        self.assertEqual(len(aliases), 1)
                        entry["alias"] = aliases[0]
                        flattened.append(entry)
                self.assertEqual(flattened, old["entries"])

    def test_motion_conversion(self):
        from generate_hardware_yaml import convert
        generated = convert("EL7041")
        checked_in = ROOT / "hardware/native/beckhoff/EL7041.yaml"
        self.assertEqual(generated, yaml.safe_load(checked_in.read_text()))
        self.assertTrue(generated["requiresSdoSettings"])
        self.assertEqual([g["id"] for g in generated["syncManagers"]], [2, 3])
        with self.assertRaises(ValueError):
            resolve_hardware("EL7041", 0)

    def test_motor_profile(self):
        name = "EL7041-Leadshine-57HS09-series"
        source = ROOT / "hardware/Motors" / ("ecmcEL7041-Motor-Leadshine-57HS09-series.cmd")
        profile = yaml.safe_load((ROOT / "hardware/native/motors" / (name + ".yaml")).read_text())
        self.assertEqual(profile["hardwareType"], "EL7041")
        self.assertEqual(profile["name"], name)
        expected = []
        for line in source.read_text().splitlines():
            if not line.startswith("ecmcConfigOrDie"):
                continue
            match = re.fullmatch(r'ecmcConfigOrDie "Cfg\.EcAddSdo\(\$\{ECMC_EC_SLAVE_NUM\},(0x[0-9a-fA-F]+),(0x[0-9a-fA-F]+),(\d+),2\)"', line)
            self.assertIsNotNone(match)
            expected.append(dict(index=int(match[1], 16), subindex=int(match[2], 16),
                                 type="U16", value=int(match[3])))
        self.assertEqual(len(expected), 5)
        self.assertEqual(profile["sdo"], expected)

    def test_csp_startup_profile(self):
        source = (ROOT / "hardware/Beckhoff_7XXX/EL/ecmcEL7211-9014_CSP_ALL.cmd").read_text()
        watchdog = (ROOT / "hardware/Beckhoff_7XXX/ecmcWatchDog.cmd").read_text()
        profile = yaml.safe_load((ROOT / "hardware/native/beckhoff/EL7211-9014_CSP_ALL.yaml").read_text())
        from generate_hardware_yaml import convert
        self.assertEqual(convert("EL7211-9014_CSP_ALL"), profile)
        startup = profile["startup"]
        self.assertIn('slaveVerify.cmd "RESET=true"', source)
        self.assertTrue(startup["resetRequired"])
        for command, key in (("Write", "immediateSdo"), ("Add", "queuedSdo")):
            entries = []
            pattern = (r'ecmcConfigOrDie "Cfg\.Ec' + command +
                       r'Sdo\(\$\{ECMC_EC_SLAVE_NUM\},(0x[0-9a-fA-F]+),(0x[0-9a-fA-F]+),'
                       r'(\d+|\$\{ECMC_TEMP_PERIOD_NANO_SECS\}),([124])\)"')
            for line in source.splitlines():
                if not line.startswith("ecmcConfigOrDie"):
                    continue
                match = re.fullmatch(pattern, line)
                if match:
                    value = "cycleNs" if match[3].startswith("$") else int(match[3])
                    entries.append(dict(index=int(match[1], 16), subindex=int(match[2], 16),
                                        type="U" + str(int(match[4]) * 8), value=value))
            self.assertEqual(len(entries), 7 if command == "Write" else 4)
            self.assertEqual(startup[key], entries)
        self.assertIn("0x700,${ECMC_TEMP_PERIOD_NANO_SECS},${ECMC_TEMP_PERIOD_NANO_SECS_HALF},0,0", source)
        self.assertEqual(startup["dc"], {"assignActivate": 0x700})
        self.assertIn("WATCHDOG_DIVIDER=2498", watchdog)
        self.assertIn("WATCHDOG_INTERVALS=2000", watchdog)
        self.assertEqual(startup["watchdog"], {"divider": 2498, "intervals": 2000})
        self.assertIn("ECMC_EC_STARTUP_DELAY_EL72XX=10", source)
        self.assertEqual(startup["delaySeconds"], 10)

    def test_generic_source_discovery(self):
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hardware").mkdir()
            script = root / "hardware/ecmcNewDevice.cmd"
            script.write_text('ecmcConfigOrDie "Cfg.EcSlaveVerify(0,0,2,3)"\n'
                              'ecmcConfigOrDie "Cfg.EcAddEntryDT(0,2,3,2,3,0x1a00,0x6000,1,U16,input)"\n')
            profile = convert("NewDevice", root=root)
            self.assertEqual(profile["type"], "NewDevice")
            self.assertEqual(profile["syncManagers"][0]["entries"][0]["name"], "input")
            script.write_text(script.read_text() + 'ecmcConfigOrDie "Cfg.UnsupportedHardwareCommand(0)"\n')
            with self.assertRaisesRegex(ValueError, "Unsupported command"):
                convert("NewDevice", root=root)

    def test_axis_profile(self):
        profile = yaml.safe_load((ROOT / "hardware/native/axes/EL7041-stepper.yaml").read_text())
        legacy = yaml.safe_load((ROOT / "examples/test/ecmccomp/cfg/axis_el7041_no_plc.yaml").read_text())
        hardware = yaml.safe_load((ROOT / "hardware/native/beckhoff/EL7041.yaml").read_text())
        entries = {e["name"]: (g["direction"], e["type"])
                   for g in hardware["syncManagers"] for e in g["entries"]}
        self.assertEqual(profile["hardwareType"], hardware["type"])
        for section, keys in (("drive", ("control", "status", "setpoint")),
                              ("encoder", ("position", "control", "status"))):
            for key in keys:
                name = profile[section][key]
                self.assertEqual(name, legacy[section][key].split(".")[-1])
                direction = "output" if key in ("control", "setpoint") else "input"
                self.assertEqual(entries[name][0], direction)
        for key in ("enable", "enabled", "reduceTorque"):
            self.assertEqual(profile["drive"][key + "Bit"], legacy["drive"][key])
        self.assertEqual(profile["encoder"]["bits"], legacy["encoder"]["bits"])
        for key in ("forward", "backward"):
            entry, bit = legacy["input"]["limit"][key].split(".")[-2:]
            self.assertEqual(profile["limits"][key], dict(entry=entry, bit=int(bit)))
            self.assertEqual(entries[entry], ("input", "U16"))
