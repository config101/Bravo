class RecordedRequest {
    url: string,
    method: string,
    headers: map<string, string>,
    body: string,
    address: string,
}

class FakeHttpTransport {
    next_response: HttpResponse?,
    next_error: TransportError?,
    recorded: RecordedRequest[],

    function ok(body: string) -> Self {
        FakeHttpTransport {
            next_response: HttpResponse {
                status_code: 200,
                body: body,
            },
            next_error: null,
            recorded: [],
        }
    }

    function status(status_code: int, body: string) -> Self {
        FakeHttpTransport {
            next_response: HttpResponse {
                status_code: status_code,
                body: body,
            },
            next_error: null,
            recorded: [],
        }
    }

    function fail(err: TransportError) -> Self {
        FakeHttpTransport {
            next_response: null,
            next_error: err,
            recorded: [],
        }
    }

    implements HttpTransport {
        function send(self, req: baml.http.Request, address: string) -> HttpResponse
            throws TransportError
        {
            self.recorded.push(RecordedRequest {
                url: req.url,
                method: req.method,
                headers: req.headers,
                body: req.body,
                address: address,
            });
            let err = self.next_error;
            if (err != null) {
                throw err;
            }
            self.next_response
                ?? HttpResponse {
                    status_code: 500,
                    body: "",
                }
        }
    }
}

function sample_config() -> ConversationConfig {
    ConversationConfig {
        address: "127.0.0.1:43210",
        csrf_token: "secret-csrf-token-value",
        conversation_id: "conv-1234",
    }
}

testset "ConversationClient rename" {
    test "happy path request headers, JSON body, and returned title" {
        let transport = FakeHttpTransport.ok(
            `{"id":"conv-1234","annotations":{"title":"Refactor Auth Middleware"}}`,
        );
        let client = ConversationClient {
            config: sample_config(),
            transport: transport,
        };
        let actual = client.rename("Refactor Auth Middleware");
        assert.equal(actual, "Refactor Auth Middleware");
        assert.equal(transport.recorded.length(), 1);
        let req = transport.recorded[0];
        assert.equal(
            req.url,
            "http://127.0.0.1:43210/product.v1.ConversationService/UpdateConversation",
        );
        assert.equal(req.method, "POST");
        assert.equal(req.headers.get("Content-Type"), "application/json");
        assert.equal(req.headers.get("Connect-Protocol-Version"), "1");
        assert.equal(
            req.headers.get("x-antigravity-csrf-token"),
            "secret-csrf-token-value",
        );
        let parsed = baml.json.parse(req.body);
        assert.equal(baml.json.field(parsed, "conversationId"), "conv-1234");
        assert.equal(
            baml.json.field(baml.json.field(parsed, "annotations"), "title"),
            "Refactor Auth Middleware",
        )
    }

    test "special characters, unicode, and leading dash titles" {
        let titles = [
            "Fix $PATH & 'Quotes'",
            "Unicode — Café Setup 🚀",
            "-Leading Dash Title",
        ];
        for (let title in titles) {
            let action = parse_cli_args(["--", title]);
            let parsed_title = match (action) {
                let r: RenameAction => r.title,
                ShowHelp => "",
            };
            assert.equal(parsed_title, title);

            let reply = baml.json.stringify({ "annotations": { "title": title } });
            let transport = FakeHttpTransport.ok(reply);
            let client = ConversationClient {
                config: sample_config(),
                transport: transport,
            };
            let actual = client.rename(parsed_title);
            assert.equal(actual, title);
            let sent = baml.json.parse(transport.recorded[0].body);
            assert.equal(
                baml.json.field(baml.json.field(sent, "annotations"), "title"),
                title,
            );
        }
    }

    test "HTTP 403 plain text error omits CSRF token" {
        let transport = FakeHttpTransport.status(403, "Port 43210 not allowed for HTTP");
        let client = ConversationClient {
            config: sample_config(),
            transport: transport,
        };
        let err_msg = client.rename("Valid Title") catch (e) {
            RenameError => e.to_string(),
            TransportError => e.to_string(),
        };
        assert.is_true(err_msg is string);
        assert.contains(err_msg, "HTTP 403");
        assert.contains(err_msg, "Port 43210 not allowed for HTTP");
        assert.is_true(!err_msg.includes("secret-csrf-token-value"))
    }

    test "HTTP 404 Connect JSON error formats code and message" {
        let transport = FakeHttpTransport.status(404, `{"code":"not_found","message":"missing"}`);
        let client = ConversationClient {
            config: sample_config(),
            transport: transport,
        };
        let err_msg = client.rename("Valid Title") catch (e) {
            RenameError => e.to_string(),
            TransportError => e.to_string(),
        };
        assert.is_true(err_msg is string);
        assert.contains(err_msg, "HTTP 404");
        assert.contains(err_msg, "not_found");
        assert.contains(err_msg, "missing");
        assert.is_true(!err_msg.includes("secret-csrf-token-value"))
    }

    test "transport connect error surfaces failed to connect without leaking token" {
        let transport = FakeHttpTransport.fail(TransportError {
            address: "127.0.0.1:43210",
            kind: "connect",
            reason: "Connection refused",
        });
        let client = ConversationClient {
            config: sample_config(),
            transport: transport,
        };
        let err_msg = client.rename("Valid Title") catch (e) {
            TransportError => e.to_string(),
            RenameError => e.to_string(),
        };
        assert.is_true(err_msg is string);
        assert.contains(err_msg, "failed to connect");
        assert.is_true(!err_msg.includes("secret-csrf-token-value"))
    }

    test "bad JSON and title mismatch raise RenameError" {
        let bad_bodies = [
            "not json",
            "[]",
            `{"annotations": null}`,
            `{"annotations": {"title": "Different Title"}}`,
            `{"code": "internal", "message": "boom"}`,
        ];
        for (let body in bad_bodies) {
            let transport = FakeHttpTransport.ok(body);
            let client = ConversationClient {
                config: sample_config(),
                transport: transport,
            };
            let err_msg = client.rename("Valid Title") catch (e) {
                RenameError => e.to_string(),
                TransportError => e.to_string(),
            };
            assert.is_true(err_msg is string && err_msg.trim().length() > 0);
            assert.is_true(!err_msg.includes("secret-csrf-token-value"));
        }
    }
}

testset "CLI parsing, env validation, and argv stripping" {
    test "help flags return ShowHelp" {
        for (let flag in ["-h", "--help"]) {
            let act = parse_cli_args([flag]);
            assert.is_true(act is ShowHelp);
        }
    }

    test "invalid titles throw InvalidArgument" {
        let invalid_argvs: string[][] = [
            [],
            ["--"],
            ["   "],
            ["\t"],
            ["Line one\nLine two"],
            ["Line one\rLine two"],
        ];
        for (let argv in invalid_argvs) {
            let msg = parse_cli_args(argv) catch (e) {
                baml.errors.InvalidArgument => e.message,
            };
            assert.is_true(msg is string && msg.trim().length() > 0);
        }
    }

    test "missing required env vars throw MissingEnvError" {
        for (let missing_key in REQUIRED_ENV_VARS) {
            let env_map: map<string, string> = {
                "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:43210",
                "ANTIGRAVITY_CSRF_TOKEN": "secret-csrf-token-value",
                "ANTIGRAVITY_CONVERSATION_ID": "conv-1234",
            };
            env_map.delete(missing_key);
            let msg = ConversationConfig.from_map(env_map) catch (e) {
                MissingEnvError => e.to_string(),
            };
            assert.is_true(msg is string && msg.includes(missing_key));
        }
    }

    test "strip_program_args handles baml-cli and packed binaries" {
        assert.equal(
            strip_program_args(["/usr/local/bin/baml-cli", "main", "--", "New Title"]),
            ["--", "New Title"],
        );
        assert.equal(
            strip_program_args(["C:\\bin\\baml-cli.exe", "root.main", "Title"]),
            ["Title"],
        );
        assert.equal(
            strip_program_args(["/usr/local/bin/rename-tab", "My Title"]),
            ["My Title"],
        );
        assert.equal(strip_program_args([]), [])
    }
}
