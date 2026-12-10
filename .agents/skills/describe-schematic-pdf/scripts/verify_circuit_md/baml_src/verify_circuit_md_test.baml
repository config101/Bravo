function make_sample_md(
    extra_bom: string = "",
    extra_nets: string = "",
    drop_vt1_c: bool = false,
    dup_pin: bool = false,
    short_r1: bool = false,
    orphan_net: bool = false,
    dup_net: bool = false,
    nc_pins: string = "`TP2.1`",
    extra_tp2_bom: bool = true,
) -> string {
    let vt1_c_entry = if (drop_vt1_c) { "" } else { "`VT1.C`, " };
    let r1_pins = if (short_r1) {
        "`R1.1`, `R1.2`, `XS1.T`"
    } else {
        "`R1.1`, `XS1.T`"
    };
    let out_sig_line = if (short_r1) {
        "| `OUT_SIG` | `DA1.3`, `TP1.1` | Op-amp input |\n"
    } else {
        "| `OUT_SIG` | `R1.2`, `DA1.3` | Divider to op-amp |\n"
    };
    let tp1_in_gnd = if (orphan_net || short_r1) {
        ""
    } else {
        "`TP1.1`, "
    };
    let dup_token = if (dup_pin) { "`R1.1`, " } else { "" };
    let orphan_line = if (orphan_net) {
        "| `ORPHAN` | `TP1.1` | Single-pin orphan |\n"
    } else {
        ""
    };
    let dup_net_line = if (dup_net) {
        "| `SW_NODE` | `Q1.D`, `VT1.E` | Duplicate net |\n"
    } else {
        ""
    };
    let tp2_bom_line = if (extra_tp2_bom) {
        "| `TP2` | `TP2` | Test Point | Test | Spare pad |\n"
    } else {
        ""
    };
    let nc_line = if (nc_pins) {
        `| \`NC\` | ${nc_pins} | Unconnected |\n`
    } else {
        ""
    };

    [
        "# Sample Module — Circuit Description\n\n",
        "## Metadata\n\n",
        "| Field | Value |\n",
        "| --- | --- |\n",
        "| **Module Title** | SAMPLE |\n\n",
        "---\n\n",
        "## Bill of Materials (BOM)\n\n",
        "| Ref | Value / Part | Category / Spec | Block | Notes |\n",
        "| --- | --- | --- | --- | --- |\n",
        "| `C1` | `47uF` | Capacitor, Electrolytic | Power | Bulk cap |\n",
        "| `C2` | `0.1uF` | Capacitor, Ceramic | Power | Decoupling |\n",
        "| `DA1` | `TL072` | IC, Dual Op-Amp | Core | Buffer |\n",
        "| `Q1` | `2N7000` | Transistor, MOSFET | Switch | FET switch |\n",
        "| `R1` | `10k` | Resistor | Input | Series resistor |\n",
        "| `R2` | `B100k` | Potentiometer, Linear | Level | Level pot |\n",
        "| `SW1` | `ON-ON` | Switch, SPDT | Mode | Mode switch |\n",
        "| `TP1` | `TP1` | Test Point | Test | Ground pad |\n",
        tp2_bom_line,
        "| `VD1` | `1N4148` | Diode, Switching | Clamp | Signal diode |\n",
        "| `VT1` | `BC548` | Transistor, NPN | Buffer | Emitter follower |\n",
        "| `XP1` | `2x5 Header` | Connector, 2x5 | Power | Power |\n",
        "| `XS1` | `IN` | Jack, 3.5mm Mono Switched | I/O | Input |\n",
        extra_bom,
        "\n---\n\n",
        "## Pin-to-Pin Netlist\n\n",
        "| Net | Connected Pins | Description |\n",
        "| --- | --- | --- |\n",
        "| `+12V` | `XP1.9`, `XP1.10`, `C1.+`, `C2.1`, `DA1.8`, `VT1.B` | Positive rail |\n",
        "| `-12V` | `XP1.1`, `XP1.2`, `C1.-`, `DA1.4` | Negative rail |\n",
        `| \`GND\` | ${tp1_in_gnd}${vt1_c_entry}\`XP1.3\`, \`XP1.4\`, \`XP1.5\`, \`XP1.6\`, \`XP1.7\`, \`XP1.8\`, \`C2.2\`, \`XS1.S\`, \`XS1.SW\`, \`R2.CCW\`, \`Q1.S\`, \`SW1.3\` | Ground |\n`,
        `| \`IN_SIG\` | ${r1_pins} | Input signal |\n`,
        out_sig_line,
        `| \`POT_NODE\` | ${dup_token}\`R2.CW\`, \`R2.W\`, \`VD1.A\`, \`Q1.G\` | Pot and diode |\n`,
        "| `SW_NODE` | `VD1.K`, `SW1.1`, `SW1.2`, `Q1.D`, `VT1.E` | Switch node |\n",
        "| `OP_NODE` | `DA1.1`, `DA1.2`, `DA1.5`, `DA1.6`, `DA1.7` | Op-amp nodes |\n",
        orphan_line,
        dup_net_line,
        extra_nets,
        nc_line,
    ]
    .join("")
}

function join_pin_tokens(prefix: string, count: int) -> string {
    let tokens: string[] = [];
    let i = 1;
    while (i <= count) {
        tokens.push(`\`${prefix}.${i}\``);
        i += 1;
    }
    tokens.join(", ")
}

testset "circuit Markdown BOM and netlist verification" {
    test "valid single board spec passes with 0 errors" {
        let res = verify_circuit_text(make_sample_md(), "spec.md");
        assert.equal(res.error_count, 0);
        assert.contains(res.summary_line, "Errors=0")
    }

    test "valid dual board spec passes" {
        let extra_bom = [
            "| `DA3` | `NJM4556AD` | IC, Dual Power Op-Amp | Phones | Driver |\n",
            "| `XP2` | `1x16 Header` | Connector, Board-to-Board | Interconnect | Header |\n",
            "| `XS5` | `PHONES` | Jack, 3.5mm TRS Stereo | I/O | Stereo jack |\n",
            "| `XS11` | `1x16 Socket` | Connector, Board-to-Board | Interconnect | Socket |\n",
        ]
        .join("");
        let xp2_pins = join_pin_tokens("XP2", 16);
        let xs11_pins = join_pin_tokens("XS11", 16);
        let da3_pins = join_pin_tokens("DA3", 8);
        let extra_nets = [
            `| \`INTERCONNECT\` | ${xp2_pins}, ${xs11_pins} | Interconnect |\n`,
            `| \`PHONES\` | ${da3_pins}, \`XS5.T\`, \`XS5.R\`, \`XS5.S\` | Phones |\n`,
        ]
        .join("");
        let res = verify_circuit_text(
            make_sample_md(extra_bom = extra_bom, extra_nets = extra_nets),
            "dual.md",
        );
        assert.equal(res.error_count, 0)
    }

    test "detects missing and extra refs" {
        let missing = verify_circuit_text(
            make_sample_md(extra_bom = "| `R99` | `1k` | Resistor | Extra | Unused |\n"),
            "missing.md",
        );
        assert.equal(missing.error_count, 2);
        assert.contains(
            missing.errors.join("\n"),
            "BOM refs missing from netlist: ['R99']",
        );

        let extra = verify_circuit_text(
            make_sample_md(
                extra_nets = "| `EXTRA` | `TP3.1`, `TP2.1` | Extra |\n",
                nc_pins = "",
            ),
            "extra.md",
        );
        assert.equal(extra.error_count, 1);
        assert.contains(
            extra.errors.join("\n"),
            "Netlist refs missing from BOM: ['TP3']",
        )
    }

    test "detects duplicate pin across nets" {
        let res = verify_circuit_text(make_sample_md(dup_pin = true), "dup.md");
        assert.equal(res.error_count, 1);
        assert.contains(
            res.errors.join("\n"),
            "Duplicate pin 'R1.1' on nets 'IN_SIG' and 'POT_NODE'",
        )
    }

    test "detects shorted passive" {
        let res = verify_circuit_text(make_sample_md(short_r1 = true), "short.md");
        assert.equal(res.error_count, 1);
        assert.contains(
            res.errors.join("\n"),
            "Shorted 2-pin component R1 on net 'IN_SIG'",
        )
    }

    test "detects orphan net" {
        let res = verify_circuit_text(make_sample_md(orphan_net = true), "orphan.md");
        assert.equal(res.error_count, 1);
        assert.contains(
            res.errors.join("\n"),
            "Orphan net 'ORPHAN' has <2 pins: ['TP1.1']",
        )
    }

    test "detects pin mismatch" {
        let res = verify_circuit_text(make_sample_md(drop_vt1_c = true), "mismatch.md");
        assert.equal(res.error_count, 1);
        assert.contains(
            res.errors.join("\n"),
            "Pin mismatch on VT1 (BC548): expected ['B', 'C', 'E']",
        )
    }

    test "detects duplicate net name" {
        let res = verify_circuit_text(make_sample_md(dup_net = true), "dupnet.md");
        assert.is_true(res.error_count > 0);
        assert.contains(res.errors.join("\n"), "Duplicate net 'SW_NODE'")
    }

    test "flexible table formatting and inference edge cases" {
        let extra_bom = [
            "| `C3` | `10uF` | Capacitor, Non-polarized Electrolytic | Coupling ||\n",
            "| `RV1` | `100k` | Potentiometer | Gain | Control |\n",
            "| `SW2` | `SPST` | Switch, SPST | Bypass | Replaced DPDT from rev 1 |\n",
            "| `U1` | `CUSTOM_IC` | IC, 6-pin Optocoupler | VCA | Connects to 10-pin header |\n",
            "| `XS2` | `6x10mm Jack` | Jack, 3.5mm Mono | Out | Body 6x10mm |\n",
            "| `R3` | `DNP` | Resistor | Spare | Unpopulated |\n",
        ]
        .join("");
        let u1_pins = join_pin_tokens("U1", 6);
        let extra_nets = [
            `| \`EDGE_A\` | \`C3.1\`, \`RV1.CCW\`, \`RV1.W\`, \`SW2.1\`, ${u1_pins} | Edge A |\n`,
            "| `EDGE_B` | `C3.2`, `RV1.CW`, `SW2.2`, `XS2.T`, `XS2.S`, `XS2.SW` | Edge B |\n",
        ]
        .join("");
        let text = make_sample_md(
            extra_bom = extra_bom,
            extra_nets = extra_nets,
            nc_pins = "`TP2.1`, `R3.1`, `R3.2`",
        )
        .replace_all(
            "\n\n---\n\n## Pin-to-Pin Netlist",
            "\n---\n\n## Pin-to-Pin Netlist",
        )
        .replace_all(
            "| Net | Connected Pins | Description |",
            "| Net   | Connected Pins       | Description |",
        );
        let res = verify_circuit_text(text, "edge.md");
        assert.equal(res.error_count, 0)
    }
}

testset "designator gaps, README links, and CLI" {
    test "report_designator_gaps summarizes skipped numbers" {
        assert.equal(report_designator_gaps(["R1", "R3", "C1", "C2"]), [
            "R: skipped [2]",
        ])
    }

    test "verify_readme_links and CLI filesystem round-trip" {
        let dir = `/tmp/baml-verify-circuit-md-test-${baml.sys.pid()}`;
        baml.fs.remove_dir_all(dir);
        baml.fs.mkdir(`${dir}/schematics`, baml.fs.MkdirOptions {
            recursive: true,
        });
        defer {
            baml.fs.remove_dir_all(dir) catch (_) {
                baml.errors.Io => null,
            };
        }

        baml.fs.write(`${dir}/schematics/My Schematic.pdf`, "%PDF-1.4\n");
        baml.fs.write(`${dir}/schematics/test.md`, "# test\n");
        baml.fs.write(`${dir}/circuit.md`, make_sample_md());
        let readme = `${dir}/README.md`;
        baml.fs.write(
            readme,
            "Prose mention (see missing.md) should be ignored.\n"
                + "[Ext](https://example.com/a.pdf) "
                + "[PDF](schematics/My%20Schematic.pdf) "
                + "[MD](schematics/test.md#metadata) "
                + "[Circuit](circuit.md)\n",
        );

        let ok_res = verify_readme_links(baml.fs.read(readme), readme);
        assert.equal(ok_res.error_count, 0);

        let cli_ok = run_verify_cli(CliOptions {
            files: [`${dir}/circuit.md`],
            readme: readme,
        });
        assert.equal(cli_ok, 0);

        baml.fs.write(readme, "[Broken](schematics/missing.md)\n");
        let bad_res = verify_readme_links(baml.fs.read(readme), readme);
        assert.equal(bad_res.error_count, 1);

        baml.fs.write(`${dir}/circuit.md`, make_sample_md(short_r1 = true));
        let cli_fail = run_verify_cli(CliOptions {
            files: [`${dir}/circuit.md`],
            readme: null,
        });
        assert.equal(cli_fail, 1)
    }

    test "parse_cli_args handles help, --readme, --, and missing files" {
        assert.is_true(parse_cli_args(["--help"]) is ShowHelp);
        let action = parse_cli_args(["spec1.md", "--readme=README.md", "--", "-spec2.md"]);
        let opts = match (action) {
            let o: CliOptions => o,
            ShowHelp => throw baml.errors.InvalidArgument {
                message: "unexpected ShowHelp",
            },
        };
        assert.equal(opts.files, ["spec1.md", "-spec2.md"]);
        assert.equal(opts.readme, "README.md");

        let err_msg = parse_cli_args([]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            err_msg is string && err_msg.includes("expected at least one"),
        )
    }
}
