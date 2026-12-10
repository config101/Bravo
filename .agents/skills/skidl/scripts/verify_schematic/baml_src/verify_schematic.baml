const MACOS_KICAD_BIN = "/Applications/KiCad/KiCad.app/Contents/MacOS";
const MACOS_KICAD_SYMBOLS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols";
const MACOS_KICAD_FOOTPRINTS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints";

const VIRTUAL_REF_PREFIXES: string[] = ["#PWR", "#FLG"];
const UNCONNECTED_NET_PREFIXES: string[] = ["unconnected-", "unconnected_"];
const UNCONNECTED_NET_NAMES: string[] = ["NC", "/NC", "~"];
const DEFAULT_ALLOWED_WARNING = "lib_symbol_mismatch";

class SExprError {
    message: string,

    implements baml.ToString {
        function to_string(self) -> string {
            self.message
        }
    }
}

class CommandError {
    message: string,

    implements baml.ToString {
        function to_string(self) -> string {
            self.message
        }
    }
}

class CommandOutput {
    exit_code: int,
    stdout: string,
    stderr: string,
}

interface CommandRunner {
    function run(self, program: string, args: string[], env: map<string, string?>) -> CommandOutput
        throws CommandError;
}

class LiveCommandRunner {
    implements CommandRunner {
        function run(
            self,
            program: string,
            args: string[],
            env: map<string, string?>,
        ) -> CommandOutput throws CommandError {
            let out = baml.sys
                .run(program, args = args, env = env, capture_output = true) catch (e) {
                    baml.errors.Io => throw CommandError { message: e.message },
                    baml.errors.Timeout => throw CommandError { message: e.message },
                    baml.errors.InvalidArgument => throw CommandError { message: e.message },
                };
            CommandOutput {
                exit_code: out.exit_code,
                stdout: out.stdout.to_string(),
                stderr: out.stderr.to_string(),
            }
        }
    }
}

class SAtom {
    value: string,
}

class SList {
    items: SExpr[],
}

type SExpr = SAtom | SList;

class TokenOpen {}

class TokenClose {}

class TokenAtom {
    value: string,
}

type SExprToken = TokenOpen | TokenClose | TokenAtom;

class PinRef {
    ref: string,
    pin: string,

    implements baml.ToString {
        function to_string(self) -> string {
            `${self.ref}:${self.pin}`
        }
    }

    implements baml.ops.Compare {
        function cmp(self, other: Self) -> baml.ops.Ordering {
            if (self.ref != other.ref) {
                self.ref.cmp(other.ref)
            } else {
                self.pin.cmp(other.pin)
            }
        }
    }
}

class NetlistConnectivity {
    physical_refs: string[],
    no_lib_refs: string[],
    groups: map<string, string[]>,
    group_pins: map<string, string[]>,
    pin_to_net: map<string, string>,
}

class MissingPinGroup {
    skidl_nets: string[],
    pins: string[],
    schematic_pin_nets: map<string, string>,
}

class ExtraPinGroup {
    schematic_nets: string[],
    pins: string[],
    skidl_pin_nets: map<string, string>,
}

class ParitySummary {
    passed: bool,
    skidl_component_count: int,
    schematic_component_count: int,
    skidl_group_count: int,
    schematic_group_count: int,
    no_lib_refs: string[],
    missing_in_schematic: string[],
    extra_in_schematic: string[],
    missing_pin_groups: MissingPinGroup[],
    extra_pin_groups: ExtraPinGroup[],
}

class ErcViolation {
    sheet: string,
    violation_type: string @json.rename("type"),
    severity: string,
    description: string,
}

class ErcSummary {
    passed: bool,
    kicad_version: string?,
    error_count: int,
    disallowed_warning_count: int,
    allowed_warning_count: int,
    excluded_count: int,
    errors: ErcViolation[],
    disallowed_warnings: ErcViolation[],
    allowed_warnings: ErcViolation[],
}

class VerificationSummary {
    passed: bool,
    schematic: string,
    netlist: string?,
    erc: ErcSummary,
    parity: ParitySummary?,
}

class CliOptions {
    schematic: string,
    netlist: string?,
    kicad_cli: string?,
    allow_warnings: string[]?,
    strict_warnings: bool,
    allow_all_warnings: bool,
    erc_output: string?,
    sch_net_output: string?,
    json_output: bool,
}

class ShowHelp {}

type CliAction = ShowHelp | CliOptions;

function is_dir(path: string) -> bool {
    let meta = baml.fs.metadata(path) catch (e) {
        baml.errors.Io => return false,
    };
    meta.is_dir
}

function is_file(path: string) -> bool {
    let meta = baml.fs.metadata(path) catch (e) {
        baml.errors.Io => return false,
    };
    meta.is_file
}

function is_executable_file(path: string) -> bool {
    let meta = baml.fs.metadata(path) catch (e) {
        baml.errors.Io => return false,
    };
    if (!meta.is_file) {
        return false;
    }
    if (baml.sys.platform() == "windows") {
        true
    } else {
        meta.is_executable
    }
}

function env_or_default(env_in: map<string, string?>?, key: string) -> string? {
    if (env_in != null) {
        env_in.get(key) ?? null
    } else {
        baml.env.get(key) catch (_) {
            baml.errors.Io => null,
            baml.errors.ParseError => null,
        }
    }
}

function set_if_absent(target: map<string, string?>, key: string, default_val: string) -> void {
    let cur = target.get(key) ?? null;
    if (cur == null) {
        target.set(key, default_val);
    }
}

function configure_kicad_env(env_in: map<string, string?>? = null) -> map<string, string?> {
    let target: map<string, string?> = if (env_in != null) {
        { ...env_in }
    } else {
        let base: map<string, string?> = {};
        for (
            let key in [
                "XDG_DATA_HOME",
                "MPLCONFIGDIR",
                "KICAD_SYMBOL_DIR",
                "KICAD6_SYMBOL_DIR",
                "KICAD7_SYMBOL_DIR",
                "KICAD8_SYMBOL_DIR",
                "KICAD9_SYMBOL_DIR",
                "KICAD10_SYMBOL_DIR",
                "KICAD10_FOOTPRINT_DIR",
                "PATH",
            ]
        ) {
            let val = env_or_default(null, key);
            if (val != null) {
                base.set(key, val);
            }
        }
        base
    };

    set_if_absent(target, "XDG_DATA_HOME", "/tmp/xdg_data");
    set_if_absent(target, "MPLCONFIGDIR", "/tmp/mpl_config");

    if (is_dir(MACOS_KICAD_SYMBOLS)) {
        set_if_absent(target, "KICAD_SYMBOL_DIR", MACOS_KICAD_SYMBOLS);
        for (let ver in [6, 7, 8, 9, 10]) {
            set_if_absent(target, `KICAD${ver}_SYMBOL_DIR`, MACOS_KICAD_SYMBOLS);
        }
    }

    if (is_dir(MACOS_KICAD_FOOTPRINTS)) {
        set_if_absent(target, "KICAD10_FOOTPRINT_DIR", MACOS_KICAD_FOOTPRINTS);
    }

    if (is_dir(MACOS_KICAD_BIN)) {
        let sep = if (baml.sys.platform() == "windows") {
            ";"
        } else {
            ":"
        };
        let current_path = target.get("PATH") ?? null ?? "";
        let parts = current_path.split(sep).filter((p) -> { p.length() > 0 });
        if (!parts.includes(MACOS_KICAD_BIN)) {
            target.set("PATH", [MACOS_KICAD_BIN, ...parts].join(sep));
        }
    }

    target
}

function find_in_path(binary: string, env_path: string?) -> string? {
    let p = env_path ?? return null;
    let sep = if (baml.sys.platform() == "windows") {
        ";"
    } else {
        ":"
    };
    for (let dir in p.split(sep)) {
        if (!dir) {
            continue;
        }
        let candidate = baml.path.join([dir, binary]);
        if (is_executable_file(candidate)) {
            return candidate;
        }
    }
    null
}

function resolve_kicad_cli(explicit_path: string?, env: map<string, string?>) -> string? {
    let env_path = env.get("PATH") ?? null;
    if (explicit_path != null) {
        if (is_file(explicit_path)) {
            return explicit_path;
        }
        return find_in_path(explicit_path, env_path);
    }
    let found = find_in_path("kicad-cli", env_path);
    if (found != null) {
        return found;
    }
    let mac_candidate = baml.path.join([MACOS_KICAD_BIN, "kicad-cli"]);
    if (is_file(mac_candidate)) {
        mac_candidate
    } else {
        null
    }
}

function read_quoted_atom(text: string, start: int) -> (string, int) {
    let i = start;
    let n = text.length();
    let buf: string[] = [];
    while (i < n) {
        let c = text.at(i) ?? "";
        if (c == "\\") {
            i += 1;
            if (i < n) {
                let esc = text.at(i) ?? "";
                let decoded = match (esc) {
                    "n" => "\n",
                    "r" => "\r",
                    "t" => "\t",
                    _ => esc,
                };
                buf.push(decoded);
                i += 1;
            }
        } else if (c == "\"") {
            i += 1;
            break;
        } else {
            buf.push(c);
            i += 1;
        }
    }
    (buf.join(""), i)
}

function tokenize_sexpr(text: string) -> SExprToken[] {
    let tokens: SExprToken[] = [];
    let i = 0;
    let n = text.length();
    while (i < n) {
        let ch = text.at(i) ?? "";
        if (ch.is_whitespace()) {
            i += 1;
        } else if (ch == "#") {
            while (i < n && text.at(i) != "\n") {
                i += 1;
            }
        } else if (ch == "(") {
            tokens.push(TokenOpen {});
            i += 1;
        } else if (ch == ")") {
            tokens.push(TokenClose {});
            i += 1;
        } else if (ch == "\"") {
            let (let val, let next_i) = read_quoted_atom(text, i + 1);
            tokens.push(TokenAtom { value: val });
            i = next_i;
        } else {
            let j = i;
            while (j < n) {
                let c = text.at(j) ?? "";
                if (c.is_whitespace() || c == "(" || c == ")") {
                    break;
                }
                j += 1;
            }
            tokens.push(TokenAtom {
                value: text.slice(i, j),
            });
            i = j;
        }
    }
    tokens
}

function parse_sexpr(text: string) -> SList throws SExprError {
    let tokens = tokenize_sexpr(text);
    let stack: SExpr[][] = [[]];
    for (let tok in tokens) {
        match (tok) {
            TokenOpen => {
                let new_items: SExpr[] = [];
                stack[stack.length() - 1].push(SList { items: new_items });
                stack.push(new_items);
            },
            TokenClose => {
                if (stack.length() <= 1) {
                    throw SExprError {
                        message: "Unexpected ')' in S-expression",
                    };
                }
                stack.pop();
            },
            let atom: TokenAtom => {
                stack[stack.length() - 1].push(SAtom { value: atom.value });
            },
        }
    }
    if (stack.length() != 1 || stack[0].length() == 0) {
        throw SExprError {
            message: "Malformed S-expression: unclosed '(' or empty input",
        };
    }
    match (stack[0][0]) {
        let root_list: SList => root_list,
        SAtom => throw SExprError {
            message: "Malformed S-expression: expected root list",
        },
    }
}

function list_tag(node: SList) -> string? {
    let first = node.items.at(0) ?? return null;
    match (first) {
        let a: SAtom => a.value,
        SList => null,
    }
}

function second_atom(node: SList) -> string? {
    let second = node.items.at(1) ?? return null;
    match (second) {
        let a: SAtom => a.value,
        SList => null,
    }
}

function find_child(node: SList, tag: string) -> SList? {
    for (let item in node.items.slice(1, node.items.length())) {
        if (item is SList && list_tag(item) == tag) {
            return item;
        }
    }
    null
}

function find_children(node: SList, tag: string) -> SList[] {
    let out: SList[] = [];
    for (let item in node.items.slice(1, node.items.length())) {
        if (item is SList && list_tag(item) == tag) {
            out.push(item);
        }
    }
    out
}

function is_virtual_ref(ref: string) -> bool {
    VIRTUAL_REF_PREFIXES.some((p) -> { ref.starts_with(p) })
}

function strip_leading_slash(s: string) -> string {
    let i = 0;
    while (i < s.length() && s.at(i) == "/") {
        i += 1;
    }
    s.slice(i, s.length())
}

function is_unconnected_net(net_name: string) -> bool {
    let stripped = strip_leading_slash(net_name);
    UNCONNECTED_NET_NAMES.includes(net_name)
        || UNCONNECTED_NET_NAMES.includes(stripped)
        || UNCONNECTED_NET_PREFIXES.some((p) -> { stripped.starts_with(p) })
}

function collect_components(comps_node: SList) -> (map<string, bool>, string[]) {
    let physical_refs: map<string, bool> = {};
    let no_lib_refs: string[] = [];

    for (let comp in find_children(comps_node, "comp")) {
        let ref_node = find_child(comp, "ref");
        let ref = if (ref_node != null) {
            second_atom(ref_node)
        } else {
            null
        };
        if (ref == null || is_virtual_ref(ref)) {
            continue;
        }
        physical_refs.set(ref, true);

        let libsource = find_child(comp, "libsource");
        if (libsource != null) {
            let lib_node = find_child(libsource, "lib");
            let lib_val = if (lib_node != null) {
                second_atom(lib_node)
            } else {
                null
            };
            if (lib_val == "NO_LIB") {
                no_lib_refs.push(ref);
            }
        }
    }

    (physical_refs, no_lib_refs.sort_by_key((s) -> { s }))
}

function collect_net_pins(net_node: SList) -> PinRef[] {
    let seen: map<string, PinRef> = {};
    for (let nd in find_children(net_node, "node")) {
        let ref_node = find_child(nd, "ref");
        let pin_node = find_child(nd, "pin");
        let ref = if (ref_node != null) {
            second_atom(ref_node)
        } else {
            null
        };
        let pin = if (pin_node != null) {
            second_atom(pin_node)
        } else {
            null
        };
        if (ref == null || pin == null || is_virtual_ref(ref)) {
            continue;
        }
        let pr = PinRef { ref: ref, pin: pin };
        seen.set(`${pr}`, pr);
    }
    seen.values().collect().sort()
}

function parse_netlist_connectivity_text(
    text: string,
    label: string = "netlist",
) -> NetlistConnectivity throws SExprError {
    let tree = parse_sexpr(text);
    let comps_node = find_child(tree, "components")
        ?? throw SExprError {
            message: `Missing components or nets section in ${label}`,
        };
    let nets_node = find_child(tree, "nets")
        ?? throw SExprError {
            message: `Missing components or nets section in ${label}`,
        };

    let (let physical_ref_map, let no_lib_refs) = collect_components(comps_node);

    let groups: map<string, string[]> = {};
    let group_pins: map<string, string[]> = {};
    let pin_to_net: map<string, string> = {};

    for (let net_node in find_children(nets_node, "net")) {
        let name_node = find_child(net_node, "name");
        let net_name = (if (name_node != null) {
            second_atom(name_node)
        } else {
            null
        }) ?? "";
        let physical_pins = collect_net_pins(net_node);

        if (is_unconnected_net(net_name)) {
            for (let pr in physical_pins) {
                let key = `${pr}`;
                if (!pin_to_net.has(key)) {
                    pin_to_net.set(key, net_name);
                }
            }
            continue;
        }

        for (let pr in physical_pins) {
            pin_to_net.set(`${pr}`, net_name);
        }

        if (physical_pins.length() >= 2) {
            let pin_labels = physical_pins.map((pr) -> { `${pr}` });
            let group_key = pin_labels.join("\n");
            let net_list = groups.get(group_key) ?? [];
            net_list.push(net_name);
            groups.set(group_key, net_list);
            group_pins.set(group_key, pin_labels);
        }
    }

    NetlistConnectivity {
        physical_refs: physical_ref_map.keys().collect().sort_by_key((s) -> { s }),
        no_lib_refs: no_lib_refs,
        groups: groups,
        group_pins: group_pins,
        pin_to_net: pin_to_net,
    }
}

function to_set(items: string[]) -> map<string, bool> {
    let m: map<string, bool> = {};
    for (let item in items) {
        m.set(item, true);
    }
    m
}

function build_pin_states(pins: string[], pin_to_net: map<string, string>) -> map<string, string> {
    let states: map<string, string> = {};
    for (let pin in pins) {
        states.set(pin, pin_to_net.get(pin) ?? "<unlisted>");
    }
    states
}

function compare_netlist_parity_data(
    skidl_data: NetlistConnectivity,
    sch_data: NetlistConnectivity,
) -> ParitySummary {
    let skidl_set = to_set(skidl_data.physical_refs);
    let sch_set = to_set(sch_data.physical_refs);

    let missing_in_schematic = skidl_data.physical_refs.filter((r) -> { !sch_set.has(r) });
    let extra_in_schematic = sch_data.physical_refs.filter((r) -> { !skidl_set.has(r) });

    let skidl_keys = skidl_data.groups.keys().collect();
    let sch_keys = sch_data.groups.keys().collect();

    let missing_keys = skidl_keys
        .filter((k) -> { !sch_data.groups.has(k) })
        .sort_by_key((k) -> { (skidl_data.group_pins[k] ?? []).join(", ") });
    let extra_keys = sch_keys
        .filter((k) -> { !skidl_data.groups.has(k) })
        .sort_by_key((k) -> { (sch_data.group_pins[k] ?? []).join(", ") });

    let missing_groups = missing_keys.map((k) -> {
        let pins = skidl_data.group_pins[k] ?? [];
        MissingPinGroup {
            skidl_nets: skidl_data.groups[k] ?? [],
            pins: pins,
            schematic_pin_nets: build_pin_states(pins, sch_data.pin_to_net),
        }
    });

    let extra_groups = extra_keys.map((k) -> {
        let pins = sch_data.group_pins[k] ?? [];
        ExtraPinGroup {
            schematic_nets: sch_data.groups[k] ?? [],
            pins: pins,
            skidl_pin_nets: build_pin_states(pins, skidl_data.pin_to_net),
        }
    });

    let passed = skidl_data.no_lib_refs.length() == 0
        && missing_in_schematic.length() == 0
        && extra_in_schematic.length() == 0
        && missing_groups.length() == 0
        && extra_groups.length() == 0;

    ParitySummary {
        passed: passed,
        skidl_component_count: skidl_data.physical_refs.length(),
        schematic_component_count: sch_data.physical_refs.length(),
        skidl_group_count: skidl_keys.length(),
        schematic_group_count: sch_keys.length(),
        no_lib_refs: skidl_data.no_lib_refs,
        missing_in_schematic: missing_in_schematic,
        extra_in_schematic: extra_in_schematic,
        missing_pin_groups: missing_groups,
        extra_pin_groups: extra_groups,
    }
}

function json_string_or(v: baml.json.json, fallback: string) -> string {
    match (v) {
        let s: string => s,
        _ => fallback,
    }
}

function json_bool(v: baml.json.json) -> bool {
    match (v) {
        let b: bool => b,
        let n: int => n != 0,
        _ => false,
    }
}

function classify_erc_json(
    raw_json: string,
    allowed_warnings: string[],
    allow_all_warnings: bool,
) -> ErcSummary throws baml.json.ParseError {
    let report = baml.json.parse(raw_json);
    let kicad_version: string? = match (baml.json.field(report, "kicad_version")) {
        let s: string => s,
        _ => null,
    };

    let errors: ErcViolation[] = [];
    let disallowed_warnings: ErcViolation[] = [];
    let allowed_warning_items: ErcViolation[] = [];
    let excluded_count = 0;

    let sheets: baml.json.json[] = match (baml.json.field(report, "sheets")) {
        let xs: baml.json.json[] => xs,
        _ => [],
    };
    for (let sheet in sheets) {
        let sheet_path = json_string_or(baml.json.field(sheet, "path"), "/");
        let violations: baml.json.json[] = match (baml.json.field(sheet, "violations")) {
            let xs: baml.json.json[] => xs,
            _ => [],
        };
        for (let v in violations) {
            if (json_bool(baml.json.field(v, "excluded"))) {
                excluded_count += 1;
                continue;
            }
            let v_type = json_string_or(baml.json.field(v, "type"), "unknown");
            let severity = json_string_or(baml.json.field(v, "severity"), "unknown");
            let description = json_string_or(baml.json.field(v, "description"), "");
            let item = ErcViolation {
                sheet: sheet_path,
                violation_type: v_type,
                severity: severity,
                description: description,
            };
            if (severity == "error") {
                errors.push(item);
            } else if (
                severity == "warning" && (allow_all_warnings || allowed_warnings.includes(v_type))
            ) {
                allowed_warning_items.push(item);
            } else {
                disallowed_warnings.push(item);
            }
        }
    }

    ErcSummary {
        passed: errors.length() == 0 && disallowed_warnings.length() == 0,
        kicad_version: kicad_version,
        error_count: errors.length(),
        disallowed_warning_count: disallowed_warnings.length(),
        allowed_warning_count: allowed_warning_items.length(),
        excluded_count: excluded_count,
        errors: errors,
        disallowed_warnings: disallowed_warnings,
        allowed_warnings: allowed_warning_items,
    }
}

function make_temp_dir(prefix: string) -> string throws baml.errors.Io {
    let dir =
        `/tmp/${prefix}-${baml.sys.pid()}-${baml.time.Instant.now().to_timestamp_nanoseconds()}`;
    baml.fs.mkdir(dir, baml.fs.MkdirOptions { recursive: true });
    dir
}

function ensure_parent_dir(path: string) -> void throws baml.errors.Io {
    let parent = baml.path.parent(path);
    if (parent != null && parent != "") {
        baml.fs.mkdir(parent, baml.fs.MkdirOptions { recursive: true });
    }
}

function run_erc(
    runner: CommandRunner,
    schematic: string,
    kicad_cli: string,
    env: map<string, string?>,
    allowed_warnings: string[],
    allow_all_warnings: bool,
    erc_output: string? = null,
) -> ErcSummary
    throws CommandError | baml.errors.Io | baml.errors.ParseError | baml.json.ParseError
{
    let tmpdir = if (erc_output == null) {
        make_temp_dir("verify-schematic-erc")
    } else {
        ""
    };
    defer {
        if (tmpdir) {
            baml.fs.remove_dir_all(tmpdir) catch (_) {
                baml.errors.Io => null,
            };
        }
    }

    let out_path = erc_output ?? baml.path.join([tmpdir, "erc.json"]);
    ensure_parent_dir(out_path);

    let proc = runner.run(
        kicad_cli,
        [
            "sch",
            "erc",
            "--severity-all",
            "--format",
            "json",
            "--output",
            out_path,
            schematic,
        ],
        env,
    );
    if (proc.exit_code != 0 || !is_file(out_path)) {
        throw CommandError {
            message: `kicad-cli sch erc failed (exit ${proc.exit_code}): ${proc.stderr.trim()}`,
        };
    }

    classify_erc_json(baml.fs.read(out_path), allowed_warnings, allow_all_warnings)
}

function export_schematic_netlist(
    runner: CommandRunner,
    schematic: string,
    kicad_cli: string,
    env: map<string, string?>,
    out_path: string,
) -> void throws CommandError | baml.errors.Io {
    ensure_parent_dir(out_path);
    let proc = runner.run(
        kicad_cli,
        [
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadsexpr",
            "--output",
            out_path,
            schematic,
        ],
        env,
    );
    if (proc.exit_code != 0 || !is_file(out_path)) {
        throw CommandError {
            message: `kicad-cli sch export netlist failed (exit ${proc.exit_code}): ${proc.stderr.trim()}`,
        };
    }
}

function format_pin_states(states: map<string, string>) -> string {
    states
        .entries()
        .collect()
        .map((e) -> {
            let (let p, let n) = e;
            `${p}=${n}`
        })
        .join(", ")
}

function format_parity_lines(parity: ParitySummary) -> string[] {
    let lines: string[] = [
        `Netlist Parity: ${parity.skidl_component_count} SKiDL / ${parity.schematic_component_count} Eeschema components, ${parity.skidl_group_count} SKiDL / ${parity.schematic_group_count} Eeschema pin groups`,
    ];
    if (parity.no_lib_refs.length() > 0) {
        lines.push(
            `  [PARITY FAIL] SKiDL .net contains NO_LIB fallback for: ${parity.no_lib_refs.join(", ")}`,
        );
    }
    if (parity.missing_in_schematic.length() > 0) {
        lines.push(
            `  [PARITY FAIL] Components missing in schematic: ${parity.missing_in_schematic.join(", ")}`,
        );
    }
    if (parity.extra_in_schematic.length() > 0) {
        lines.push(
            `  [PARITY FAIL] Unexpected components in schematic: ${parity.extra_in_schematic.join(", ")}`,
        );
    }
    for (let mg in parity.missing_pin_groups) {
        let nets = mg.skidl_nets.join(", ");
        let pins = mg.pins.join(", ");
        let states = format_pin_states(mg.schematic_pin_nets);
        lines.push(
            `  [PARITY FAIL] Missing pin group from SKiDL net [${nets}] (${pins}) -> schematic sees: ${states}`,
        );
    }
    for (let eg in parity.extra_pin_groups) {
        let nets = eg.schematic_nets.join(", ");
        let pins = eg.pins.join(", ");
        let states = format_pin_states(eg.skidl_pin_nets);
        lines.push(
            `  [PARITY FAIL] Extra pin group in schematic net [${nets}] (${pins}) -> SKiDL sees: ${states}`,
        );
    }
    lines
}

function format_human_report(summary: VerificationSummary) -> string {
    let erc = summary.erc;
    let lines: string[] = [
        `Schematic: ${summary.schematic}`,
        `ERC: ${erc.error_count} error(s), ${erc.disallowed_warning_count} disallowed warning(s), ${erc.allowed_warning_count} allowed warning(s), ${erc.excluded_count} excluded`,
    ];
    for (let err in erc.errors) {
        lines.push(
            `  [ERROR] ${err.sheet} ${err.violation_type}: ${err.description}`,
        );
    }
    for (let warn in erc.disallowed_warnings) {
        lines.push(
            `  [WARN]  ${warn.sheet} ${warn.violation_type}: ${warn.description}`,
        );
    }

    let parity = summary.parity;
    if (parity != null) {
        for (let line in format_parity_lines(parity)) {
            lines.push(line);
        }
    }

    let verdict = if (summary.passed) { "PASS" } else { "FAIL" };
    lines.push(`RESULT: ${verdict}`);
    lines.join("\n")
}

function verify_schematic_files(
    runner: CommandRunner,
    opts: CliOptions,
    kicad_cli: string,
    env: map<string, string?>,
) -> VerificationSummary
    throws CommandError
        | SExprError
        | baml.errors.Io
        | baml.errors.ParseError
        | baml.json.ParseError
{
    let allowed_warnings = if (opts.strict_warnings) {
        []
    } else {
        opts.allow_warnings ?? [DEFAULT_ALLOWED_WARNING]
    };

    let erc_summary = run_erc(
        runner,
        opts.schematic,
        kicad_cli,
        env,
        allowed_warnings,
        opts.allow_all_warnings,
        erc_output = opts.erc_output,
    );

    let parity_summary: ParitySummary? = null;
    let netlist_path = opts.netlist;
    let sch_net_out = opts.sch_net_output;
    if (netlist_path != null) {
        let tmpdir = if (sch_net_out == null) {
            make_temp_dir("verify-schematic-net")
        } else {
            ""
        };
        defer {
            if (tmpdir) {
                baml.fs.remove_dir_all(tmpdir) catch (_) {
                    baml.errors.Io => null,
                };
            }
        }
        let exported_path = sch_net_out ?? baml.path.join([tmpdir, "eeschema_export.net"]);
        export_schematic_netlist(runner, opts.schematic, kicad_cli, env, exported_path);
        let skidl_data =
            parse_netlist_connectivity_text(baml.fs.read(netlist_path), label = netlist_path);
        let sch_data =
            parse_netlist_connectivity_text(baml.fs.read(exported_path), label = exported_path);
        parity_summary = compare_netlist_parity_data(skidl_data, sch_data);
    } else if (sch_net_out != null) {
        export_schematic_netlist(runner, opts.schematic, kicad_cli, env, sch_net_out);
    }

    let overall_passed = erc_summary.passed && (parity_summary == null || parity_summary.passed);
    VerificationSummary {
        passed: overall_passed,
        schematic: opts.schematic,
        netlist: opts.netlist,
        erc: erc_summary,
        parity: parity_summary,
    }
}

function cli_usage() -> string {
    `
        Verify a KiCad 10 .kicad_sch via ERC and SKiDL .net parity.

        Usage:
          baml run --project-dir .agents/skills/skidl/scripts/verify_schematic -- [OPTIONS] <SCHEMATIC>

        Options:
          --netlist PATH         Optional reference SKiDL .net file for pin-group parity check
          --kicad-cli PATH       Explicit path to kicad-cli (default: auto-detect)
          --allow-warning TYPE   ERC warning type to allow without failing (repeatable; default: lib_symbol_mismatch)
          --strict-warnings      Fail on all ERC warnings including lib_symbol_mismatch
          --allow-all-warnings   Only fail ERC on errors, allowing all warning types
          --erc-output PATH      Optional path to save raw kicad-cli ERC JSON output
          --sch-net-output PATH  Optional path to save exported Eeschema .net file
          --json                 Emit machine-readable JSON summary to stdout
          -h, --help             Show this help message
    `
}

function split_option_arg(arg: string) -> (string, string?) {
    if (arg.starts_with("-") && arg != "--") {
        let eq = arg.index_of("=");
        if (eq != null) {
            return (arg.slice(0, eq), arg.slice(eq + 1, arg.length()));
        }
    }
    (arg, null)
}

function reject_unexpected_value(flag: string, inline_val: string?) -> void
    throws baml.errors.InvalidArgument
{
    if (inline_val != null) {
        throw baml.errors.InvalidArgument {
            message: `option ${flag} does not take a value`,
        };
    }
}

function resolve_value_flag(flag: string, inline_val: string?, next_val: string?) -> (string, int)
    throws baml.errors.InvalidArgument
{
    if (inline_val != null) {
        if (!inline_val) {
            throw baml.errors.InvalidArgument {
                message: `missing value for ${flag}`,
            };
        }
        return (inline_val, 0);
    }
    let val = next_val
        ?? throw baml.errors.InvalidArgument {
            message: `missing value for ${flag}`,
        };
    (val, 1)
}

function parse_cli_args(args: string[]) -> CliAction throws baml.errors.InvalidArgument {
    let positionals: string[] = [];
    let netlist: string? = null;
    let kicad_cli: string? = null;
    let allow_warnings: string[]? = null;
    let strict_warnings = false;
    let allow_all_warnings = false;
    let erc_output: string? = null;
    let sch_net_output: string? = null;
    let json_output = false;

    let i = 0;
    let positional_only = false;
    while (i < args.length()) {
        let arg = args.at(i) ?? "";
        if (positional_only) {
            positionals.push(arg);
            i += 1;
            continue;
        }
        if (arg == "--") {
            positional_only = true;
            i += 1;
            continue;
        }
        let (let flag, let inline_val) = split_option_arg(arg);
        match (flag) {
            "-h" | "--help" => {
                reject_unexpected_value(flag, inline_val);
                return ShowHelp {};
            },
            "--strict-warnings" => {
                reject_unexpected_value(flag, inline_val);
                strict_warnings = true;
            },
            "--allow-all-warnings" => {
                reject_unexpected_value(flag, inline_val);
                allow_all_warnings = true;
            },
            "--json" => {
                reject_unexpected_value(flag, inline_val);
                json_output = true;
            },
            "--netlist" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                netlist = val;
                i += extra;
            },
            "--kicad-cli" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                kicad_cli = val;
                i += extra;
            },
            "--allow-warning" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                let list = allow_warnings ?? [];
                list.push(val);
                allow_warnings = list;
                i += extra;
            },
            "--erc-output" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                erc_output = val;
                i += extra;
            },
            "--sch-net-output" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                sch_net_output = val;
                i += extra;
            },
            _ => {
                if (arg.starts_with("-")) {
                    throw baml.errors.InvalidArgument {
                        message: `unknown option: ${arg}`,
                    };
                }
                positionals.push(arg);
            },
        }
        i += 1;
    }

    if (positionals.length() != 1) {
        throw baml.errors.InvalidArgument {
            message: `expected <schematic> path, got ${positionals.length()} positional argument(s)`,
        };
    }

    CliOptions {
        schematic: positionals[0],
        netlist: netlist,
        kicad_cli: kicad_cli,
        allow_warnings: allow_warnings,
        strict_warnings: strict_warnings,
        allow_all_warnings: allow_all_warnings,
        erc_output: erc_output,
        sch_net_output: sch_net_output,
        json_output: json_output,
    }
}

function strip_program_args(argv: string[]) -> string[] {
    let exe = (argv.at(0) ?? "").to_lower_case();
    if ((exe.ends_with("baml-cli") || exe.ends_with("baml-cli.exe")) && argv.length() >= 2) {
        argv.slice(2, argv.length())
    } else if (argv.length() > 0) {
        argv.slice(1, argv.length())
    } else {
        []
    }
}

function main() -> void throws baml.json.SerializationError {
    let user_args = strip_program_args(baml.sys.argv());
    let action = parse_cli_args(user_args) catch (e) {
        baml.errors.InvalidArgument => {
            baml.io.eprintln(`error: ${e.message}`);
            baml.io.eprintln(cli_usage());
            baml.sys.exit(2)
        },
    };

    match (action) {
        ShowHelp => {
            baml.io.println(cli_usage());
        },
        let opts: CliOptions => {
            if (!is_file(opts.schematic)) {
                baml.io.eprintln(`[error] Schematic not found: ${opts.schematic}`);
                baml.sys.exit(2)
            }
            let netlist_path = opts.netlist;
            if (netlist_path != null && !is_file(netlist_path)) {
                baml.io.eprintln(`[error] Reference netlist not found: ${netlist_path}`);
                baml.sys.exit(2)
            }

            let env = configure_kicad_env();
            let kicad_cli = match (resolve_kicad_cli(opts.kicad_cli, env)) {
                let p: string => p,
                null => {
                    baml.io.eprintln(
                        `[error] kicad-cli not found on PATH or at ${MACOS_KICAD_BIN}/kicad-cli`,
                    );
                    baml.sys.exit(2)
                },
            };

            let summary = verify_schematic_files(
                LiveCommandRunner {},
                opts,
                kicad_cli,
                env,
            ) catch (e) {
                CommandError => {
                    baml.io.eprintln(`[error] ${e.to_string()}`);
                    baml.sys.exit(2)
                },
                SExprError => {
                    baml.io.eprintln(`[error] ${e.to_string()}`);
                    baml.sys.exit(2)
                },
                baml.errors.Io => {
                    baml.io.eprintln(`[error] ${e.message}`);
                    baml.sys.exit(2)
                },
                baml.errors.ParseError => {
                    baml.io.eprintln(`[error] ${e.message}`);
                    baml.sys.exit(2)
                },
                baml.json.ParseError => {
                    baml.io.eprintln(`[error] ${e.message}`);
                    baml.sys.exit(2)
                },
            };

            if (opts.json_output) {
                baml.io.println(baml.json.stringify(summary, indent = 2));
            } else {
                baml.io.println(format_human_report(summary));
            }
            if (!summary.passed) {
                baml.sys.exit(1);
            }
        },
    }
}
