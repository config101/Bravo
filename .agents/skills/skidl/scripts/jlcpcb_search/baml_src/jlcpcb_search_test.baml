class FakeRoute {
    url_substring: string,
    response_body: string?,
    error: HttpError?,
}

class FakeHttpTransport {
    routes: FakeRoute[],
    recorded_urls: string[],
    recorded_methods: string[],
    recorded_bodies: string[],

    function new(routes: FakeRoute[]) -> Self {
        FakeHttpTransport {
            routes: routes,
            recorded_urls: [],
            recorded_methods: [],
            recorded_bodies: [],
        }
    }

    implements HttpTransport {
        function send(self, req: baml.http.Request) -> string throws HttpError {
            self.recorded_urls.push(req.url);
            self.recorded_methods.push(req.method);
            self.recorded_bodies.push(req.body);

            for (let route in self.routes) {
                if (req.url.includes(route.url_substring)) {
                    let err = route.error;
                    if (err != null) {
                        throw err;
                    }
                    let body = route.response_body;
                    if (body != null) {
                        return body;
                    }
                }
            }
            throw HttpError {
                url: req.url,
                status_code: 404,
                reason: "no matching fake route",
            };
        }
    }
}

testset "url_encode" {
    test "keeps unreserved chars and slashes, encodes spaces and symbols" {
        assert.equal(url_encode("C149504"), "C149504");
        assert.equal(url_encode("TL074 SOIC-14"), "TL074%20SOIC-14");
        assert.equal(url_encode("10uF 10% +5V~_./"), "10uF%2010%25%20%2B5V~_./");
        assert.equal(url_encode("10µF"), "10%C2%B5F")
    }
}

testset "jlcpcb response parsing" {
    test "parses Basic, Preferred Extended, Extended, prices, and optional fields" {
        let payload = `
            {
              "data": {
                "componentPageInfo": {
                  "list": [
                    {
                      "componentCode": "C149504",
                      "componentModelEn": "TL074CDR",
                      "componentBrandEn": "TI",
                      "componentSpecificationEn": "SOIC-14",
                      "componentLibraryType": "base",
                      "preferredComponentFlag": false,
                      "stockCount": 1200,
                      "componentPrices": [{ "productPrice": 0.18 }],
                      "dataManualUrl": "https://example.com/tl074.pdf",
                      "describe": "Quad OpAmp"
                    },
                    {
                      "componentCode": "C111111",
                      "componentModelEn": "OPA2134",
                      "componentBrandEn": "TI",
                      "componentSpecificationEn": "SOIC-8",
                      "componentLibraryType": "expand",
                      "preferredComponentFlag": true,
                      "stockCount": 0,
                      "componentPrices": [{ "productPrice": 2 }],
                      "dataManualUrl": "",
                      "describe": "Audio OpAmp"
                    },
                    {
                      "componentCode": "C222222",
                      "componentModelEn": "LM358",
                      "componentBrandEn": "ST",
                      "componentSpecificationEn": "SOIC-8",
                      "componentLibraryType": "expand",
                      "preferredComponentFlag": false,
                      "componentPrices": []
                    }
                  ]
                }
              }
            }
        `;
        let items = parse_jlcpcb_response(payload, "opamp");
        assert.equal(items.length(), 3);
        assert.equal(items[0], Component {
            lcsc: "C149504",
            mpn: "TL074CDR",
            brand: "TI",
            package: "SOIC-14",
            library_class: "Basic",
            stock: 1200,
            unit_price_usd: 0.18,
            datasheet: "https://example.com/tl074.pdf",
            description: "Quad OpAmp",
        });
        assert.equal(items[1].library_class, "Preferred Extended");
        assert.equal(items[1].unit_price_usd, 2.0);
        assert.equal(items[1].datasheet, null);
        assert.equal(items[2].library_class, "Extended");
        assert.equal(items[2].stock, 0);
        assert.equal(items[2].unit_price_usd, null)
    }

    test "throws CatalogError on invalid JSON" {
        let threw = (parse_jlcpcb_response("{bad json", "C149504") catch (e) {
            CatalogError => e.provider == "jlcpcb" && e.keyword == "C149504",
        });
        assert.is_true(threw is bool && threw)
    }
}

testset "jlcsearch response parsing" {
    test "parses object wrapper, stringified extra, and fallbacks" {
        let payload = `
            {
              "components": [
                {
                  "lcsc": 149504,
                  "mfr": "TL074CDR",
                  "is_basic": null,
                  "basic": true,
                  "is_preferred": false,
                  "stock": 500,
                  "price": 0.21,
                  "package": "fallback-pkg",
                  "datasheet": "https://fallback.pdf",
                  "description": "OpAmp",
                  "extra": "{\\"manufacturer\\":{\\"name\\":\\"Texas Instruments\\"},\\"package\\":\\"SOIC-14\\",\\"datasheet\\":{\\"pdf\\":\\"https://extra.pdf\\"}}"
                },
                {
                  "lcsc": 999,
                  "mfr": "NE555",
                  "is_basic": false,
                  "is_preferred": true,
                  "stock": 42,
                  "price": 1,
                  "package": "SOP-8",
                  "datasheet": "https://ne555.pdf",
                  "description": "Timer",
                  "extra": "not-json"
                }
              ]
            }
        `;
        let items = parse_jlcsearch_response(payload, "opamp");
        assert.equal(items.length(), 2);
        assert.equal(items[0], Component {
            lcsc: "C149504",
            mpn: "TL074CDR",
            brand: "Texas Instruments",
            package: "SOIC-14",
            library_class: "Basic",
            stock: 500,
            unit_price_usd: 0.21,
            datasheet: "https://extra.pdf",
            description: "OpAmp",
        });
        assert.equal(items[1].lcsc, "C999");
        assert.equal(items[1].brand, null);
        assert.equal(items[1].package, "SOP-8");
        assert.equal(items[1].library_class, "Preferred Extended");
        assert.equal(items[1].unit_price_usd, 1.0);
        assert.equal(items[1].datasheet, "https://ne555.pdf")
    }

    test "parses top-level array response and string extra datasheet" {
        let payload = `
            [
              {
                "lcsc": 0,
                "mfr": "R10K",
                "is_basic": false,
                "is_preferred": false,
                "stock": null,
                "price": 0.01,
                "extra": {
                  "datasheet": "https://direct-extra.pdf"
                }
              }
            ]
        `;
        let items = parse_jlcsearch_response(payload, "10k");
        assert.equal(items.length(), 1);
        assert.equal(items[0].lcsc, null);
        assert.equal(items[0].stock, 0);
        assert.equal(items[0].library_class, "Extended");
        assert.equal(items[0].datasheet, "https://direct-extra.pdf")
    }

    test "throws CatalogError on invalid JSON" {
        let threw = (parse_jlcsearch_response("{bad json", "TL074") catch (e) {
            CatalogError => e.provider == "jlcsearch" && e.keyword == "TL074",
        });
        assert.is_true(threw is bool && threw)
    }
}

testset "CatalogClient search_all and filtering" {
    test "uses jlcpcb first, falls back to jlcsearch, and isolates failures" {
        let jlcpcb_ok = `
            {"data":{"componentPageInfo":{"list":[
                        {"componentCode":"C1","componentModelEn":"A","componentLibraryType":"expand","stockCount":10},
                        {"componentCode":"C2","componentModelEn":"B","componentLibraryType":"base","stockCount":0},
                        {"componentCode":"C3","componentModelEn":"C","componentLibraryType":"base","stockCount":25},
                        {"componentCode":"C4","componentModelEn":"D","componentLibraryType":"base","stockCount":30}
                    ]}}}
        `;
        let jlcsearch_ok = `
            {"components":[
                        {"lcsc":777,"mfr":"TL074","is_basic":true,"stock":88,"price":0.3}
                    ]}
        `;

        let transport = FakeHttpTransport.new([
            FakeRoute {
                url_substring: "jlcpcb.com",
                response_body: jlcpcb_ok,
                error: null,
            },
        ]);

        // First query hits jlcpcb; make a transport that fails jlcpcb for TL074 and both for BAD_PART.
        let picky_transport = FakeHttpTransport.new([
            FakeRoute {
                url_substring: "jlcsearch.tscircuit.com/api/search?q=TL074",
                response_body: jlcsearch_ok,
                error: null,
            },
            FakeRoute {
                url_substring: "jlcsearch.tscircuit.com/api/search?q=BAD_PART",
                response_body: null,
                error: HttpError {
                    url: "jlcsearch",
                    status_code: 503,
                    reason: "down",
                },
            },
        ]);

        let ok_client = CatalogClient {
            transport: transport,
        };
        let opts = SearchOptions.new(in_stock_only = true, basic = true, limit = 1);
        assert.equal(opts.fetch_limit(), 50);

        let report1 = ok_client.search_all(["10uF"], opts);
        assert.equal(report1.failed_keywords, []);
        let found = report1.results.get("10uF") ?? [];
        assert.equal(found.length(), 1);
        assert.equal(found[0].lcsc, "C3");
        assert.contains(transport.recorded_bodies[0], `"pageSize":50`);

        let fallback_client = CatalogClient {
            transport: picky_transport,
        };
        let report2 =
            fallback_client.search_all(["TL074", "BAD_PART"], SearchOptions.new(limit = 5));
        assert.equal(report2.failed_keywords, ["BAD_PART"]);
        assert.equal((report2.results.get("TL074") ?? [])[0].lcsc, "C777");
        assert.equal(report2.results.get("BAD_PART") ?? [], [])
    }

    test "query_jlcsearch encodes spaces and symbols in request URL" {
        let transport = FakeHttpTransport.new([
            FakeRoute {
                url_substring: "jlcsearch.tscircuit.com",
                response_body: `{"components":[]}`,
                error: null,
            },
        ]);
        let client = CatalogClient {
            transport: transport,
        };
        assert.equal(client.query_jlcsearch("TL074 SOIC-14 +5V", limit = 4), []);
        assert.equal(transport.recorded_urls.length(), 1);
        assert.equal(
            transport.recorded_urls[0],
            "https://jlcsearch.tscircuit.com/api/search?q=TL074%20SOIC-14%20%2B5V&limit=4&full=true",
        )
    }

    test "search_jlcpcb uses injected transport and validates keywords" {
        let transport = FakeHttpTransport.new([
            FakeRoute {
                url_substring: "jlcpcb.com",
                response_body: `{"data":{"componentPageInfo":{"list":[{"componentCode":"C149504","componentModelEn":"TL074CDR","componentLibraryType":"base","stockCount":50}]}}}`,
                error: null,
            },
        ]);
        let report = search_jlcpcb(
            ["TL074"],
            in_stock_only = true,
            basic = true,
            transport = transport,
        );
        assert.equal(report.failed_keywords, []);
        assert.equal((report.results.get("TL074") ?? [])[0].lcsc, "C149504");

        let empty_err = search_jlcpcb([], transport = transport) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(empty_err is string && empty_err.includes("keyword"))
    }
}

testset "SearchOptions, CLI parsing, and JSON serialization" {
    test "SearchOptions.new validates limit and finite non-negative delay" {
        let ok = SearchOptions.new(delay_seconds = 0.25);
        assert.equal(ok.delay_ms, 250);

        let bad_limit = SearchOptions.new(limit = 0) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(bad_limit is string);
        let bad_delay = SearchOptions.new(delay_seconds = -0.1) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(bad_delay is string);
        let nan_delay = SearchOptions.new(delay_seconds = float.nan()) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(nan_delay is string);
        let inf_delay = SearchOptions.new(delay_seconds = float.inf()) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(inf_delay is string)
    }

    test "parse_cli_args handles flags, =value, --, help, and errors" {
        let help = parse_cli_args(["C149504", "--help"]);
        assert.is_true(help is ShowHelp);

        let action = parse_cli_args([
            "C149504",
            "--in-stock-only",
            "--basic",
            "-o",
            "out/parts.json",
            "--delay",
            "0.25",
            "--limit",
            "12",
            "TL074 SOIC-14",
        ]);
        let run = match (action) {
            let r: RunSearch => r,
            ShowHelp => throw baml.errors.InvalidArgument {
                message: "unexpected ShowHelp",
            },
        };
        assert.equal(run.keywords, ["C149504", "TL074 SOIC-14"]);
        assert.is_true(run.options.in_stock_only);
        assert.is_true(run.options.basic);
        assert.approx_equal(run.options.delay_seconds, 0.25, 0.0001);
        assert.equal(run.options.delay_ms, 250);
        assert.equal(run.options.limit, 12);
        assert.equal(run.output_path, "out/parts.json");

        let eq_action = parse_cli_args([
            "--limit=5",
            "--delay=0.5",
            "--output=out/eq.json",
            "--",
            "-5V",
        ]);
        let eq_run = match (eq_action) {
            let r: RunSearch => r,
            ShowHelp => throw baml.errors.InvalidArgument {
                message: "unexpected ShowHelp",
            },
        };
        assert.equal(eq_run.keywords, ["-5V"]);
        assert.equal(eq_run.options.limit, 5);
        assert.equal(eq_run.options.delay_ms, 500);
        assert.equal(eq_run.output_path, "out/eq.json");

        let short_eq_action = parse_cli_args(["-o=out/short.json", "100k"]);
        let short_eq_run = match (short_eq_action) {
            let r: RunSearch => r,
            ShowHelp => throw baml.errors.InvalidArgument {
                message: "unexpected ShowHelp",
            },
        };
        assert.equal(short_eq_run.output_path, "out/short.json");
        assert.equal(short_eq_run.keywords, ["100k"]);

        let unknown = parse_cli_args(["--nope"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(unknown is string && unknown.includes("unknown option"));

        let empty_kw = parse_cli_args([]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(empty_kw is string && empty_kw.includes("keyword"));

        let missing_out_end = parse_cli_args(["-o"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            missing_out_end is string && missing_out_end.includes("missing value"),
        );

        let missing_out_flag = parse_cli_args(["-o", "--basic", "100k"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            missing_out_flag is string && missing_out_flag.includes("missing value"),
        );

        let missing_limit = parse_cli_args(["--limit"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            missing_limit is string && missing_limit.includes("missing value"),
        );

        let missing_delay = parse_cli_args(["--delay"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            missing_delay is string && missing_delay.includes("missing value"),
        );

        let bad_limit = parse_cli_args(["--limit=abc", "100k"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(bad_limit is string && bad_limit.includes("invalid integer"));

        let bad_delay = parse_cli_args(["--delay", "nope", "100k"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(bad_delay is string && bad_delay.includes("invalid float"));

        let bool_with_val = parse_cli_args(["--basic=true", "100k"]) catch (e) {
            baml.errors.InvalidArgument => e.message,
        };
        assert.is_true(
            bool_with_val is string && bool_with_val.includes("does not take a value"),
        )
    }

    test "strip_program_args handles unix, windows, custom target, packed binary, and empty argv" {
        assert.equal(
            strip_program_args([
                "/usr/local/bin/baml-cli",
                "main",
                "C149504",
                "--limit",
                "2",
            ]),
            ["C149504", "--limit", "2"],
        );
        assert.equal(
            strip_program_args([
                "C:\\Users\\dev\\.baml\\baml-cli.exe",
                "root.main",
                "C149504",
            ]),
            ["C149504"],
        );
        assert.equal(
            strip_program_args(["/usr/local/bin/jlcpcb-search", "C149504", "--basic"]),
            ["C149504", "--basic"],
        );
        assert.equal(strip_program_args([]), [])
    }

    test "json stringify renames library_class to class and errors format cleanly" {
        let c = Component {
            lcsc: "C149504",
            mpn: "TL074CDR",
            brand: "TI",
            package: "SOIC-14",
            library_class: "Basic",
            stock: 100,
            unit_price_usd: 0.18,
            datasheet: null,
            description: "Quad OpAmp",
        };
        let encoded = baml.json.stringify({ "C149504": [c] });
        assert.contains(encoded, `"class":"Basic"`);
        assert.contains(encoded, `"unit_price_usd":0.18`);

        let with_code = HttpError {
            url: "https://example.com",
            status_code: 503,
            reason: "unavailable",
        };
        assert.equal(
            `${with_code}`,
            "HTTP 503 for https://example.com: unavailable",
        );

        let without_code = HttpError {
            url: "https://example.com",
            status_code: null,
            reason: "timeout",
        };
        assert.equal(
            `${without_code}`,
            "HTTP request failed for https://example.com: timeout",
        );

        let cat_err = CatalogError {
            provider: "jlcpcb",
            keyword: "TL074",
            reason: "down",
        };
        assert.equal(`${cat_err}`, "jlcpcb query failed for 'TL074': down")
    }
}
