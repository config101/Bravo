const DEFAULT_TIMEOUT_SECONDS = 15;
const UPDATE_ENDPOINT_PATH = "/product.v1.ConversationService/UpdateConversation";
const REQUIRED_ENV_VARS: string[] = [
    "ANTIGRAVITY_LS_ADDRESS",
    "ANTIGRAVITY_CSRF_TOKEN",
    "ANTIGRAVITY_CONVERSATION_ID",
];

class HttpResponse {
    status_code: int,
    body: string,
}

class TransportError {
    address: string,
    kind: "connect" | "request",
    reason: string,

    implements baml.ToString {
        function to_string(self) -> string {
            match (self.kind) {
                "connect" => `Error: failed to connect to ${self.address}: ${self.reason}`,
                "request" => `Error: request failed: ${self.reason}`,
            }
        }
    }
}

class MissingEnvError {
    var_name: string,

    implements baml.ToString {
        function to_string(self) -> string {
            `Error: ${self.var_name} is not set`
        }
    }
}

class RenameError {
    message: string,

    implements baml.ToString {
        function to_string(self) -> string {
            self.message
        }
    }
}

interface HttpTransport {
    function send(self, req: baml.http.Request, address: string) -> HttpResponse
        throws TransportError;
}

class LiveHttpTransport {
    implements HttpTransport {
        function send(self, req: baml.http.Request, address: string) -> HttpResponse
            throws TransportError
        {
            let resp = baml.http.send(req) catch (e) {
                baml.errors.Io => throw TransportError {
                    address: address,
                    kind: "connect",
                    reason: e.message,
                },
                baml.errors.Timeout => throw TransportError {
                    address: address,
                    kind: "request",
                    reason: e.message,
                },
                baml.errors.InvalidArgument => throw TransportError {
                    address: address,
                    kind: "request",
                    reason: e.message,
                },
            };
            if (!resp.ok()) {
                let err_body = resp.text() catch (e) {
                    baml.errors.Io => "",
                    baml.errors.Timeout => "",
                };
                return HttpResponse {
                    status_code: resp.status_code,
                    body: err_body,
                };
            }
            let body = resp.text() catch (e) {
                baml.errors.Io => throw TransportError {
                    address: address,
                    kind: "request",
                    reason: e.message,
                },
                baml.errors.Timeout => throw TransportError {
                    address: address,
                    kind: "request",
                    reason: e.message,
                },
            };
            HttpResponse {
                status_code: resp.status_code,
                body: body,
            }
        }
    }
}

class ConversationConfig {
    address: string,
    csrf_token: string @trace.redact,
    conversation_id: string,

    function from_map(env_map: map<string, string>) -> Self throws MissingEnvError {
        let addr = (env_map.get("ANTIGRAVITY_LS_ADDRESS") ?? "").trim();
        if (!addr) {
            throw MissingEnvError {
                var_name: "ANTIGRAVITY_LS_ADDRESS",
            };
        }
        let csrf = (env_map.get("ANTIGRAVITY_CSRF_TOKEN") ?? "").trim();
        if (!csrf) {
            throw MissingEnvError {
                var_name: "ANTIGRAVITY_CSRF_TOKEN",
            };
        }
        let conv_id = (env_map.get("ANTIGRAVITY_CONVERSATION_ID") ?? "").trim();
        if (!conv_id) {
            throw MissingEnvError {
                var_name: "ANTIGRAVITY_CONVERSATION_ID",
            };
        }
        ConversationConfig {
            address: addr,
            csrf_token: csrf,
            conversation_id: conv_id,
        }
    }

    function from_env() -> Self throws MissingEnvError | baml.errors.Io | baml.errors.ParseError {
        let values: map<string, string> = {};
        for (let var_name in REQUIRED_ENV_VARS) {
            let val = (baml.env.get(var_name) ?? "").trim();
            if (!val) {
                throw MissingEnvError { var_name: var_name };
            }
            values.set(var_name, val);
        }
        ConversationConfig.from_map(values)
    }
}

class ShowHelp {}

class RenameAction {
    title: string,
}

type CliAction = ShowHelp | RenameAction;

function cli_usage() -> string {
    "Usage: baml run --project-dir .agents/skills/rename-tab/scripts/rename_tab -- [--] <title>"
}

function parse_title(argv: string[]) -> string throws baml.errors.InvalidArgument {
    let args = if (argv.length() > 0 && argv[0] == "--") {
        argv.slice(1, argv.length())
    } else {
        argv
    };
    if (args.length() == 0) {
        throw baml.errors.InvalidArgument {
            message: cli_usage(),
        };
    }
    let raw_title = args.join(" ");
    if (raw_title.includes("\n") || raw_title.includes("\r")) {
        throw baml.errors.InvalidArgument {
            message: "Error: title must be a single line",
        };
    }
    let title = raw_title.trim();
    if (!title) {
        throw baml.errors.InvalidArgument {
            message: "Error: title must not be empty",
        };
    }
    title
}

function parse_cli_args(argv: string[]) -> CliAction throws baml.errors.InvalidArgument {
    if (argv.length() == 1 && (argv[0] == "-h" || argv[0] == "--help")) {
        return ShowHelp {};
    }
    RenameAction {
        title: parse_title(argv),
    }
}

function json_text(v: baml.json.json) -> string {
    match (v) {
        let s: string => s,
        let n: int => `${n}`,
        let f: float => `${f}`,
        let b: bool => `${b}`,
        _ => "",
    }
}

function format_http_error(status_code: int, body: string) -> string {
    let parsed: baml.json.json = if (body) {
        baml.json.parse(body) catch (e) {
            baml.json.ParseError => null,
        }
    } else {
        null
    };

    if (parsed is map<string, baml.json.json>) {
        if (parsed.has("code") || parsed.has("message")) {
            let code = json_text(parsed.get("code") ?? null);
            let message = json_text(parsed.get("message") ?? null);
            let header = if (code) {
                `Error: HTTP ${status_code} (${code})`
            } else {
                `Error: HTTP ${status_code}`
            };
            return if (message) {
                `${header}: ${message}`
            } else {
                header
            };
        }
    }

    let detail = body.trim();
    if (detail) {
        `Error: HTTP ${status_code}: ${detail}`
    } else {
        `Error: HTTP ${status_code}`
    }
}

class ConversationClient {
    config: ConversationConfig,
    transport: HttpTransport,

    function live(config: ConversationConfig) -> Self {
        ConversationClient {
            config: config,
            transport: LiveHttpTransport {},
        }
    }

    function rename(self, title: string, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> string
        throws TransportError | RenameError
    {
        let url = `http://${self.config.address}${UPDATE_ENDPOINT_PATH}`;
        let payload = baml.json.stringify({
            "conversationId": self.config.conversation_id,
            "annotations": { "title": title },
        }) catch (e) {
            baml.json.SerializationError => throw RenameError {
                message: `Error: failed to encode request JSON: ${e.message}`,
            },
        };

        let req = baml.http.Request.from_url(url)
            .set_method("POST")
            .set_headers({
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": self.config.csrf_token,
            })
            .set_body(payload)
            .set_timeout(baml.time.Duration.from_seconds(timeout_seconds));

        let resp = self.transport.send(req, self.config.address);
        if (resp.status_code < 200 || resp.status_code >= 300) {
            throw RenameError {
                message: format_http_error(resp.status_code, resp.body),
            };
        }

        let data = baml.json.parse(resp.body) catch (e) {
            baml.json.ParseError => throw RenameError {
                message: `Error: invalid JSON response: ${e.message}\n${resp.body}`,
            },
        };
        let obj = match (data) {
            let m: map<string, baml.json.json> => m,
            _ => throw RenameError {
                message: `Error: unexpected JSON response (expected object)\n${resp.body}`,
            },
        };

        let annotations = obj.get("annotations") ?? null;
        let actual_title: string? = match (annotations) {
            let m: map<string, baml.json.json> => match (m.get("title") ?? null) {
                let s: string => s,
                _ => null,
            },
            _ => null,
        };

        if (actual_title == null && obj.has("code")) {
            let code = json_text(obj.get("code") ?? null);
            let msg = json_text(obj.get("message") ?? null);
            throw RenameError {
                message: `Error: RPC error (${code}): ${msg}\n${resp.body}`,
            };
        }

        if (actual_title == null || actual_title != title) {
            let got = actual_title ?? "null";
            throw RenameError {
                message: `Error: title mismatch (expected '${title}', got '${got}')\n${resp.body}`,
            };
        }

        actual_title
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

function main() -> void throws baml.errors.Io | baml.errors.ParseError {
    let user_args = strip_program_args(baml.sys.argv());
    let action = parse_cli_args(user_args) catch (e) {
        baml.errors.InvalidArgument => {
            baml.io.eprintln(e.message);
            baml.sys.exit(2)
        },
    };

    match (action) {
        ShowHelp => {
            baml.io.println(cli_usage());
        },
        let act: RenameAction => {
            let config = ConversationConfig.from_env() catch (e) {
                MissingEnvError => {
                    baml.io.eprintln(e.to_string());
                    baml.sys.exit(1)
                },
            };
            let actual_title = ConversationClient.live(config).rename(act.title) catch (e) {
                TransportError => {
                    baml.io.eprintln(e.to_string());
                    baml.sys.exit(1)
                },
                RenameError => {
                    baml.io.eprintln(e.to_string());
                    baml.sys.exit(1)
                },
            };
            baml.io.println(`Renamed ${config.conversation_id} -> ${actual_title}`);
        },
    }
}
