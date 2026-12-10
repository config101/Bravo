class RecordedInvocation {
    program: string,
    args: string[],
}

class FakeKicadRunner {
    erc_json: string,
    exported_net: string,
    erc_exit_code: int,
    recorded: RecordedInvocation[],

    function new(erc_json: string, exported_net: string, erc_exit_code: int = 0) -> Self {
        FakeKicadRunner {
            erc_json: erc_json,
            exported_net: exported_net,
            erc_exit_code: erc_exit_code,
            recorded: [],
        }
    }

    implements CommandRunner {
        function run(
            self,
            program: string,
            args: string[],
            env: map<string, string?>,
        ) -> CommandOutput throws CommandError {
            self.recorded.push(RecordedInvocation {
                program: program,
                args: args,
            });
            let out_idx = args.index_of("--output");
            let out_path = if (out_idx != null) {
                args.at(out_idx + 1)
            } else {
                null
            };
            if (args.at(1) == "erc") {
                if (self.erc_exit_code == 0 && out_path != null) {
                    baml.fs.write(out_path, self.erc_json) catch (e) {
                        baml.errors.Io => throw CommandError { message: e.message },
                    };
                }
                return CommandOutput {
                    exit_code: self.erc_exit_code,
                    stdout: "",
                    stderr: if (self.erc_exit_code != 0) {
                        "erc failed"
                    } else {
                        ""
                    },
                };
            }
            if (args.at(1) == "export" && out_path != null) {
                baml.fs.write(out_path, self.exported_net) catch (e) {
                    baml.errors.Io => throw CommandError { message: e.message },
                };
            }
            CommandOutput {
                exit_code: 0,
                stdout: "",
                stderr: "",
            }
        }
    }
}

testset "S-expression parser" {
    test "parses nested KiCad S-expressions, comments, and quoted escapes" {
        let sample = `
            # Leading comment
            (export (version "E")
              (components
                (comp (ref "R1") (value "10k\\n\\"smd\\"") (libsource (lib "Device") (part "R"))))
              (nets
                (net (code "1") (name "GND") (node (ref "R1") (pin "2")))))
        `;
        let tree = parse_sexpr(sample);
        assert.equal(list_tag(tree), "export");
        let comps = find_child(tree, "components");
        assert.not_null(comps);
        if (comps != null) {
            let comp = find_child(comps, "comp");
            assert.not_null(comp);
            if (comp != null) {
                let val_node = find_child(comp, "value");
                assert.equal(
                    if (val_node != null) {
                        second_atom(val_node)
                    } else {
                        null
                    },
                    "10k\n\"smd\"",
                );
            }
        }
    }

    test "rejects unclosed parens and stray closing parens" {
        let stray = parse_sexpr("(a))") catch (e) {
            SExprError => e.to_string(),
        };
        assert.is_true(stray is string && stray.includes("Unexpected ')'"));

        let unclosed = parse_sexpr("(a (b") catch (e) {
            SExprError => e.to_string(),
        };
        assert.is_true(unclosed is string && unclosed.includes("Malformed"))
    }
}

testset "netlist connectivity and parity" {
    test "detects parity pass, NO_LIB, virtual ref exclusion, and missing/extra pin groups" {
        let skidl_net = `
            (export (version "E")
              (components
                (comp (ref "R1") (libsource (lib "Device") (part "R")))
                (comp (ref "R2") (libsource (lib "NO_LIB") (part "R")))
                (comp (ref "#PWR01") (libsource (lib "power") (part "GND"))))
              (nets
                (net (code "1") (name "SIG")
                  (node (ref "R1") (pin "1"))
                  (node (ref "R2") (pin "1")))
                (net (code "2") (name "GND")
                  (node (ref "R1") (pin "2"))
                  (node (ref "#PWR01") (pin "1")))
                (net (code "3") (name "unconnected-(R2-Pad2)")
                  (node (ref "R2") (pin "2")))))
        `;
        let sch_ok = `
            (export (version "E")
              (components
                (comp (ref "R1") (libsource (lib "Device") (part "R")))
                (comp (ref "R2") (libsource (lib "Device") (part "R"))))
              (nets
                (net (code "1") (name "/SIG")
                  (node (ref "R1") (pin "1"))
                  (node (ref "R2") (pin "1")))
                (net (code "2") (name "GND")
                  (node (ref "R1") (pin "2")))))
        `;
        let sch_bad = `
            (export (version "E")
              (components
                (comp (ref "R1") (libsource (lib "Device") (part "R")))
                (comp (ref "R3") (libsource (lib "Device") (part "R"))))
              (nets
                (net (code "1") (name "SIG")
                  (node (ref "R1") (pin "1"))
                  (node (ref "R3") (pin "1")))))
        `;

        let sk_conn = parse_netlist_connectivity_text(skidl_net, label = "skidl.net");
        assert.equal(sk_conn.physical_refs, ["R1", "R2"]);
        assert.equal(sk_conn.no_lib_refs, ["R2"]);
        assert.equal(sk_conn.groups.length(), 1);
        assert.equal(sk_conn.pin_to_net.get("R2:2"), "unconnected-(R2-Pad2)");

        let ok_conn = parse_netlist_connectivity_text(sch_ok, label = "sch.net");
        let parity_with_nolib = compare_netlist_parity_data(sk_conn, ok_conn);
        assert.is_true(!parity_with_nolib.passed);
        assert.equal(parity_with_nolib.no_lib_refs, ["R2"]);
        assert.equal(parity_with_nolib.missing_pin_groups, []);
        assert.equal(parity_with_nolib.extra_pin_groups, []);

        let bad_conn = parse_netlist_connectivity_text(sch_bad, label = "bad.net");
        let parity_bad = compare_netlist_parity_data(sk_conn, bad_conn);
        assert.is_true(!parity_bad.passed);
        assert.equal(parity_bad.missing_in_schematic, ["R2"]);
        assert.equal(parity_bad.extra_in_schematic, ["R3"]);
        assert.equal(parity_bad.missing_pin_groups.length(), 1);
        assert.equal(parity_bad.extra_pin_groups.length(), 1)
    }
}

testset "ERC classification, JSON serialization, and runner" {
    test "classifies errors, allowed/disallowed warnings, and excluded items" {
        let erc_json = `
            {
              "kicad_version": "10.0.0",
              "sheets": [
                {
                  "path": "/",
                  "violations": [
                    {"type": "lib_symbol_mismatch", "severity": "warning", "description": "ok"},
                    {"type": "pin_not_connected", "severity": "warning", "description": "warn"},
                    {"type": "power_pin_not_driven", "severity": "error", "description": "err"},
                    {"type": "wire_dangling", "severity": "error", "description": "ignored", "excluded": true}
                  ]
                }
              ]
            }
        `;
        let default_erc = classify_erc_json(erc_json, ["lib_symbol_mismatch"], false);
        assert.is_true(!default_erc.passed);
        assert.equal(default_erc.kicad_version, "10.0.0");
        assert.equal(default_erc.error_count, 1);
        assert.equal(default_erc.disallowed_warning_count, 1);
        assert.equal(default_erc.allowed_warning_count, 1);
        assert.equal(default_erc.excluded_count, 1);

        let strict_erc = classify_erc_json(erc_json, [], false);
        assert.equal(strict_erc.disallowed_warning_count, 2);

        let encoded = baml.json.stringify(default_erc);
        assert.contains(encoded, `"type":"power_pin_not_driven"`)
    }

    test "end-to-end verification with FakeKicadRunner and human report formatting" {
        let dir = `/tmp/baml-verify-schematic-test-${baml.sys.pid()}`;
        baml.fs.remove_dir_all(dir);
        baml.fs.mkdir(dir, baml.fs.MkdirOptions { recursive: true });
        defer {
            baml.fs.remove_dir_all(dir) catch (_) {
                baml.errors.Io => null,
            };
        }

        let sch = `${dir}/board.kicad_sch`;
        let net = `${dir}/board.net`;
        baml.fs.write(sch, "(kicad_sch)");
        let net_text = `
            (export (version "E")
              (components
                (comp (ref "R1") (libsource (lib "Device") (part "R")))
                (comp (ref "R2") (libsource (lib "Device") (part "R"))))
              (nets
                (net (code "1") (name "NET1")
                  (node (ref "R1") (pin "1"))
                  (node (ref "R2") (pin "1")))))
        `;
        baml.fs.write(net, net_text);

        let erc_ok = `
            {"kicad_version":"10.0.0","sheets":[{"path":"/","violations":[{"type":"lib_symbol_mismatch","severity":"warning","description":"ok"}]}]}
        `;
        let runner = FakeKicadRunner.new(erc_ok, net_text);
        let opts = CliOptions {
            schematic: sch,
            netlist: net,
            kicad_cli: null,
            allow_warnings: null,
            strict_warnings: false,
            allow_all_warnings: false,
            erc_output: null,
            sch_net_output: null,
            json_output: false,
        };
        let summary = verify_schematic_files(
            runner,
            opts,
            "/fake/kicad-cli",
            configure_kicad_env(env_in = {}),
        );
        assert.is_true(summary.passed);
        assert.equal(runner.recorded.length(), 2);
        let report = format_human_report(summary);
        assert.contains(report, "RESULT: PASS");
        assert.contains(report, "1 allowed warning(s)")
    }

    test "parse_cli_args handles repeatable --allow-warning, flags, and errors" {
        assert.is_true(parse_cli_args(["--help"]) is ShowHelp);
        let action = parse_cli_args([
            "board.kicad_sch",
            "--netlist=board.net",
            "--allow-warning",
            "lib_symbol_mismatch",
            "--allow-warning=pin_not_driven",
            "--json",
        ]);
        let opts = match (action) {
            let o: CliOptions => o,
            ShowHelp => throw baml.errors.InvalidArgument {
                message: "unexpected ShowHelp",
            },
        };
        assert.equal(opts.schematic, "board.kicad_sch");
        assert.equal(opts.netlist, "board.net");
        assert.equal(opts.allow_warnings, [
            "lib_symbol_mismatch",
            "pin_not_driven",
        ]);
        assert.is_true(opts.json_output);

        let err_msg = parse_cli_args([]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            err_msg is string && err_msg.includes("expected <schematic>"),
        )
    }
}
