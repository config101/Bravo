const JLCPCB_API_URL =
    "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2";
const JLCSEARCH_API_URL = "https://jlcsearch.tscircuit.com/api/search";
const HTTP_TIMEOUT_SECONDS = 15;
const DEFAULT_LIMIT = 8;
const FILTERED_MIN_FETCH = 50;
const HEX_DIGITS = "0123456789ABCDEF";
const JLCPCB_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)";
const JLCSEARCH_USER_AGENT = "Mozilla/5.0";

type LibraryClass = "Basic" | "Preferred Extended" | "Extended";

type CatalogProvider = "jlcpcb" | "jlcsearch";

class HttpError {
    url: string,
    status_code: int?,
    reason: string,

    implements baml.ToString {
        function to_string(self) -> string {
            let code = self.status_code;
            if (code != null) {
                `HTTP ${code} for ${self.url}: ${self.reason}`
            } else {
                `HTTP request failed for ${self.url}: ${self.reason}`
            }
        }
    }
}

class CatalogError {
    provider: CatalogProvider,
    keyword: string,
    reason: string,

    implements baml.ToString {
        function to_string(self) -> string {
            `${self.provider} query failed for '${self.keyword}': ${self.reason}`
        }
    }
}

class Component {
    lcsc: string?,
    mpn: string?,
    brand: string?,
    package: string?,
    library_class: LibraryClass @json.rename("class"),
    stock: int,
    unit_price_usd: float?,
    datasheet: string?,
    description: string?,
}

class SearchOptions {
    in_stock_only: bool,
    basic: bool,
    delay_seconds: float,
    delay_ms: int,
    limit: int,

    function new(
        in_stock_only: bool = false,
        basic: bool = false,
        delay_seconds: float = 0.0,
        limit: int = DEFAULT_LIMIT,
    ) -> Self throws baml.errors.InvalidArgument {
        if (limit <= 0) {
            throw baml.errors.InvalidArgument {
                message: `limit must be positive, got ${limit}`,
            };
        }
        if (!delay_seconds.is_finite() || delay_seconds < 0.0) {
            throw baml.errors.InvalidArgument {
                message: `delay must be a non-negative finite number, got ${delay_seconds}`,
            };
        }
        let delay_ms = (delay_seconds * 1000.0).iround();
        SearchOptions {
            in_stock_only: in_stock_only,
            basic: basic,
            delay_seconds: delay_seconds,
            delay_ms: delay_ms,
            limit: limit,
        }
    }

    function fetch_limit(self) -> int {
        if (self.in_stock_only || self.basic) {
            if (self.limit > FILTERED_MIN_FETCH) {
                self.limit
            } else {
                FILTERED_MIN_FETCH
            }
        } else {
            self.limit
        }
    }
}

class SearchReport {
    results: map<string, Component[]>,
    failed_keywords: string[],
}

class ShowHelp {}

class RunSearch {
    keywords: string[],
    options: SearchOptions,
    output_path: string?,
}

type CliAction = ShowHelp | RunSearch;

interface HttpTransport {
    function send(self, req: baml.http.Request) -> string throws HttpError;
}

class LiveHttpTransport {
    implements HttpTransport {
        function send(self, req: baml.http.Request) -> string throws HttpError {
            let url = req.url;
            let resp = baml.http.send(req) catch (e) {
                baml.errors.Io => throw HttpError {
                    url: url,
                    status_code: null,
                    reason: e.message,
                },
                baml.errors.Timeout => throw HttpError {
                    url: url,
                    status_code: null,
                    reason: e.message,
                },
                baml.errors.InvalidArgument => throw HttpError {
                    url: url,
                    status_code: null,
                    reason: e.message,
                },
            };
            if (!resp.ok()) {
                throw HttpError {
                    url: url,
                    status_code: resp.status_code,
                    reason: `unexpected status ${resp.status_code}`,
                };
            }
            resp.text() catch (e) {
                baml.errors.Io => throw HttpError {
                    url: url,
                    status_code: resp.status_code,
                    reason: e.message,
                },
                baml.errors.Timeout => throw HttpError {
                    url: url,
                    status_code: resp.status_code,
                    reason: e.message,
                },
            }
        }
    }
}

function is_url_unreserved(b: int) -> bool {
    (b >= 0x41 && b <= 0x5A)
        || (b >= 0x61 && b <= 0x7A)
        || (b >= 0x30 && b <= 0x39)
        || b == 0x2D
        || b == 0x5F
        || b == 0x2E
        || b == 0x7E
        || b == 0x2F
}

function encode_url_byte(b: int) -> string {
    if (is_url_unreserved(b)) {
        return string.from_code_points([b]) catch (e) {
            baml.errors.InvalidArgument =>
                baml.sys.panic(`unreachable invalid code point ${b}: ${e.message}`),
        };
    }
    let hi = HEX_DIGITS.at((b >> 4) & 0x0F) ?? "0";
    let lo = HEX_DIGITS.at(b & 0x0F) ?? "0";
    `%${hi}${lo}`
}

// Percent-encodes UTF-8 bytes matching Python's `urllib.parse.quote` (keeps `/` unescaped).
function url_encode(text: string) -> string {
    text
        .to_utf8()
        .to_array()
        .map((b) -> { encode_url_byte(b) })
        .join("")
}

function json_object(v: baml.json.json) -> map<string, baml.json.json>? {
    match (v) {
        let m: map<string, baml.json.json> => m,
        _ => null,
    }
}

function json_array(v: baml.json.json) -> baml.json.json[]? {
    match (v) {
        let xs: baml.json.json[] => xs,
        _ => null,
    }
}

function json_string(v: baml.json.json) -> string? {
    match (v) {
        let s: string => s,
        _ => null,
    }
}

function json_non_empty_string(v: baml.json.json) -> string? {
    match (v) {
        let s: string if s => s,
        _ => null,
    }
}

function json_int(v: baml.json.json) -> int? {
    match (v) {
        let n: int => n,
        _ => null,
    }
}

function json_float(v: baml.json.json) -> float? {
    match (v) {
        let f: float => f,
        let n: int => n * 1.0,
        _ => null,
    }
}

function json_truthy(v: baml.json.json) -> bool {
    match (v) {
        let b: bool => b,
        let n: int => n != 0,
        let f: float => f != 0.0,
        let s: string => s.length() > 0,
        let xs: baml.json.json[] => xs.length() > 0,
        let m: map<string, baml.json.json> => m.length() > 0,
        null => false,
        _ => true,
    }
}

function parse_extra(v: baml.json.json) -> map<string, baml.json.json> {
    match (v) {
        let m: map<string, baml.json.json> => m,
        let s: string => {
            let parsed = baml.json.parse(s) catch (e) {
                baml.json.ParseError => null,
            };
            json_object(parsed) ?? {}
        },
        _ => ({}),
    }
}

function classify_component(is_basic: bool, is_preferred: bool) -> LibraryClass {
    if (is_basic) {
        "Basic"
    } else if (is_preferred) {
        "Preferred Extended"
    } else {
        "Extended"
    }
}

function parse_jlcpcb_item(item: map<string, baml.json.json>) -> Component {
    let prices = json_array(baml.json.field(item, "componentPrices")) ?? [];
    let unit_price = json_float(baml.json.field(prices.at(0) ?? null, "productPrice"));

    let is_basic = json_string(baml.json.field(item, "componentLibraryType")) == "base";
    let is_preferred = json_truthy(baml.json.field(item, "preferredComponentFlag"));

    Component {
        lcsc: json_string(baml.json.field(item, "componentCode")),
        mpn: json_string(baml.json.field(item, "componentModelEn")),
        brand: json_string(baml.json.field(item, "componentBrandEn")),
        package: json_string(baml.json.field(item, "componentSpecificationEn")),
        library_class: classify_component(is_basic, is_preferred),
        stock: json_int(baml.json.field(item, "stockCount")) ?? 0,
        unit_price_usd: unit_price,
        datasheet: json_non_empty_string(baml.json.field(item, "dataManualUrl")),
        description: json_string(baml.json.field(item, "describe")),
    }
}

function parse_jlcpcb_response(body: string, keyword: string) -> Component[] throws CatalogError {
    let parsed = baml.json.parse(body) catch (e) {
        baml.json.ParseError => throw CatalogError {
            provider: "jlcpcb",
            keyword: keyword,
            reason: `invalid JSON: ${e.message}`,
        },
    };
    let page_info = baml.json.field(baml.json.field(parsed, "data"), "componentPageInfo");
    let items = json_array(baml.json.field(page_info, "list")) ?? [];
    items.filter_map((raw) -> {
        let obj = json_object(raw);
        if (obj != null) {
            parse_jlcpcb_item(obj)
        } else {
            null
        }
    })
}

function format_jlcsearch_lcsc(v: baml.json.json) -> string? {
    match (v) {
        let n: int if n != 0 => `C${n}`,
        let s: string if s => `C${s}`,
        _ => null,
    }
}

function extract_jlcsearch_datasheet(
    item: map<string, baml.json.json>,
    extra: map<string, baml.json.json>,
) -> string? {
    let ds_block = baml.json.field(extra, "datasheet");
    let from_extra = match (ds_block) {
        let m: map<string, baml.json.json> => json_non_empty_string(baml.json.field(m, "pdf")),
        let s: string if s => s,
        _ => null,
    };
    from_extra ?? json_non_empty_string(baml.json.field(item, "datasheet"))
}

function parse_jlcsearch_item(item: map<string, baml.json.json>) -> Component {
    let extra = parse_extra(baml.json.field(item, "extra"));
    let raw_is_basic = baml.json.field(item, "is_basic");
    let is_basic = if (raw_is_basic != null) {
        json_truthy(raw_is_basic)
    } else {
        json_truthy(baml.json.field(item, "basic"))
    };
    let is_preferred = json_truthy(baml.json.field(item, "is_preferred"));

    let brand = json_string(
        baml.json.field(baml.json.field(extra, "manufacturer"), "name"),
    );
    let pkg = json_non_empty_string(baml.json.field(extra, "package"))
        ?? json_non_empty_string(baml.json.field(item, "package"));

    Component {
        lcsc: format_jlcsearch_lcsc(baml.json.field(item, "lcsc")),
        mpn: json_string(baml.json.field(item, "mfr")),
        brand: brand,
        package: pkg,
        library_class: classify_component(is_basic, is_preferred),
        stock: json_int(baml.json.field(item, "stock")) ?? 0,
        unit_price_usd: json_float(baml.json.field(item, "price")),
        datasheet: extract_jlcsearch_datasheet(item, extra),
        description: json_string(baml.json.field(item, "description")),
    }
}

function parse_jlcsearch_response(body: string, keyword: string) -> Component[]
    throws CatalogError
{
    let parsed = baml.json.parse(body) catch (e) {
        baml.json.ParseError => throw CatalogError {
            provider: "jlcsearch",
            keyword: keyword,
            reason: `invalid JSON: ${e.message}`,
        },
    };
    let items: baml.json.json[] = match (parsed) {
        let doc: map<string, baml.json.json> =>
            json_array(baml.json.field(doc, "components")) ?? [],
        let arr: baml.json.json[] => arr,
        _ => [],
    };
    items.filter_map((raw) -> {
        let obj = json_object(raw);
        if (obj != null) {
            parse_jlcsearch_item(obj)
        } else {
            null
        }
    })
}

function filter_components(items: Component[], options: SearchOptions) -> Component[] {
    items
        .filter((c) -> {
            (!options.in_stock_only || c.stock > 0)
                && (!options.basic || c.library_class == "Basic")
        })
        .slice(0, options.limit)
}

class CatalogClient {
    transport: HttpTransport,

    function live() -> Self {
        CatalogClient {
            transport: LiveHttpTransport {},
        }
    }

    function query_jlcpcb(self, keyword: string, page_size: int = DEFAULT_LIMIT) -> Component[]
        throws CatalogError
    {
        let payload = baml.json.stringify({
            "keyword": keyword,
            "currentPage": 1,
            "pageSize": page_size,
        }) catch (e) {
            baml.json.SerializationError => throw CatalogError {
                provider: "jlcpcb",
                keyword: keyword,
                reason: e.message,
            },
        };
        let req = baml.http.Request.from_url(JLCPCB_API_URL)
            .set_method("POST")
            .set_headers({
                "Content-Type": "application/json",
                "Origin": "https://jlcpcb.com",
                "Referer": "https://jlcpcb.com/",
                "User-Agent": JLCPCB_USER_AGENT,
            })
            .set_body(payload)
            .set_timeout(baml.time.Duration.from_seconds(HTTP_TIMEOUT_SECONDS));
        let body = self.transport.send(req) catch (e) {
            HttpError => throw CatalogError {
                provider: "jlcpcb",
                keyword: keyword,
                reason: e.to_string(),
            },
        };
        parse_jlcpcb_response(body, keyword)
    }

    function query_jlcsearch(self, keyword: string, limit: int = DEFAULT_LIMIT) -> Component[]
        throws CatalogError
    {
        let q = url_encode(keyword);
        let url = `${JLCSEARCH_API_URL}?q=${q}&limit=${limit}&full=true`;
        let req = baml.http.Request.from_url(url)
            .set_method("GET")
            .set_headers({
                "User-Agent": JLCSEARCH_USER_AGENT,
                "Accept": "application/json",
            })
            .set_timeout(baml.time.Duration.from_seconds(HTTP_TIMEOUT_SECONDS));
        let body = self.transport.send(req) catch (e) {
            HttpError => throw CatalogError {
                provider: "jlcsearch",
                keyword: keyword,
                reason: e.to_string(),
            },
        };
        parse_jlcsearch_response(body, keyword)
    }

    function search_one(self, keyword: string, fetch_limit: int) -> Component[]
        throws CatalogError
    {
        self.query_jlcpcb(keyword, page_size = fetch_limit) catch (err) {
            CatalogError => {
                baml.io.eprintln(
                    `[warn] JLCPCB API failed for '${keyword}' (${err.reason}); trying jlcsearch...`,
                );
                self.query_jlcsearch(keyword, limit = fetch_limit) catch (err2) {
                    CatalogError => {
                        baml.io.eprintln(
                            `[error] jlcsearch fallback also failed for '${keyword}' (${err2.reason}). Ensure network access is enabled (e.g. run outside the sandbox).`,
                        );
                        throw err2;
                    },
                }
            },
        }
    }

    function search_all(self, keywords: string[], options: SearchOptions) -> SearchReport {
        let results: map<string, Component[]> = {};
        let failed_keywords: string[] = [];
        let fetch_limit = options.fetch_limit();

        let idx = 0;
        for (let kw in keywords) {
            if (idx > 0 && options.delay_ms > 0) {
                baml.sys.sleep(baml.time.Duration.from_milliseconds(options.delay_ms));
            }
            idx += 1;

            //# Query catalog with JLCPCB primary and jlcsearch fallback
            let fetched = self.search_one(kw, fetch_limit) catch (_) {
                CatalogError => {
                    results.set(kw, []);
                    failed_keywords.push(kw);
                    continue;
                },
            };
            results.set(kw, filter_components(fetched, options));
        }

        SearchReport {
            results: results,
            failed_keywords: failed_keywords,
        }
    }
}

function cli_usage() -> string {
    `
        Search JLCPCB parts catalog for live stock and pricing.

        Usage:
          baml run --project-dir .agents/skills/skidl/scripts/jlcpcb_search -- [OPTIONS] <KEYWORDS...>

        Options:
          --in-stock-only    Filter out components with 0 stock
          --basic            Keep only Basic library parts
          -o, --output PATH  Write JSON output to file instead of stdout
          --delay SECONDS    Delay between consecutive queries (default: 0.0)
          --limit N          Maximum results per keyword (default: 8)
          -h, --help         Show this help message
    `
}

function parse_int_flag(flag: string, raw: string?) -> int throws baml.errors.InvalidArgument {
    let val = raw
        ?? throw baml.errors.InvalidArgument {
            message: `missing value for ${flag}`,
        };
    int.parse(val) catch (e) {
        baml.errors.ParseError => throw baml.errors.InvalidArgument {
            message: `invalid integer for ${flag}: ${val}`,
        },
    }
}

function parse_float_flag(flag: string, raw: string?) -> float throws baml.errors.InvalidArgument {
    let val = raw
        ?? throw baml.errors.InvalidArgument {
            message: `missing value for ${flag}`,
        };
    float.parse(val) catch (e) {
        baml.errors.ParseError => throw baml.errors.InvalidArgument {
            message: `invalid float for ${flag}: ${val}`,
        },
    }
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

function parse_output_flag(flag: string, inline_val: string?, next_val: string?) -> (string, int)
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
    if (next_val == null || next_val.starts_with("-")) {
        throw baml.errors.InvalidArgument {
            message: `missing value for ${flag}`,
        };
    }
    (next_val, 1)
}

function resolve_numeric_flag(flag: string, inline_val: string?, next_val: string?) -> (string, int)
    throws baml.errors.InvalidArgument
{
    if (inline_val != null) {
        return (inline_val, 0);
    }
    let val = next_val
        ?? throw baml.errors.InvalidArgument {
            message: `missing value for ${flag}`,
        };
    (val, 1)
}

function parse_cli_args(args: string[]) -> CliAction throws baml.errors.InvalidArgument {
    let keywords: string[] = [];
    let in_stock_only = false;
    let basic = false;
    let output_path: string? = null;
    let delay = 0.0;
    let limit = DEFAULT_LIMIT;

    let i = 0;
    let positional_only = false;
    while (i < args.length()) {
        let arg = args.at(i) ?? "";
        if (positional_only) {
            keywords.push(arg);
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
            "--in-stock-only" => {
                reject_unexpected_value(flag, inline_val);
                in_stock_only = true;
            },
            "--basic" => {
                reject_unexpected_value(flag, inline_val);
                basic = true;
            },
            "-o" | "--output" => {
                let (let path, let extra) = parse_output_flag(flag, inline_val, args.at(i + 1));
                output_path = path;
                i += extra;
            },
            "--delay" => {
                let (let raw, let extra) = resolve_numeric_flag(flag, inline_val, args.at(i + 1));
                delay = parse_float_flag("--delay", raw);
                i += extra;
            },
            "--limit" => {
                let (let raw, let extra) = resolve_numeric_flag(flag, inline_val, args.at(i + 1));
                limit = parse_int_flag("--limit", raw);
                i += extra;
            },
            _ => {
                if (arg.starts_with("-")) {
                    throw baml.errors.InvalidArgument {
                        message: `unknown option: ${arg}`,
                    };
                }
                keywords.push(arg);
            },
        }
        i += 1;
    }

    if (keywords.length() == 0) {
        throw baml.errors.InvalidArgument {
            message: "expected at least one keyword",
        };
    }

    RunSearch {
        keywords: keywords,
        options: SearchOptions.new(
            in_stock_only = in_stock_only,
            basic = basic,
            delay_seconds = delay,
            limit = limit,
        ),
        output_path: output_path,
    }
}

function search_jlcpcb(
    keywords: string[],
    in_stock_only: bool = false,
    basic: bool = false,
    delay: float = 0.0,
    limit: int = DEFAULT_LIMIT,
    transport: HttpTransport? = null,
) -> SearchReport throws baml.errors.InvalidArgument {
    if (keywords.length() == 0) {
        throw baml.errors.InvalidArgument {
            message: "expected at least one keyword",
        };
    }
    let options = SearchOptions.new(
        in_stock_only = in_stock_only,
        basic = basic,
        delay_seconds = delay,
        limit = limit,
    );
    let client = if (transport != null) {
        CatalogClient {
            transport: transport,
        }
    } else {
        CatalogClient.live()
    };
    client.search_all(keywords, options)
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

function write_output(rendered: string, output_path: string?, query_count: int) -> void
    throws baml.errors.Io
{
    if (output_path != null) {
        let parent = baml.path.parent(output_path);
        if (parent) {
            baml.fs.mkdir(parent, baml.fs.MkdirOptions { recursive: true });
        }
        baml.fs.write(output_path, `${rendered}\n`);
        baml.io.eprintln(
            `[info] Wrote search results for ${query_count} query(s) to ${output_path}`,
        );
    } else {
        baml.io.println(rendered);
    }
}

function main() -> void throws baml.errors.Io | baml.json.SerializationError {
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
        let run: RunSearch => {
            //# Execute catalog search across all keywords
            let report = CatalogClient.live().search_all(run.keywords, run.options);
            let rendered = baml.json.stringify(report.results, indent = 2);
            //# Write JSON output to stdout or file
            write_output(rendered, run.output_path, run.keywords.length());
            if (report.failed_keywords.length() > 0) {
                baml.sys.exit(1);
            }
        },
    }
}
