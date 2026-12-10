const KNOWN_IC_PINS: map<string, int> = {
    "TL072": 8,
    "TL082": 8,
    "NE5532": 8,
    "LM358": 8,
    "LM393": 8,
    "NJM4556": 8,
    "NE555": 8,
    "TL074": 14,
    "TL084": 14,
    "LM324": 14,
    "CD40106": 14,
    "CD4011": 14,
    "CD4069": 14,
    "CD4013": 14,
    "LM13700": 16,
    "CD4049": 16,
    "CD4051": 16,
};

class BomEntry {
    value: string,
    category: string,
    notes: string,
}

class VerifyCircuitResult {
    error_count: int,
    summary_line: string,
    errors: string[],
    bom_count: int,
    net_count: int,
    pin_count: int,
}

class ReadmeCheckResult {
    error_count: int,
    lines: string[],
}

class CliOptions {
    files: string[],
    readme: string?,
}

class ShowHelp {}

type CliAction = ShowHelp | CliOptions;

function compile_regex(pattern: string) -> baml.regex.Regex {
    baml.regex.new(pattern) catch (e) {
        baml.regex.Error => baml.sys.panic(`invalid static regex '${pattern}': ${e.message}`),
    }
}

function strip_md(cell: string) -> string {
    let s = cell.trim();
    let start = 0;
    let end = s.length();
    while (start < end && s.at(start) == "`") {
        start += 1;
    }
    while (end > start && s.at(end - 1) == "`") {
        end -= 1;
    }
    s.slice(start, end).trim()
}

function split_md_row(line: string) -> string[] {
    let s = line.trim();
    if (s.starts_with("|")) {
        s = s.slice(1, s.length());
    }
    if (s.ends_with("|")) {
        s = s.slice(0, s.length() - 1);
    }
    s.split("|").map((c) -> { c.trim() })
}

function split_lines(text: string) -> string[] {
    text.split("\n").map((l) -> {
        if (l.ends_with("\r")) {
            l.slice(0, l.length() - 1)
        } else {
            l
        }
    })
}

function is_table_separator(line: string) -> bool {
    // Matches Markdown pipe-table separator rows such as "| --- | :---: |".
    compile_regex("^\\|[-| :]+$").has_match(line.trim())
}

function collect_pipe_rows(lines: string[], start_idx: int) -> string[] {
    let rows: string[] = [];
    let i = start_idx;
    while (i < lines.length()) {
        let trimmed = lines[i].trim();
        if (!trimmed.starts_with("|")) {
            break;
        }
        rows.push(trimmed);
        i += 1;
    }
    rows
}

function extract_bom_rows(text: string) -> string[]? {
    let lines = split_lines(text);
    let bom_re = compile_regex("^## Bill of Materials \\(BOM\\)\\s*$");
    let heading_idx: int? = null;
    let idx = 0;
    for (let line in lines) {
        if (bom_re.has_match(line.trim())) {
            heading_idx = idx;
            break;
        }
        idx += 1;
    }
    let start = heading_idx ?? return null;

    let i = start + 1;
    while (i + 1 < lines.length()) {
        let line = lines[i].trim();
        if (line.starts_with("## ")) {
            return null;
        }
        if (line.starts_with("|") && is_table_separator(lines[i + 1])) {
            return collect_pipe_rows(lines, i + 2);
        }
        i += 1;
    }
    null
}

function extract_netlist_rows(text: string) -> string[]? {
    let lines = split_lines(text);
    let sec_re = compile_regex("^## Pin-to-Pin Netlist\\b");
    let hdr_re = compile_regex(
        "^\\|\\s*Net\\s*\\|\\s*Connected Pins\\s*\\|\\s*Description\\s*\\|\\s*$",
    );

    let sec_idx: int? = null;
    let idx = 0;
    for (let line in lines) {
        if (sec_re.has_match(line.trim())) {
            sec_idx = idx;
            break;
        }
        idx += 1;
    }
    let start = sec_idx ?? return null;

    let i = start + 1;
    while (i + 1 < lines.length()) {
        if (hdr_re.has_match(lines[i].trim()) && is_table_separator(lines[i + 1])) {
            return collect_pipe_rows(lines, i + 2);
        }
        i += 1;
    }
    null
}

function is_word_char(ch: string) -> bool {
    ch.is_ascii_alphanumeric() || ch == "_"
}

function extract_grid_pin_count(val_cat: string) -> int? {
    // Matches grid headers like "2x5" or "1×16" while skipping physical dimensions like "6x10mm".
    let grid_re = compile_regex("(?i)(\\d+)\\s*[x×]\\s*(\\d+)");
    for (let m in grid_re.match_all(val_cat)) {
        if (m.start > 0 && (val_cat.at(m.start - 1) ?? "").is_ascii_numeric()) {
            continue;
        }
        if (m.end < val_cat.length() && (val_cat.at(m.end) ?? "").is_ascii_numeric()) {
            continue;
        }
        let after = val_cat
            .slice(m.end, val_cat.length())
            .trim_start()
            .to_lower_case();
        if (after.starts_with("mm") || after.starts_with("cm")) {
            let next_ch = after.at(2) ?? "";
            if (!next_ch || !is_word_char(next_ch)) {
                continue;
            }
        }
        let rows_str = m.groups.at(1)?.text ?? "";
        let cols_str = m.groups.at(2)?.text ?? "";
        let rows = int.parse(rows_str) catch (e) {
            baml.errors.ParseError => continue,
        };
        let cols = int.parse(cols_str) catch (e) {
            baml.errors.ParseError => continue,
        };
        return rows * cols;
    }
    null
}

function extract_pin_count(val_cat: string) -> int? {
    // Matches explicit pin counts such as "6-pin" or "10 pin".
    let re = compile_regex("(?i)(\\d+)\\s*-?\\s*pin");
    let m = re.match_once(val_cat) ?? return null;
    let raw = m.groups.at(1)?.text ?? return null;
    int.parse(raw) catch (e) {
        baml.errors.ParseError => null,
    }
}

function sorted_unique(items: string[]) -> string[] {
    let seen: map<string, bool> = {};
    for (let item in items) {
        seen.set(item, true);
    }
    seen.keys().collect().sort_by_key((s) -> { s })
}

function numbered_pins(count: int) -> string[] {
    let out: string[] = [];
    let i = 1;
    while (i <= count) {
        out.push(`${i}`);
        i += 1;
    }
    sorted_unique(out)
}

function infer_ic_pins(val: string, val_cat: string) -> string[]? {
    let val_lower = val.to_lower_case();
    for (let entry in KNOWN_IC_PINS.entries().collect()) {
        let (let prefix, let count) = entry;
        if (val_lower.includes(prefix.to_lower_case())) {
            return numbered_pins(count);
        }
    }
    let pin_cnt = extract_pin_count(val_cat);
    if (pin_cnt != null) {
        return numbered_pins(pin_cnt);
    }
    null
}

function infer_jack_pins(cat: string, val_cat: string) -> string[] {
    let grid_cnt = extract_grid_pin_count(val_cat);
    if (grid_cnt != null) {
        return numbered_pins(grid_cnt);
    }
    let pin_cnt = extract_pin_count(val_cat);
    if (pin_cnt != null) {
        return numbered_pins(pin_cnt);
    }
    if (compile_regex("(?i)\\bTRS\\b|\\bStereo\\b").has_match(cat)) {
        return sorted_unique(["T", "R", "S"]);
    }
    if (compile_regex("(?i)\\bUnswitched\\b").has_match(cat)) {
        return sorted_unique(["T", "S"]);
    }
    sorted_unique(["T", "S", "SW"])
}

function infer_expected_pins(ref: string, val: string, cat: string, notes: string) -> string[]? {
    let unused_notes = notes;
    let val_cat = `${val} ${cat}`;

    if (compile_regex("^(?:RV|VR)\\d+$").has_match(ref)) {
        return sorted_unique(["CCW", "W", "CW"]);
    }
    if (compile_regex("^R\\d+$").has_match(ref)) {
        if (compile_regex("(?i)potentiometer|trimmer").has_match(cat)) {
            return sorted_unique(["CCW", "W", "CW"]);
        }
        return sorted_unique(["1", "2"]);
    }
    if (compile_regex("^C\\d+$").has_match(ref)) {
        let polarized = compile_regex("(?i)electrolytic|polarized|tantalum").has_match(cat);
        let non_pol = compile_regex("(?i)\\b(?:non[- ]?polarized|bipolar)\\b").has_match(cat);
        if (polarized && !non_pol) {
            return sorted_unique(["+", "-"]);
        }
        return sorted_unique(["1", "2"]);
    }
    if (compile_regex("^(?:L|FB|F)\\d+$").has_match(ref)) {
        return sorted_unique(["1", "2"]);
    }
    if (compile_regex("^(?:VD|D|LED)\\d+$").has_match(ref)) {
        return sorted_unique(["A", "K"]);
    }
    if (compile_regex("^(?:VT|Q)\\d+$").has_match(ref)) {
        if (compile_regex("(?i)mosfet|jfet|\\bfet\\b").has_match(cat)) {
            return sorted_unique(["G", "D", "S"]);
        }
        return sorted_unique(["B", "C", "E"]);
    }
    if (compile_regex("^SW\\d+$").has_match(ref)) {
        if (compile_regex("(?i)\\bDPDT\\b").has_match(val_cat)) {
            return numbered_pins(6);
        }
        if (compile_regex("(?i)\\bSPST\\b").has_match(val_cat)) {
            return sorted_unique(["1", "2"]);
        }
        return sorted_unique(["1", "2", "3"]);
    }
    if (compile_regex("^(?:TP|X|MH)\\d+$").has_match(ref)) {
        return ["1"];
    }
    if (compile_regex("^(?:DA|DD|U|IC)\\d+$").has_match(ref)) {
        return infer_ic_pins(val, val_cat);
    }
    if (compile_regex("^(?:XS|J)\\d+$").has_match(ref)) {
        return infer_jack_pins(cat, val_cat);
    }
    if (compile_regex("^(?:XP|P|H|CON)\\d+$").has_match(ref)) {
        let grid_cnt = extract_grid_pin_count(val_cat);
        if (grid_cnt != null) {
            return numbered_pins(grid_cnt);
        }
        let pin_cnt = extract_pin_count(val_cat);
        if (pin_cnt != null) {
            return numbered_pins(pin_cnt);
        }
        return null;
    }
    null
}

function report_designator_gaps(bom_refs: string[]) -> string[] {
    let by_prefix: map<string, int[]> = {};
    // Splits a reference designator like "R12" into prefix "R" and index "12".
    let re = compile_regex("^([A-Z]+)(\\d+)$");
    for (let ref in bom_refs) {
        let m = re.match_once(ref);
        if (m != null) {
            let prefix = m.groups.at(1)?.text ?? "";
            let num_str = m.groups.at(2)?.text ?? "0";
            let num = int.parse(num_str) catch (e) {
                baml.errors.ParseError => continue,
            };
            let list = by_prefix.get(prefix) ?? [];
            list.push(num);
            by_prefix.set(prefix, list);
        }
    }

    let notes: string[] = [];
    let prefixes = by_prefix.keys().collect().sort_by_key((p) -> { p });
    for (let prefix in prefixes) {
        let nums = by_prefix[prefix];
        let present: map<int, bool> = {};
        let hi = 0;
        for (let n in nums) {
            present.set(n, true);
            if (n > hi) {
                hi = n;
            }
        }
        let missing: string[] = [];
        let k = 1;
        while (k <= hi) {
            if (!present.has(k)) {
                missing.push(`${k}`);
            }
            k += 1;
        }
        if (missing.length() > 0) {
            notes.push(`${prefix}: skipped [${missing.join(", ")}]`);
        }
    }
    notes
}

function format_quoted_list(items: string[]) -> string {
    let quoted = items.map((s) -> { `'${s}'` });
    `[${quoted.join(", ")}]`
}

function check_bom_netlist_parity(
    bom: map<string, BomEntry>,
    ref_pins: map<string, map<string, bool>>,
    pin_to_net: map<string, string>,
    errors: string[],
) -> void {
    let bom_refs = bom.keys().collect().sort_by_key((s) -> { s });
    let net_refs = ref_pins.keys().collect().sort_by_key((s) -> { s });

    let missing_in_net = bom_refs.filter((r) -> { !ref_pins.has(r) });
    let extra_in_net = net_refs.filter((r) -> { !bom.has(r) });
    if (missing_in_net.length() > 0) {
        errors.push(
            `BOM refs missing from netlist: ${format_quoted_list(missing_in_net)}`,
        );
    }
    if (extra_in_net.length() > 0) {
        errors.push(
            `Netlist refs missing from BOM: ${format_quoted_list(extra_in_net)}`,
        );
    }

    let two_pin_re = compile_regex("^(?:R|C|L|FB|F|VD|D|LED)\\d+$");
    let pot_re = compile_regex("(?i)potentiometer|trimmer");
    for (let ref in bom_refs) {
        let entry = bom[ref];
        let actual_map = ref_pins.get(ref);
        let actual = if (actual_map != null) {
            actual_map.keys().collect().sort_by_key((s) -> { s })
        } else {
            []
        };
        let expected = infer_expected_pins(ref, entry.value, entry.category, entry.notes);
        if (expected == null) {
            errors.push(
                `Cannot infer pin set for ${ref} (${entry.value} / ${entry.category})`,
            );
        } else if (actual != expected) {
            errors.push(
                `Pin mismatch on ${ref} (${entry.value}): expected ${format_quoted_list(expected)}, got ${format_quoted_list(actual)}`,
            );
        }

        if (
            two_pin_re.has_match(ref) && !pot_re.has_match(entry.category) && actual.length() == 2
        ) {
            let n1 = pin_to_net.get(`${ref}.${actual[0]}`);
            let n2 = pin_to_net.get(`${ref}.${actual[1]}`);
            if (n1 != null && n1 == n2 && n1 != "NC") {
                errors.push(`Shorted 2-pin component ${ref} on net '${n1}'`);
            }
        }
    }
}

function verify_circuit_text(text: string, label: string) -> VerifyCircuitResult {
    let bom_rows = extract_bom_rows(text);
    if (bom_rows == null) {
        return VerifyCircuitResult {
            error_count: 1,
            summary_line: `${label}: ERROR - Could not locate '## Bill of Materials (BOM)' table`,
            errors: [],
            bom_count: 0,
            net_count: 0,
            pin_count: 0,
        };
    }

    let errors: string[] = [];
    let bom: map<string, BomEntry> = {};
    for (let raw_line in bom_rows) {
        let cols = split_md_row(raw_line);
        if (cols.length() < 5) {
            errors.push(`Malformed BOM row (<5 cols): ${raw_line}`);
            continue;
        }
        let ref = strip_md(cols[0]);
        let val = strip_md(cols[1]);
        let cat = cols[2].trim();
        let notes = cols[4].trim();
        if (bom.has(ref)) {
            errors.push(`Duplicate BOM ref: ${ref}`);
        }
        bom.set(ref, BomEntry {
            value: val,
            category: cat,
            notes: notes,
        });
    }

    let net_rows = extract_netlist_rows(text);
    if (net_rows == null) {
        return VerifyCircuitResult {
            error_count: 1,
            summary_line: `${label}: ERROR - Could not locate '## Pin-to-Pin Netlist' table`,
            errors: [],
            bom_count: bom.length(),
            net_count: 0,
            pin_count: 0,
        };
    }

    let nets: map<string, string[]> = {};
    let pin_to_net: map<string, string> = {};
    for (let raw_line in net_rows) {
        let cols = split_md_row(raw_line);
        if (cols.length() < 2) {
            errors.push(`Malformed netlist row: ${raw_line}`);
            continue;
        }
        let net = strip_md(cols[0]);
        if (nets.has(net)) {
            errors.push(`Duplicate net '${net}'`);
        }
        let pins = cols[1]
            .split(",")
            .map((p) -> { strip_md(p) })
            .filter((p) -> { p.length() > 0 });
        if (net != "NC" && pins.length() < 2) {
            errors.push(
                `Orphan net '${net}' has <2 pins: ${format_quoted_list(pins)}`,
            );
        }
        nets.set(net, pins);
        for (let p in pins) {
            let existing = pin_to_net.get(p);
            if (existing != null) {
                errors.push(`Duplicate pin '${p}' on nets '${existing}' and '${net}'`);
            }
            pin_to_net.set(p, net);
        }
    }

    let ref_pins: map<string, map<string, bool>> = {};
    for (let p in pin_to_net.keys().collect()) {
        let dot = p.index_of(".");
        if (dot == null) {
            errors.push(`Malformed pin token '${p}' (expected Ref.Pin)`);
            continue;
        }
        let ref = p.slice(0, dot);
        let pin = p.slice(dot + 1, p.length());
        let pin_set = ref_pins.get(ref) ?? {};
        pin_set.set(pin, true);
        ref_pins.set(ref, pin_set);
    }

    check_bom_netlist_parity(bom, ref_pins, pin_to_net, errors);

    let gaps = report_designator_gaps(bom.keys().collect());
    let gap_str = if (gaps.length() > 0) {
        ` | Designator gaps: ${gaps.join("; ")}`
    } else {
        ""
    };
    let summary_line = `${label}: BOM=${bom.length()} components, Nets=${nets.length()}, Pins=${pin_to_net.length()}, Errors=${errors.length()}${gap_str}`;

    VerifyCircuitResult {
        error_count: errors.length(),
        summary_line: summary_line,
        errors: errors,
        bom_count: bom.length(),
        net_count: nets.length(),
        pin_count: pin_to_net.length(),
    }
}

function hex_nibble(ch: string) -> int? {
    let lower = ch.to_lower_case();
    let idx = "0123456789abcdef".index_of(lower);
    idx
}

function url_decode(encoded: string) -> string {
    let raw_bytes = encoded.to_utf8().to_array();
    let out_bytes: int[] = [];
    let i = 0;
    while (i < raw_bytes.length()) {
        if (raw_bytes[i] == 0x25 && i + 2 < raw_bytes.length()) {
            let h1 = string.from_code_points([raw_bytes[i + 1]]) catch (e) {
                baml.errors.InvalidArgument => "",
            };
            let h2 = string.from_code_points([raw_bytes[i + 2]]) catch (e) {
                baml.errors.InvalidArgument => "",
            };
            let hi = if (h1.length() == 1) {
                hex_nibble(h1)
            } else {
                null
            };
            let lo = if (h2.length() == 1) {
                hex_nibble(h2)
            } else {
                null
            };
            if (hi != null && lo != null) {
                out_bytes.push((hi << 4) | lo);
                i += 3;
                continue;
            }
        }
        out_bytes.push(raw_bytes[i]);
        i += 1;
    }
    let arr = uint8array.from_array(out_bytes) catch (e) {
        baml.errors.InvalidArgument => return encoded,
    };
    string.from_utf8(arr) catch (e) {
        baml.errors.InvalidArgument => arr.to_string(),
    }
}

function verify_readme_links(text: string, readme_path: string) -> ReadmeCheckResult
    throws baml.errors.Io
{
    let base = baml.path.parent(baml.path.absolute(readme_path)) ?? baml.sys.current_dir();
    // Matches Markdown link targets inside "[label](target)" or "[label](target 'title')".
    let link_re = compile_regex("\\]\\(([^)\\s]+)(?:\\s+[\"'][^\"']*[\"'])?\\)");
    let lines: string[] = [];
    let errors = 0;

    for (let m in link_re.match_all(text)) {
        let raw_target = m.groups.at(1)?.text ?? "";
        if (
            raw_target.starts_with("http://")
                || raw_target.starts_with("https://")
                || raw_target.starts_with("mailto:")
        ) {
            continue;
        }
        let hash_idx = raw_target.index_of("#");
        let path_part = if (hash_idx != null) {
            raw_target.slice(0, hash_idx)
        } else {
            raw_target
        };
        let lower_part = path_part.to_lower_case();
        if (!lower_part.ends_with(".pdf") && !lower_part.ends_with(".md")) {
            continue;
        }
        let decoded = url_decode(path_part);
        let target = baml.path.absolute(baml.path.join([base, decoded]));
        if (!baml.fs.exists(target)) {
            lines.push(
                `${readme_path}: ERROR - Broken link '${raw_target}' -> ${target}`,
            );
            errors += 1;
        }
    }

    if (errors == 0) {
        lines.push(
            `${readme_path}: All local PDF/Markdown links verified (0 errors)`,
        );
    }
    ReadmeCheckResult {
        error_count: errors,
        lines: lines,
    }
}

function cli_usage() -> string {
    `
        Verify BOM-to-netlist parity, pin completeness, and README links for circuit Markdown specs.

        Usage:
          baml run --project-dir .agents/skills/describe-schematic-pdf/scripts/verify_circuit_md -- [OPTIONS] <FILES...>

        Options:
          --readme PATH   Optional README.md to verify local .pdf/.md links
          -h, --help      Show this help message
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
    let files: string[] = [];
    let readme: string? = null;
    let i = 0;
    let positional_only = false;

    while (i < args.length()) {
        let arg = args.at(i) ?? "";
        if (positional_only) {
            files.push(arg);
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
            "--readme" => {
                let (let val, let extra) = resolve_value_flag(flag, inline_val, args.at(i + 1));
                readme = val;
                i += extra;
            },
            _ => {
                if (arg.starts_with("-")) {
                    throw baml.errors.InvalidArgument {
                        message: `unknown option: ${arg}`,
                    };
                }
                files.push(arg);
            },
        }
        i += 1;
    }

    if (files.length() == 0) {
        throw baml.errors.InvalidArgument {
            message: "expected at least one circuit description Markdown file",
        };
    }

    CliOptions {
        files: files,
        readme: readme,
    }
}

function is_file(path: string) -> bool {
    let meta = baml.fs.metadata(path) catch (e) {
        baml.errors.Io => return false,
    };
    meta.is_file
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

function run_verify_cli(opts: CliOptions) -> int throws baml.errors.Io | baml.errors.ParseError {
    let total_errors = 0;
    for (let f in opts.files) {
        if (!is_file(f)) {
            baml.io.println(`${f}: ERROR - File not found`);
            total_errors += 1;
            continue;
        }
        let res = verify_circuit_text(baml.fs.read(f), f);
        baml.io.println(res.summary_line);
        for (let err in res.errors) {
            baml.io.println(`  ERROR: ${err}`);
        }
        total_errors += res.error_count;
    }

    let rp = opts.readme;
    if (rp != null) {
        if (!is_file(rp)) {
            baml.io.println(`${rp}: ERROR - README file not found`);
            total_errors += 1;
        } else {
            let readme_res = verify_readme_links(baml.fs.read(rp), rp);
            for (let line in readme_res.lines) {
                baml.io.println(line);
            }
            total_errors += readme_res.error_count;
        }
    }

    total_errors
}

function main() -> void {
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
            let total_errors = run_verify_cli(opts) catch (e) {
                baml.errors.Io => {
                    baml.io.eprintln(`error: ${e.message}`);
                    baml.sys.exit(1)
                },
                baml.errors.ParseError => {
                    baml.io.eprintln(`error: ${e.message}`);
                    baml.sys.exit(1)
                },
            };
            if (total_errors > 0) {
                baml.sys.exit(1);
            }
        },
    }
}
