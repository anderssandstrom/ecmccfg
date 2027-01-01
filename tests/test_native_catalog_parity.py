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

    def test_expanded_checked_in_catalogs(self):
        from generate_hardware_yaml import convert
        names = ("EL1008", "EL1252", "EL2004", "EL3202", "EL3255",
                 "EL4132", "EL5042", "EL5102")
        for name in names:
            with self.subTest(profile=name):
                generated = convert(name)
                checked_in = ROOT / "hardware/native/beckhoff" / (name + ".yaml")
                self.assertEqual(generated, yaml.safe_load(checked_in.read_text()))
                self.assertTrue(generated["offlineOnly"])
                with self.assertRaises(ValueError):
                    resolve_hardware(name, 0)
    
    def test_parameterized_includes_and_audit(self):
        from audit_hardware import audit
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hardware = root / "hardware"
            hardware.mkdir()
            (hardware / "ecmcDevice.cmd").write_text(
                'ecmcConfigOrDie "Cfg.EcSlaveVerify(0,0,2,3)"\n'
                '${SCRIPTEXEC} ${ecmccfg_DIR}ecmcChannel.cmd "CH_ID=01,ADDRESS=0x6000"\n'
                '${SCRIPTEXEC} ${ecmccfg_DIR}ecmcChannel.cmd "CH_ID=02,ADDRESS=0x6010"\n'
                'ecmcConfigOrDie "Cfg.EcAddEntryDT(0,2,3,2,3,0x1a00,0x6020,1,U8,value${CH_ID=03})"\n')
            (hardware / "ecmcChannel.cmd").write_text(
                'ecmcEpicsEnvSetCalc("CHANNEL",${CH_ID},"%02x")\n'
                'ecmcConfigOrDie "Cfg.EcAddEntryDT(0,2,3,2,3,0x1a00,${ADDRESS},1,U8,value${CHANNEL})"\n')
            (hardware / "ecmcBroken.cmd").write_text('unsupported statement\n')
            (hardware / "nested").mkdir()
            (hardware / "ecmcDuplicate.cmd").write_text("")
            (hardware / "nested/ecmcDuplicate.cmd").write_text("")
            description = convert("Device", root=root)
            self.assertTrue(description["offlineOnly"])
            entries = description["syncManagers"][0]["entries"]
            self.assertEqual([entry["name"] for entry in entries], ["value01", "value02", "value03"])
            self.assertEqual([entry["index"] for entry in entries], [0x6000, 0x6010, 0x6020])
            self.assertEqual([entry["type"] for entry in entries], ["U8"] * 3)
            report = audit(root=root, output=root / "generated")
            self.assertEqual((report["total"], report["converted"], report["unsupported"]), (5, 1, 4))
            self.assertEqual(yaml.safe_load((root / "generated/Device.yaml").read_text()), description)
            self.assertEqual(len([r for r in report["profiles"] if "Ambiguous" in r.get("reason", "")]), 2)
            self.assertEqual(sum(report["rejectionCategories"].values()), 4)
            self.assertEqual(report["rejectionCategories"]["Ambiguous hardware script basename"], 2)
            self.assertEqual(report["byDirectory"]["(root)"]["converted"], 1)

    def test_reject_invalid_pdo_and_inconsistent_identity(self):
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hardware").mkdir()
            script = root / "hardware/ecmcDevice.cmd"
            for bad in (
                'Cfg.EcAddEntryDT(0,2,3,2,3,0x1a00,0x6000,1,U24,value)',
                'Cfg.EcAddEntryDT(0,2,4,2,3,0x1a00,0x6000,1,U8,value)',
                'Cfg.EcAddEntryDT(1,2,3,2,3,0x1a00,0x6000,1,U8,value)',
            ):
                with self.subTest(command=bad):
                    script.write_text('ecmcConfigOrDie "Cfg.EcSlaveVerify(0,0,2,3)"\n'
                                      f'ecmcConfigOrDie "{bad}"\n')
                    with self.assertRaises(ValueError):
                        convert("Device", root=root)

    def test_channel_guards_and_legacy_pdo_overloads(self):
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hardware = root / "hardware"
            hardware.mkdir()
            script = hardware / "ecmcDualDrive.cmd"
            commands = [
                "Cfg.EcSlaveVerify(0,0,0x2,0x3)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,1,1,bit)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,2,2,bits)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,3,3,1,status)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,4,4,counter,0)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,5,8,1,signedByte)",
                "Cfg.EcAddEntryComplete(0,0x2,0x3,2,3,0x1a00,0x6000,6,8,unsignedByte,1)",
                "Cfg.EcSetSlaveNeedSDOSettings(0,02,1)",
                "Cfg.EcSetSlaveNeedSDOSettings(0,1,1)",
            ]
            script.write_text("".join(f'ecmcConfigOrDie "{cmd}"\n' for cmd in commands))
            policies = hardware / "native/policies"
            policies.mkdir(parents=True)
            policy = {"motorSettingsByChannel": {
                1: {"requiredSdo": [{"index": 0x9000, "subindex": 1, "type": "U16"}]},
                2: {"requiredSdo": [{"index": 0x9100, "subindex": 1, "type": "U16"}]},
            }}
            (policies / "DualDrive.yaml").write_text(yaml.safe_dump(policy))
            generated = convert("DualDrive", root=root)
            self.assertEqual(generated["requiredSdoChannels"], [1, 2])
            self.assertNotIn("requiresSdoSettings", generated)
            self.assertEqual(generated["motorSettingsByChannel"], policy["motorSettingsByChannel"])
            self.assertTrue(generated["offlineOnly"])
            entries = generated["syncManagers"][0]["entries"]
            self.assertEqual([entry["type"] for entry in entries],
                             ["B1", "B2", "B3", "B4", "S8", "U8"])
            self.assertFalse(entries[3]["updateInRealtime"])
            self.assertNotIn("updateInRealtime", entries[5])
            for bad in ("Cfg.EcSetSlaveNeedSDOSettings(0,0,1)",
                        "Cfg.EcSetSlaveNeedSDOSettings(0,257,1)",
                        "Cfg.EcSetSlaveNeedSDOSettings(0,1,0)"):
                script.write_text("".join(f'ecmcConfigOrDie "{cmd}"\n' for cmd in commands + [bad]))
                with self.assertRaises(ValueError):
                    convert("DualDrive", root=root)
            script.write_text("".join(f'ecmcConfigOrDie "{cmd}"\n' for cmd in commands))
            policy["motorSettingsByChannel"][3] = policy["motorSettingsByChannel"][2]
            (policies / "DualDrive.yaml").write_text(yaml.safe_dump(policy))
            with self.assertRaisesRegex(ValueError, "lacks SDO guard"):
                convert("DualDrive", root=root)

    def test_startup_numeric_validation(self):
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hardware").mkdir()
            script = root / "hardware/ecmcDevice.cmd"
            # The existing C++ catalog rejects these, so the audit must not
            # count them as successful conversions.
            for fragment in (
                ["Cfg.EcAddSdo(0,0x1011,1,1,4)"],
                ["Cfg.EcAddSdo(0,0x8000,256,1,1)"],
                ["Cfg.EcAddSdo(0,0x8000,1,1,1)", "Cfg.EcAddSdo(0,0x8000,1,2,1)"],
                ["Cfg.EcSlaveConfigWatchDog(0,2498,0)"],
            ):
                script.write_text('ecmcConfigOrDie "Cfg.EcSlaveVerify(0,0,2,3)"\n' +
                                  "".join(f'ecmcConfigOrDie "{cmd}"\n' for cmd in fragment))
                with self.assertRaises(ValueError):
                    convert("Device", root=root)

    def test_audit_categories(self):
        from audit_hardware import rejection_category
        examples = {
            "hardware/device.cmd:4: hardware/shared.cmd:7: 'MISSING'": "Unresolved macro",
            "hardware/device.cmd:2: Unsupported statement: ecmcIf": "Unsupported statement: ecmcIf",
            "Unsupported command: Cfg.EcSomething(0,1)": "Unsupported command: EcSomething",
            "Invalid or duplicate startup SDO address: Cfg.EcAddSdo(0,1,1,1,1)":
                "Invalid or duplicate startup SDO address",
        }
        for reason, category in examples.items():
            self.assertEqual(rejection_category(reason), category)

    def test_el7062_default_and_parameterized_startup(self):
        from generate_hardware_yaml import convert
        for profile, mode, guard in (("EL7062", 9, [1, 2]), ("EL7062_CSP", 8, [1])):
            with self.subTest(profile=profile):
                generated = convert(profile)
                checked_in = ROOT / "hardware/native/beckhoff" / (profile + ".yaml")
                self.assertEqual(generated, yaml.safe_load(checked_in.read_text()))
                self.assertTrue(generated["offlineOnly"])
                channels = generated.get("requiredSdoChannels", [1] if generated.get("requiresSdoSettings") else [])
                self.assertEqual(channels, guard)
                self.assertEqual([len(g["entries"]) for g in generated["syncManagers"]], [6, 16])
                startup = generated["startup"]
                self.assertTrue(startup["resetRequired"])
                self.assertEqual([item["value"] for item in startup["immediateSdo"]], [mode, mode])
                self.assertEqual([item["value"] for item in startup["queuedSdo"]],
                                 [mode, mode, "cycleNs", "cycleNs", 0])
                self.assertEqual(startup["dc"], {
                    "assignActivate": 0x700, "sync0CycleNs": 62500, "sync0ShiftNs": 0,
                    "sync1CycleNs": {"base": "cycleNs", "offsetNs": -62500}, "sync1ShiftNs": 0,
                })
                self.assertEqual(startup["timing"]["input"], {
                    "source": "cycleOnly",
                    "override": {"cycleOffset": -1, "eventOffsetNs": -45000, "uncertaintyNs": 31250},
                })
                self.assertEqual(startup["watchdog"], {"divider": 2498, "intervals": 2000})
                self.assertEqual(startup["u32SumChecks"][0]["maxEach"], 5000)
                self.assertEqual(startup["u32SumChecks"][0]["maxSum"], 6000)
                # Resolve alternative default parameters through the same shared
                # script, not a separately coded EL7062 rule.
                variant = convert(profile, parameters={"FAN": "1", "SYNC_0_SHIFT": "-100"})
                other = variant["startup"]
                self.assertEqual(other["queuedSdo"][-1],
                                 {"index": 0xf800, "subindex": 0x18, "type": "U8", "value": 1})
                self.assertEqual(other["u32SumChecks"][0]["maxEach"], 6000)
                self.assertEqual(other["u32SumChecks"][0]["maxSum"], 10000)
                self.assertEqual(other["dc"]["sync0ShiftNs"], -100)
                self.assertEqual(other["timing"]["input"]["override"]["eventOffsetNs"], -45100)
                with self.assertRaisesRegex(ValueError, "Canonical configuration rejected"):
                    convert(profile, parameters={"FAN": "2"})
                with self.assertRaises(ValueError):
                    resolve_hardware(profile, 0)
    
    def test_restricted_conversion_expressions(self):
        from resolve_hardware import integer_expression, boolean_expression
        self.assertEqual(integer_expression("cycleNs - 62500"), "cycleNs-62500")
        self.assertEqual(integer_expression("cycleNs/2"), "halfCycleNs")
        self.assertEqual(integer_expression("-45000+(-100)"), "-45100")
        self.assertTrue(boolean_expression("1=1"))
        self.assertFalse(boolean_expression("('0'!='0' and '0'!='1')"))
        for bad in ("cycleNs+halfCycleNs", "2*cycleNs", "variable+1", "1.5", "1/0",
                    "__import__('os')", "2147483648"):
            with self.subTest(expression=bad), self.assertRaises(ValueError):
                integer_expression(bad)
        with self.assertRaises(ValueError):
            boolean_expression("f() == 1")

    def test_reject_invalid_timing_conversion(self):
        from generate_hardware_yaml import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hardware").mkdir()
            script = root / "hardware/ecmcTiming.cmd"
            for bad in (
                "Cfg.EcSlaveConfigDC(0,0x700,-1,0,0,0)",
                "Cfg.EcSetSlaveTimingSource(0,2,1)",
                "Cfg.EcSetSlaveTimingOverride(0,2,-1,-45000,-1)",
                "Cfg.EcSetSlaveTimingUpdateDivisor(0,2,0)",
                "Cfg.EcAddStartupSdoU32SumCheck(0,0x8011,0x34,0x8011,0x34,5000,6000)",
                "Cfg.EcAddStartupSdoU32SumCheck(0,0x8011,0x34,0x8111,0x34,6000,5000)",
            ):
                script.write_text('ecmcConfigOrDie "Cfg.EcSlaveVerify(0,0,2,3)"\n' +
                                  f'ecmcConfigOrDie "{bad}"\n')
                with self.subTest(command=bad), self.assertRaises(ValueError):
                    convert("Timing", root=root)
