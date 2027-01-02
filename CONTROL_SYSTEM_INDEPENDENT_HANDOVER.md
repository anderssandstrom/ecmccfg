# Control-system-independent ecmccfg — current handover

Updated 2027-01-02. Branch `control-system-independent` in both repositories. Maintain this file and the corresponding ECMC handover/architecture overview.

- Latest verified catalog/converter code revision: `394c21dfbc0b2f80d18d9ad7f516763bdc972c99`. All three workflows passed: [offline catalog/conversion](https://github.com/anderssandstrom/ecmccfg/actions/runs/53215250491), [Jinja](https://github.com/anderssandstrom/ecmccfg/actions/runs/53215250529), [hardware-free](https://github.com/anderssandstrom/ecmccfg/actions/runs/53215250473).
- Companion ECMC commit [fb6c419](https://github.com/anderssandstrom/ecmc/commit/fb6c419c46ff77f6c8ebb3e66e65b99447e4acfe) pins that verified catalog revision and runs the actual catalogs through native and OPC UA full-build CI. It checks generated EL7062 and EL7062_CSP, both cycle rates, guard/reset behavior, the eight newly converted I/O/encoder terminals, and existing servo example. New CI pending. Prior ECMC `7f24c3a` full builds passed; hardware-free 107/108 passed with standalone PLC library compilation timeout.
- Conversion derives declarative YAML from canonical ecmccfg scripts. Do not edit generated mappings manually or introduce terminal-specific C++. Audit counts scripts (including helpers), not distinct hardware devices. Engineering conversion may use Python; native production startup must not. Preserve original IOCSH, Python/Jinja, ECB and EPICS behavior. Shared hardware resolver headers are identical.
- The two EL7062 modes have 22 PDO entries each. CSV requires SDO settings for channels 1 and 2, CSP declares channel 1 only in the canonical script; investigate the discrepancy rather than silently change it. Both variants are offline-only; physical startup/order not yet qualified. FAN defaults to 0; variant parameters remain engineering-time only.
- Next: derive generic multi-channel motor configuration/policies, broaden conversion of the entire existing hardware database, preserve unresolved constructs in audit, integrate native axis/channel configuration with ECMC, qualify hardware and RT timing before removing guards.
- Direct GitHub connector only, no local execution or Work Mode; avoid CI polling. This handover-only revision leaves catalog code unchanged, so the ECMC pin intentionally remains at the verified code revision.

## Development history

## Canonical DC/timing conversion and EL7062 catalogs — 2027-01-02

Previous ecmccfg 055032c all workflows passed (offline 53213613098, hardware-free 53213613093, Jinja 53213613115). Audit 168/876 scripts (not terminals). ECMC 7f24c3a introduces declarative DC, endpoint timing and U32 sum checks; full builds 53214283438 and hardware-free 53214283445 still running at last check.

Engineering converter now uses balanced lazy nested macro defaults, scoped include arguments including shared scripts/ helpers, generic quoted/comma epicsEnvSet including expanded variable names, restricted integer/affine timing arithmetic and literal comparisons/ternary prefixes (no eval, shell execution or production Python). Resolve canonical script failures explicitly, never skip unknown active statements. Extract explicit DC times, timing source/override/divisor and startup U32 sum checks. Optional --define NAME=VALUE engineering parameters generate offline-only variants into a separate output directory; native runtime parameterization not yet implemented.

Added default EL7062 and EL7062_CSP catalogs from canonical PDO, SDO, DC, timing and current-limit scripts. Each has 22 PDO entries and default FAN=0. CSV declares two mandatory SDO channels, CSP currently declares only channel 1 in the canonical script despite two PDO channels; preserved rather than silently changing EPICS behavior. Both offlineOnly, reset consent required. CI tests compare parsed checked-in catalogs with converter output and check FAN=1 limits, invalid FAN, SYNC0 shift and rejection of unsupported expressions/timing. New CI pending; actual converter not locally run. No physical startup or startup ordering qualification, no motor-policy or channel-to-axis completion yet.

Next verify both CIs, pin companion catalog in ECMC and run end-to-end offline bus plans for actual EL7062 CSV/CSP; resolve canonical CSP channel-2 guard discrepancy deliberately, generate reusable channel-specific motor profiles/policies and finish generic axis binding, then physical qualification. Continue audit-based generic conversion improvements.

## Channel-aware catalog conversion and audit diagnostics — 2027-01-02

Previous ecmccfg c5d05cc all workflows passed (offline 53211986024, Jinja 53211985896, hardware-free 53211985943). Offline audit converted 154/876 hardware .cmd files including helper/component scripts. ECMC b471499 introduces requiredSdoChannels and motorSettingsByChannel, motorProfiles per channel; full 53212814276 and hardware-free 53212814282 still running at last check.

Converter now emits sorted one-based channel requirements (1..256), retains requiresSdoSettings for channel 1, supports channel-indexed explicit policy data, and handles all three EcAddEntryComplete overloads for core-supported 1–4/8/16/32/64-bit types, including RT flags. Reject unsupported SDO guard disable, invalid or repeated startup SDO addresses per phase, hidden resets, out-of-range startup/DC/watchdog fields. Audit logs aggregate rejection categories and per-directory counts in addition to full artifact, to make generic conversion gaps visible without local execution. Added synthetic regression coverage; existing checked-in catalog parity remains required. New CI pending; no new native startup dependency or IOCSH change. EL7062 still unsupported pending general DC timing, startup timing overrides and current-limit validation.

Next review audit categories in CI logs, implement generic DC timing and typed startup checks in ECMC after green CI, extend converter and publish EL7062 variants. Keep physical execution guarded; no terminal-specific C++ branches.

## Catalog-wide engineering conversion audit — 2027-01-01

Previous ecmccfg 02be12c passed all three workflows; user confirmed ECMC 6351c2d CI passed (additional native PDO types and offlineOnly guard). This increment reconstructs the pending converter work from the canonical committed source, using only the GitHub connector. Conversion supports scoped include arguments, checked file includes, default reset options and integer channel formatting. Validate explicit identity, consistent slave identity, PDO datatype/name/address range and aliases; reject unsupported statements rather than guess.

Added eight default-profile catalogs (EL1008, EL1252, EL2004, EL3202, EL3255, EL4132, EL5042, EL5102), all offlineOnly. Catalog files are assembled from the committed canonical scripts; CI checks exact parsed equality with generator output. Audit inventories every hardware .cmd file (including helpers and partial profiles), records conversion/rejection reasons and publishes converted YAML plus JSON as a CI artifact. Counts are not hardware qualification; current CI and full catalog conversion results pending. No local execution, production Python, legacy script or RT changes.

Next inspect audit rejection categories and expand supported constructs generically, especially multichannel SDO state, DC timing and EL7062 startup. After green CI pin this catalog revision in ECMC and exercise the expanded catalogs using native offline planning. Keep physical startup guarded.

## Generic hardware conversion and policy — 2027-01-01

User requires hardware-specific data in YAML generated from existing ecmccfg snippets, not device-name branches in C++. eae8828 passed all three workflows (53150743061, 53150743154, 53150743133). Converter can discover unlisted hardware scripts by exact basename for engineering conversion, recursively resolve supported includes, and extract typed startup SDO, DC, watchdog and delay data. Unsupported commands/calculations fail conversion. EL7041 motor validation is declared in hardware/native/policies/EL7041.yaml and emitted into the generated catalog; rules preserve previous C++ minimum and current comparison. CSP conversion has full catalog parity test. New CI pending. No legacy IOCSH or production Python changes. Next remove device-specific C++ planner branches using this policy and continue broad conversion/qualification.

## EL7211-9014 canonical startup data — 2027-01-01

The CSP catalog now describes reset, seven immediate SDO writes, DC assign activate 0x700, watchdog 2498/2000, four queued SDOs (including cycle time and CSP mode), and a ten-second startup delay. Example explicitly opts into reset and specifies 1 kHz. Engineering-only parity test compares the active legacy commands. No motor completion or physical qualification claimed. New CI pending; do not pin until native parser supports the startup metadata and ecmccfg CI passes. Previous d3140f2 remains qualified.

## CSP integration qualification checkpoint — 2027-01-01

All three ecmccfg workflows passed at d3140f2: Jinja 53149007910, hardware-free 53149007982 and offline native configuration 53149007958. ECMC faaf3a5 now pins that revision and checks the published EL7211-9014 CSP example and actual PDO catalog in native and OPC UA integration CI. New ECMC CI pending. Physical execution remains guarded. Next compare mandatory startup settings against the canonical EL7211-9014 hardware scripts before implementing their native planning and qualification.

## EL7211-9014 CSP example — 2027-01-01

ECMC 7494643 passed full builds 53145975014 and hardware-free 53145975021 with synthetic CSP signals. ecmccfg da08362 passed all workflows. New catalog and example CI pending. Local comparison verified vendor, product and all nine active PDOs against ecmcEL7211-9014_CSP_ALL.cmd.

Offline example hardware/native/examples/EL7211-9014-CSP-system.yaml uses explicit limit links. Verify wiring before commissioning. Physical execution remains guarded. Next pin this revision in ECMC CI, test the real example, then qualify reset policy, SDOs, distributed clocks, watchdog and startup delay.

## CSP drive validation — 2027-01-01

84cff4f passed full builds 53139191957 (EPICS, native 15/15, OPC UA) and hardware-free 53139191780. All three ecmccfg workflows passed at 6635bcc.

ECMC a56ef24 native production-core test validates an unpowered real-axis object with in-memory control/status words, U64 CSP setpoint, F64 primary encoder and U64 secondary encoder. Expect CSP validation to pass with encoder 2 and reject encoder 1 with ERROR_DRV_INVALID_DRV_MODE. This increment awaits CI. No hardware or RT execution. The native EL7041 planner still maps CSV. Next qualify native CSP profile planning separately before physical startup.

## Shared encoder mask correction — 2027-01-01

ECMC 84cff4f core masks use integer operations through 64 bits, including shifted contiguous masks. Native planning lifts the temporary 53-bit restriction. Absolute fields are limited to 62 bits because getAbsRangeRaw returns signed 2^bits. The full-width register retains existing disabled turn counting. Double positions still have limited precision. Rebuild consumers of the encoder class because the cached wrap span changes its size.

Isolated Clang UBSan tests of the changed methods passed all 2,080 contiguous masks, both wrap directions, invalid widths and legacy thresholds. Native core and catalog tests expanded. Prior 08d78ef workflows 53138716814 and 53138716556 were running at last check. Latest CI unverified. Next check full builds and hardware-free tests, then qualify CSP drive binding. Physical startup stays guarded.

## CSP and encoder validation — 2027-01-01

b101ba9 passed full builds 53125459318 (EPICS, native, OPC UA) and hardware-free 53125459354. Companion ecmccfg 4c0a39c passed all three workflows. ECMC 08d78ef awaits CI.

Test CSP selection on a real-axis object before RT without activating hardware. Native planning now rejects cyclic startup references and encoder widths above 53 because the core builds the mask in double. 64-bit PDOs remain usable with narrower encoders. No EPICS or RT changes. Local isolated C++ checks covered 216 three-encoder reference combinations and widths 1–64. Next verify CI, review core wide-mask handling separately and qualify drive binding and physical startup. No hardware qualification claimed.

## Encoder regression coverage — 2027-01-01

ECMC b101ba9 added offline CLI checks with unmodified PSI enc3.yaml and enc4.yaml from the pinned ecmccfg checkout. A synthetic EL7041 base axis replaces the original startup script and legacy .enc entry. Separate production core smoke checks selected encoder settings, primary selection and configuration restoration on a virtual axis without starting RT. No physical execution.

c79b694 native (15/15), OPC UA and hardware-free passed. EPICS still running at last check (53124383917). New tests unverified in CI. Next verify these tests, CSP drive selection and hardware startup. Preserve existing EPICS, ECB and Python workflows.

## Flat additional encoder entries — 2027-01-01

ECMC c79b694. Under axes[].encoders[], settings such as numerator, primary and homing can now sit alongside device and channel. Existing file and encoder mappings remain supported. Use one form per entry. The shared C++ parser and profile resolver handle all three. No runtime or EPICS changes.

Added command parity and invalid input tests. Local YAML fixture equivalence passed. ECMC full builds 53124383917 and hardware-free tests 53124383907 pending. Next check native catalog, OPC UA and EPICS, then qualify unchanged legacy examples and runtime behavior. Physical startup remains guarded.

## Named additional encoders — 2027-01-01

ECMC 01f118a native --plan-axis-parameters accepts device and optional one-based channel on embedded or external additional encoder entries. The C++ loader uses the shared encoder profile and preserves explicit YAML fields. Supply denominator when absent from the profile. Position must belong to the selected terminal. This is offline planning only. No IOCSH or RT changes.

85a2ee2 hardware-free CI passed. Native and OPC UA failed compiling duplicate test declarations in 53123218234. Fixed those declarations and YAML indentation here. Standalone C++ EL5042 channel 2 mapping and invalid channel 3 passed locally. New full CI pending. Next verify native catalog tests, legacy fixtures and runtime behavior. Physical startup remains guarded.

## Encoder homing follow-up

- ECMC 85a2ee2 adds additional encoder homing planning and shared YAML parsing. CI is unverified.
- Continue with unchanged multi_encoder example parity, hardware profile defaults and runtime regression. Physical execution remains guarded.
- The previous checkpoint below records the CI status before this follow-up.

## Multiple encoder checkpoint — 2027-01-01

- ECMC c224c55 adds scoped macro handling, encoder selection and reference options, count validation, and wide PDO catalog types. CI is unverified.
- Previous ECMC bfca53f passed hardware-free CI 53121424383. Full build 53121424355 passed EPICS but native/OPC UA failed native_hardware_catalog on unsupported PDO types.
- Next verify the new build and compare unchanged multi_encoder examples with legacy rendering. Additional homing, profile defaults and runtime tests remain open. No hardware qualification claimed. Existing Python/Jinja and ECB paths remain supported.

## Current checkpoint — 2026-12-31

- ECMC two-parent RC2 merge ab50c7d: EPICS, native, OPC UA and hardware-free regression CI all passed. Both repositories are zero commits behind their respective RC2 branches.
- ECMC follow-up through fe02639: resolve explicit drive/encoder/sensor PDO overrides before validating defaults, remove unused encoder control/status requirements, add positive and negative regression coverage. Follow-up CI 52981823992 / 52981824054 not yet qualified.
- Native production configuration must use a generic C++ interpreter and typed parsing of the existing ecmccfg axis YAML schema, not IOCSH emulation or mandatory ECB/Jinja rendering. Existing ECB and Python/Jinja EPICS paths remain supported; reuse canonical hardware profile resolution and compare against legacy rendering as a test oracle.
- Next: consolidate hardware profile expansion, generalize beyond EL7041, support additional encoders and internal links, qualify physical startup and compare RT performance. Physical execution remains guarded. No hardware qualification claimed.

# Architecture decision — 2026-12-30 (takes precedence over earlier decisions)

User requires unchanged existing ecmccfg axis YAML to work exactly as with EPICS, including defaults, hardware profile resolution, multiple encoders, homing, PLC/internal links and legacy syntax. Native system/topology YAML may differ; do not extend an independent axis dialect as the production path. Reuse existing ECB and canonical hardware profile processing; preserve Python/Jinja and IOCSH behavior. No new Python production dependency or RT overhead. Existing typed native axis parser is experimental until equivalence is demonstrated. Next: inventory existing ECB/native rendering and profile expansion, select unchanged physical and virtual axis fixtures, compare ordered core commands with EPICS, and qualify execution via generic C++ interpreter. Avoid adding individual schema keys before this review. Last verified green ecmc checkpoint e7b3d33; later homing and sensor commits through d783b04 not yet qualified. Physical startup remains guarded.

---

## Motor validation and reset update (2026-12-29)
ECMC head 569b080 adds full offline motor validation through --validate-motors hardware motors. The EL7041 plan validates positive run current, voltage, resistance and steps; standby current may be zero but cannot exceed run current. It queues five required SDOs and marks channel 1 configuration done before EcApplyConfig. The done flag is not transfer confirmation. Optional slave reset: true generates the canonical reset after identity verification; default false. Physical motor configuration and reset remain blocked. Regression tests added for exact ordering, electrical checks, missing profile and reset behavior; not yet verified. CI at 569b080: hardware-free 52626079439 running, full builds 52626079335 pending. Avoid further ECMC pushes until CI completes. Next verify CI and test discovery, qualify device limits and hardware execution, then symbolic physical axis configuration. No Python startup, no EPICS changes.

## Native motor planning increment (2026-12-29)
ECMC now has nativeMotorProfile.h strict U16 YAML parser and catalog loader, optional slave motorProfile binding, --validate-motors hardware motors and --plan-bus hardware [motors]. EL7041 offline plan checks 0x8010 subindices 1,2,3,4,6 and emits EcAddSdo before EcApplyConfig. No SDO done marker or physical execution enabled. Exact plan and rejection regression added in aec4743. ECMC CI at 26f9b34: full builds 52624587416 pending, hardware-free 52624587468 in progress; newer test commit not yet verified. ecmccfg CI at b2c768b all three passed (52613415991, 52613415950, 52613415947). Next verify latest CI and test discovery, CLI tests, motor electrical constraints and full device initialization including SDO completion semantics; then physical axis. No RT or EPICS changes; no Python startup.

## Motor profile increment (2026-12-29)
EL7041 conversion CI passed ecmccfg 52612812984; EcAddEntryComplete signed overload verified in ecmcCmdParser.c. ecmccfg 14773a1 adds hardware/native/motors/EL7041-Leadshine-57HS09-series.yaml, separate from hardware database, typed U16 SDO entries copied from canonical motor script; 98f0c42 adds exact parity test. New motor test CI pending. No C++ motor profile loader or SDO execution yet; physical preflight remains blocked. Next C++ strict profile parser, explicit slave profile binding, validate compatible hardware and mandatory SDO coverage, then execution/lifecycle and physical axis. No reset by default, no Python startup. ECMC full builds 52612804645 pending at last check.

## EL7041 offline conversion (2026-12-29)
ecmccfg b127014 adds conversion-only allowlist and legacy reset metadata; existing executable command resolver still rejects EL7041. 7590a19 adds 16-bit legacy signed/unsigned mapping conversion, explicit RT flag and mandatory SDO metadata; a7a7e30 adds individual EL7041 YAML with 10 PDOs and legacy alias, 110933e adds parity test. YAML assembled from canonical snippets, generator execution/CI pending. Legacy reset is not executed; native physical configure remains blocked by mandatory SDO preflight. Next verify CI and legacy EcAddEntryComplete overload semantics, then design typed motor/SDO profiles and physical axis bindings. No Python startup or RT changes.

## Motion PDO and SDO preflight increment (2026-12-29)
ecmc 76f6e4b/f888d73 add B1/U16/S16 and updateInRealtime (default true; false emits trailing 0, verified parser semantics); 6d33aaf tests mixed typed PDOs. Signal declarations still B1 only. da6fdef/10b44ad/dd66532 add requiresSdoSettings metadata, offline plan emits existing NeedSDOSettings(pos,1,1), physical configure rejects before initialization until motor/SDO profiles implemented; 3e4e37d adds CLI regression. No SDO writes or reset implemented. CI pending, preceding runs 52611682905/52611682888 in progress/pending at check. Next verify CI, extend offline conversion for EcAddEntryComplete signed overload, explicit RT flag and reset/SDO metadata, then EL7041 YAML and parity. No RT loop or EPICS changes; no Python startup.

## Mixed PDO mapping increment (2026-12-29)
ecmc d59cf52 models per-entry direction/SM and optional/multiple aliases, parses individual grouped YAML directly; legacy flat parser populates same per-entry fields. 784befb and 57287e4 update planner/index; 0ecaf1e adds mixed SM2 output/SM3 input and alias tests. B1 only remains intentionally; next verify CI, add signed/unsigned types and SDO safety before EL7041. No physical qualification. No Python startup, EPICS or RT changes. CI pending.

## Hardware directory loading (2026-12-29)
ecmc 507e0ff adds C++17 filesystem directory loading of immediate .yaml/.yml files, sorted, rejects empty directory and duplicate hardware types; existing single-file catalog remains supported. df8b157 adds CLI offline plan and duplicate rejection regression. Directory is nonrecursive; use hardware/native/beckhoff, not parent containing legacy catalog. CI pending; preceding reader full build 52610076913 was pending at last check. Next verify CI, extend per-entry SM/direction/type and alias model, mandatory SDO safety, EL7041 and physical axis links. No RT/EPICS changes or Python startup dependency.

## C++ individual hardware reader increment (2026-12-29)
ecmccfg CI all passed at a6c31d7: offline 52609028173, Jinja 52609028098, regression 52609028114. ecmc 5c40639 adds transitional parseIndividualHardware and loadCatalog single-file dispatch; strict adapter supports zero/one SM and exactly one alias per entry, existing B1 model; rejects unsupported grouped features. 54f2e71 tests equivalent bus plan for two individual fixture descriptions merged in memory. CI pending. CLI still accepts one catalog path, not directory or multiple individual files; next add directory loading and duplicate detection, then per-entry SM/direction/types and SDO safety. No RT or EPICS changes; no Python startup.

## Individual hardware YAML increment (2026-12-29)
ecmccfg c5c705e adds generator hexadecimal roundtrip and grouped schema parity test; 4077fac and 9b4347f add individual EK1100/EL2008 YAML under hardware/native/beckhoff from canonical mappings; a7dd4d1 compares checked-in files with actual generator output in CI. Files assembled from verified mappings, not locally executed generator. CI pending. Existing flat catalog retained and native C++ reader not yet migrated. Next verify CI, adapt C++ reader to grouped individual files, then extend motion terminal conversion and SDO safety. Python offline only; native startup C/C++.

## Final language boundary clarification (2026-12-29; supersedes previous language decision)
User explicitly allows Python for offline conversion, engineering tools, ecmc_cfg_tool, ESI import and tests. Anything in the new native/OPC UA startup path must be C or C++: YAML loading, profile resolution, validation, configuration execution, hardware initialization and runtime. No required Python preprocessing or subprocess during startup. Keep existing engineering-only Python generator/resolver; no C++ rewrite required. Existing EPICS Python/Jinja and ECB workflows remain supported for backward compatibility. Next continue generator parity tests, individual YAML generation, C++ catalog reader adaptation, EL7041 and physical axis support. No implementation change in this clarification.

## Superseding language decision (2026-12-29)
User explicitly prefers C++ for long-term maintainability, including new engineering-time hardware import/generation tools, not merely production runtime. Stop extending new Python resolver/generator prototypes; replace with C++ using shared yaml-cpp model, then retire prototypes after parity coverage. Future ESI import in C++. Preserve existing EPICS Python/Jinja and ECB workflows unchanged. Current C++ runtime/parser work remains valid. ecmccfg offline CI 52607604497 failed at 283db6c because EL7041 was prematurely added to supported profiles; b923551 removes it from allowlist, verification pending. No C++ importer implementation yet. Next implement C++ conversion and tests, generate individual YAML, migrate catalog reader, then motion terminals and physical axis links.

## Hardware database direction (2026-12-29)
Agreed: generate individual declarative hardware YAML descriptions from existing canonical ecmccfg hardware snippets first; ESI XML import/cross-validation later. Standard YAML sequences, slave type identifies hardware, profile reserved for reusable settings, optional slave id must match physical position. Engineering-only generator tools/native-config/generate_hardware_yaml.py in ecmccfg commits a213294 and 90ba057 emits syncManagers with direction and entries, aliases, hexadecimal numeric identifiers. Currently only EK1100/EL2008 resolver supported; generator not executed or CI verified, no generated individual files yet. Native C++ catalog still uses earlier schema; adapt reader/planner/index and add parity tests before extending EL7041 (mixed directions, SM2/3, U16/S16, optional entry flags, mandatory SDO settings, reset policy). Preserve canonical EPICS scripts, Python/Jinja and ECB; no Python/XML production dependency or RT overhead. Last verified ecmc full builds 52591279714 and regression 52591279723 passed at 0f414f6; physical bench unqualified. Next verify generator, add fixtures and generated files, extend catalog and motion terminal support, then physical axis links. Do not claim hardware qualification from CI.
 
## Catalog parity and native CI repair
Added engineering-only catalog-to-canonical-script command parity tests for EK1100/EL2008 at positions 0,1,17 (ecmccfg 7f0bee5, 1978efe). ECMC full CI 52578697270: EPICS passed, native and OPC UA failed solely native_yaml_lifecycle due missing virtual monitor link (0x14c02); hardware-free 52578697274 passed. Applied virtual-only PLC monitor overrides and external encoder source in native configuration (35d25de), matching existing OPC UA fixture setup; retest required, standalone simulated feedback behavior still needs qualification. Physical bus execution remains disabled. Next confirm CI and catalog parity, then implement bus execution.

## Native topology YAML and catalog increment
ECMC parses optional ethercat.masters/slaves with named profiles, validates topology, rejects physical startup explicitly until execution exists (ca8ad98, d86bd4e, 9297a9a). ecmccfg adds experimental hardware/native/profiles.yaml with EK1100 and EL2008 declarative mappings copied from existing scripts (71f951e). No legacy changes. Catalog parity test and loader still needed; avoid maintaining duplicate mappings long-term. Next verify actual core APIs and master bounds, implement catalog validation and mapping parity, then bus execution with verification. CI not checked for these commits.

# Architecture direction — 2026-12-29 (supersedes offline IOC fragment conversion roadmap)

User explicitly clarified that native ECMC and OPC UA configuration may be entirely different from EPICS configuration. Design for simplicity, flexibility and native needs; reuse existing definitions or components only where beneficial. Existing EPICS IOC shell, ECB and Python/Jinja workflows must remain supported and working. Do not require native configuration to render or interpret IOC shell fragments. Avoid duplicated PDO mappings where practical. Preserve shared ECMC core and RT behavior. No production Python dependency. Evaluate a native system model with named device references, profiles, explicit overrides, deterministic object creation and validation before RT. Schema and loader implementation are not yet selected. Existing offline prototype remains experimental; do not extend IOC emulation as the main direction. Next: review native core configuration API and hardware profile reuse, design minimal native system configuration and qualify one virtual axis and one physical bus. Previous offline composition CI 52571430225 passed.

## Offline startup composition — 2026-12-29
Existing IOC shell workflow remains fully supported, including Python/Jinja and ECB. Native-specific configuration optimization is allowed without changing legacy behavior. generate_bus.py now accepts ordered --axis-fragment files and uses the existing strict converter after bus configuration. CLI regression tests cover order and failure without partial output. Commits d6fa02f and 4c28582; CI not yet verified. Next: use actual ECB-rendered axis, qualify command execution in native ECMC, then SIMSLIT. No ECMC core or RT changes.

## Bus generation increment
Previous offline resolver CI 52525683775, Jinja 52525683656 and hardware-free 52525683668 all passed. Added engineering-only generate_bus.py for master 0, contiguous physical positions, ordered hardware commands and final EcApplyConfig. No axis or runtime execution yet; new CI pending. Next: ECB axis integration and native runtime qualification.

## Offline prototype increment
Engineering-only Python resolver for EK1100/EL2008, reads canonical hardware scripts, shared EX2008 mapping and default slave verification command. Explicit allowlist, rejects unsupported statements. No reset or firmware-read options; not a general shell interpreter. Unit tests and dedicated CI added; CI and native execution not yet qualified. Next: verify CI, combine master and hardware commands with rendered axis and test native execution.

# Architecture decision — 2026-12-29 (supersedes earlier configuration roadmap)

User approved moving from IOC shell emulation to ahead-of-startup configuration generation. Keep native core, OPC UA, shared functional tests and trusted C++ command execution. Stop extending IOC shell emulation (nested SCRIPTEXEC, IOC macro scope, etc.) as a production runtime requirement. Retain existing experimental interpreter for qualification until replacement is proven.

Target: system YAML + existing axis YAML + shared hardware definitions + PLC files -> offline configuration generator -> validated, ordered, resolved ECMC commands and deployment assets -> native runtime. No unresolved macros, shell commands, EPICS records or Python dependency in native production runtime. Configuration generation may run on an engineering host. Preserve existing Python axis YAML/Jinja parser AND ECB renderer, shared compatible Jinja syntax, unchanged ECB, legacy EPICS startup and rendering parity CI. Do not duplicate hardware mappings or modify RC2/main.

Next: inventory actual hardware snippets and shared dependencies (EK1100, EL2008/EX2008, EL7041 variants, slaveVerify, ecmccomp). Compare reusable offline extraction/normalization against canonical declarative hardware definitions with legacy adapters. Do not select a new schema or rewrite hardware definitions until this review. Prototype one master, EK1100, EL2008 and one axis, then SIMSLIT. Qualify existing native/OPC UA CI in parallel. No RT changes.

Earlier entries below are historical; this decision takes precedence.

---

# Control-system-independent configuration — handover

Branch: control-system-independent. Base: v11.2.5_RC2. Do not merge into release branches without approval.

## Agreed architecture
Generic configuration interpreter usable by native ECMC, OPC UA installations and EPICS (core configuration without automatic record loading). Keep traditional IOC startup supported. Separate configuration, RT execution and communication. Reuse existing YAML/hardware profiles; no new required schema keys. Shared Jinja must work with ECB: no elif or unverified advanced syntax. Preserve default EPICS output.

## Current state
- Shared slit transport extracted; optional OPC UA adapter and mapping tests added. Mapping/rig compatibility still needs verification.
- Native axis template selection and Python/ECB parity tests added; default legacy output comparison enabled on branch.
- scripts/jinja2/native_commands.py handles strict Cfg fragments, simple macros/defaults, local env set/unset and restricted arithmetic.
- Arithmetic commit 4ce69b8fa0e586f64f852a0c1c0ba6a428063f02: Jinja workflow passed; hardware-free workflow cancelled. Explicit interpreter/ECB parity CI step added; pending verification.
- Inspected pinned ECB source (79a9ef6): yj_render.cc preprocesses Jinja syntax and renders via Inja; ecb.cc provides YAML build/read/update, not IOC command execution. Reuse ECB for rendering; keep post-render interpreter separate. ECB default/defined transformations operate on flattened YAML, so template-local flags require parity tests.
- Nested macro names now resolve with bounded expansion; recursive macros rejected. Arithmetic-style nested expressions now use the restricted numeric evaluator, including axis auto-increment; parity with IOC still pending. Nested macro commit Jinja CI passed, hardware-free in progress at last check.
- Converter is not a complete IOC interpreter and cannot yet configure full SIMSLIT.

## Next
1. Check CI, verify actual CLI template selection and ECB parity (including default byte-for-byte output).
2. Inspect ECB existing macro/expression capabilities before duplicating functionality; reuse where practical.
3. Support nested macros, conditions, script execution and hardware profile integration with fail-closed behavior; compare semantics against existing IOC.
4. Separate EPICS record generation from common configuration; generic interpreter must also work for EPICS core without records.
5. Run native SIMSLIT with shared functional tests, then HWSLIT and EPICS regression. Keep publication-specific tests separate.
6. No RT overhead, no unnecessary dependencies or parallel configuration engines.

Update this file after meaningful changes, including actual CI status and next tasks. Keep it short.

- Numeric ecmcIf/ecmcEndIf prefix selection added, including default/custom flags and skipped inactive arguments. Runtime query results, string matching, and conditional script inclusion still need implementation. CI pending.

## Production language constraint (2026-12-29)
User explicitly requires no new Python in production. Preserve existing Python YAML/Jinja parsing as-is. ECB remains the production renderer. The new Python native_commands.py is a development/test prototype only; do not extend it as a production engine. Implement the shared configuration execution layer in C++ (exact placement/API to be decided), usable from native runtime and EPICS, reusing existing ECMC expression evaluation and command parser wherever possible. Keep EPICS record loading separate. Next: review existing C++ IOC helpers and identify reusable code before porting functionality.

- CI 52501382054 Jinja passed; hardware-free 52501382108 failed solely on stale prototype assertion expecting unsupported ecmcIf. Native and EPICS template parity tests passed in that run. Corrected test to require unterminated conditional diagnostic; no production Python changes. Re-run pending.

- Actual template inspection found EPICS-only hardware panel links still emitted in native axis rendering. Guarded axisHWLinks and encoder panel-name script only in native mode; retained actual EtherCAT/PLC links. Added parity assertions. CI pending. No production Python changes.

- CI 52504776061: native physical CSV/CSP parity assertions caught remaining drive panel-name script. Guarded only drive metadata commands in native mode, retaining drive links. Jinja tests passed. Re-run pending.

- Actual ECB/native execution reached axis creation and initial position, failed on empty optional health link (0x20033). Native axis template now omits empty health link only; legacy rendering unchanged. Explicit health links retained. CI pending.

- CI 52506130925 failed ECB parser on single-quoted empty string in new health guard. Replaced with double-quoted string literals, consistent with existing ECB template syntax. No ECB changes. Re-run pending.
