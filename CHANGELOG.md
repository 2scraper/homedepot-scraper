# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project aims
at [Semantic Versioning](https://semver.org/spec/v2.0.0.html) as closely as a
CLI toolkit can.

A **patch** release means fixes. It does not mean every flag and every default
is frozen: where a default changes because the old one was wrong or expensive,
that is called out at the top of the release notes rather than treated as a
violation.

## [Unreleased]

## [1.2.0] — 2026-12-15

> **Behaviour changes.**
> - `selenium_scraper.py` with a typed `--cdp-endpoint` exits 2 (usage) rather
>   than 5; a `HOMEDEPOT_CDP_ENDPOINT` from `.env` is set aside with a notice and
>   a local Chrome runs.
> - `diff_runs.py` also refuses two complete runs of different `--pages` or of
>   different listings (exit 2; `--force` compares anyway).
> - A hub, the home page, or an empty listing written with `--allow-empty`
>   (exit 4) is recorded as `status: empty`, not `failed`.
> - `http_scraper.py`: moving a refused page to another exit no longer uses up
>   `--retries`; `--proxy-block-retries N` gives N moves, each new exit with
>   its own `--retries`.
> - The browser engines (`playwright_scraper.py`, `puppeteer_scraper.py`,
>   `selenium_scraper.py`) send ONE `HEAD` for
>   `https://www.homedepot.com/robots.txt` through `--proxy` /
>   `--proxy-file` before starting a local browser. A gateway `407` or `402`
>   now ends the run there with exit 5 and `stop_reason: proxy_auth_failed`
>   in `<out>.latest_attempt.meta.json`, instead of starting a browser on a
>   refused proxy. Nothing is pre-checked with `--cdp-endpoint` or no proxy.
> - Behind a local proxy, those engines now abort images, video/audio and
>   web fonts. `--load-media` restores them. Nothing changes with
>   `--cdp-endpoint` or with no proxy.
> - `catalog_walk.py` reported a proxy `407` as blocked (exit 3); it is now
>   exit 5.
> - Every transport now stops once about 10 MB have gone through a local
>   proxy (`--proxy-budget-mb`, `0` = unlimited): the rows read so far are
>   kept and the run exits 6 (5 with none), `stop_reason:
>   proxy_budget_exceeded`. `catalog_walk.py` exits 6 with the targets found
>   so far, 5 with none. Nothing is limited over `--cdp-endpoint` or with no
>   proxy.

### Added

- `--fingerprint` on `playwright_scraper.py` (with `--fp-tags`, `--fp-country`,
  `--fp-refresh`): fetches a profile from the 2Captcha Fingerprint API with
  `TWOCAPTCHA_KEY` and applies it to the locally launched Chromium — user
  agent with matching client hints, locale and `Accept-Language`, timezone,
  screen, navigator values and WebGL strings. Read back from the page after
  the first navigation and recorded under `transport_facts.fingerprint`.
  Never applied over the Scraping Browser: a typed `--cdp-endpoint` with
  `--fingerprint` exits 2, an endpoint from `.env` is ignored for that run, a
  missing key exits 2, and a refusal by the Fingerprint API exits 5 before any
  page is fetched. Selenium and pyppeteer refuse the flag (exit 2).
- `fingerprint_client.py` reads the fields where a real `chromium` response
  keeps them (user agent at `userAgent.userAgent`, WebGL strings in
  `webgl.glParameters`) and builds the client-hint override.
- `--load-media` on the browser engines; `transport_facts.media_blocked` in
  the sidecars.
- Proxy traffic meter (`proxy_meter.py`) on every transport, active only
  behind a local proxy: curl's own size counters, `requests` request/response
  sizes, Playwright `request.sizes()`, and CDP
  `Network.loadingFinished.encodedDataLength` plus request sizes for pyppeteer
  and Selenium. An estimate of the tunnelled payload (TLS/`CONNECT` overhead
  not included). Both sidecars record `proxy_bytes`, `proxy_budget_bytes` and
  `proxy_budget_exceeded`; a proxied run ends with one `Proxy traffic: X.X MB
  of Y MB budget` line. New flag `--proxy-budget-mb` (default 10) on every
  CLI.
- CI only: the canary passes `--proxy-budget-mb 10`, writes `**live**: proxy
  traffic X.X MB of 10 MB` to the job summary and fails with
  `::error::stopped: proxy budget 10 MB exceeded` when the run hit it. The
  engine jobs run the meter against a stub proxy in a real browser.

### Fixed

- `scraper_api_client.py` called `api.2captcha.com/tasks/sync`, which answers 404, so every run ended in exit 5. It now calls `scraper.2captcha.com` (12 rows, 2026-12-15).
- `--proxy-block-retries 5` gave two or three moves, because moves shared the `--retries` attempts (the canary's log read "attempt 1/3").
- The offline suite read the user's `.env`: with `HOMEDEPOT_PROXY` filled in, as the README's first step asks, four "no proxy" checks failed. It now runs on a clean environment.
- Home Depot's own refusal page ("Oops!! Something went wrong") was reported as "Akamai refused this address; a US residential exit is what this site serves", even through a US residential exit and over the Scraping Browser API (where it also said "this run was headless"). The run now names it as a refusal of the client and advises another Scraping Browser profile, or `--cdp-endpoint` for a local browser.
- `puppeteer_scraper.py` could not start a local browser on an arm64 Mac (pyppeteer's x86_64 Chromium; exit 5 after 30 s with an empty reason). New `--chromium-path`; the bundled build is checked before launch. Proxy credentials are answered through CDP `Fetch.authRequired`, which current Chrome supports.
- `puppeteer_scraper.py` over `--cdp-endpoint` closed the remote browser instead of disconnecting and printed about seven asyncio tracebacks after every run; it now disconnects and finishes its background tasks first.
- `catalog_walk.py` stopped at the default `--limit 50` without saying so; it now does, and `--limit 0` is documented as "all".
- The home page was called a "category HUB"; the hub message now points at `catalog_walk.py categories` and the leaf sitemap.
- "--proxy is ignored with --cdp-endpoint" was printed on every run with both values in `.env`, where nobody typed `--proxy`.
- `tools/browser_profile_client.py accounts` lists only the accounts (with proxy mode, country and profile count); the hint after `--write-env` was copied from another repository.

### Changed

- Docs: re-measured 2026-12-15 at `1ce8a11` — the Scraping Browser API served three of five US profiles (35 rows over three pages), and which ones changed within hours; residential exits over curl got Akamai's interstitial and a local Chromium was refused. *Requirements and access*, *Verification*, *Engines* and *Do you need the paid products?* say so; TROUBLESHOOTING covers a refused profile.
- CI only: the canary runs the Scraping Browser route when `HOMEDEPOT_CDP_ENDPOINT` is set (it ran the HTTP route whenever `HOMEDEPOT_PROXY` was set).
- Docs: the README has new *Requirements and access* and *Verification* sections, and states access with dates: a datacentre address was refused on HTTP and Playwright (2026-12-11), the canary's residential exits were refused over HTTP (2026-12-07), and no path has served content since 2026-10-15. Statements that presented the HTTP path and the remote browser as currently working are dated to their September 2026 measurements.
- Docs: the Scraping Browser API was re-measured on 2026-12-13 with a US exit and refused (Akamai's refusal page, exit 3); the README now says there is no working path as of that date.
- CI only: the offline-checks job runs on `ubuntu-24.04` instead of `ubuntu-latest`, which moved to Ubuntu 26.04, where `actions/setup-python` has no Python 3.9 build. 3.9 stays the supported floor.
- Docker: the image installs `libatomic1` before Playwright. Recent Playwright releases' Node driver needs it to run `playwright install` at all, and the slim base image does not ship it, so the image build failed.
- CI only: the scheduled canary now starts at 04:47 UTC (Mondays) instead of 06:17, so canaries that share one Scraping Browser profile no longer start at the same time and lock each other out.
- A proxy `402` (traffic/balance exhausted) is handled like a `407` in
  `http_scraper.py` and `catalog_walk.py`: exit 5, never retried or rotated.
  With `--http-client requests` a gateway `407`/`402` used to be retried as a
  transport error; it now stops on the first request too. On a refusal
  before any row, `http_scraper.py` writes only
  `<out>.latest_attempt.meta.json` (`status: failed`,
  `stop_reason: proxy_auth_failed`), even with `--allow-empty`.

- CI only: on the proxy route the canary mints six session-pinned exits from
  `HOMEDEPOT_PROXY` (`--proxy-sessions 6 --proxy-shuffle
  --proxy-block-retries 5`). On one exit, a 403 to that address ended the run
  at page 1 with nothing to rotate to (2026-11-05).
- CI only: the canary bills a paid route (`HOMEDEPOT_PROXY` or
  `HOMEDEPOT_CDP_ENDPOINT`), so it now runs weekly (Mondays 06:17 UTC) instead of
  daily; a manual dispatch still runs it.

### Fixed

- The secret scanner (`tools/scan_secrets.py`, run by the git hooks and the smoke test) also recognises a Scraping Browser login in the shape the 2Captcha dashboard gives, `LOGIN-country-xx-pid-ID`. It knew only the older login shape with a `-zone-` segment, so a dashboard login written outside a credentialled URL went unflagged. `.env.example`, the placeholder note in `env_config.py` and the scanner's own comment show the Browser API endpoint as the dashboard gives it, `ws://{login}-country-{cc}-pid-{profileId}:{password}@cb.2captcha.com:9222`, without a `-zone-` segment. - A browser that closes mid-run (a Scraping Browser session ending, a local Chromium crashing) no longer crashes the run or throws away its rows. > Behaviour change: Playwright runs now exit **6** (partial, the rows gathered before it written) or **5** (no row yet) instead of **1** (crash).

  Playwright's `TargetClosedError` from the readiness wait escaped as a crash. All three engines now raise the transport error for a closed browser from their page reads (and Playwright's waits), so the existing partial-run path applies; Selenium and pyppeteer no longer read a dead browser as a page still loading until the timeout, and pyppeteer's page reads are bounded (15 s) so a browser that died between calls cannot hang the run. A page that is only navigating is still waited out as before. Under Selenium, chromedriver itself dying (every page read failing with `MaxRetryError` on the local `/session/…` call) is recognised the same way instead of reading as an empty page.
- Proxy traffic meter: Selenium and Puppeteer no longer count requests that never leave the browser. Chrome's new-tab page loads `chrome://` scripts (about 2.8 MB, seen through a stub proxy) that were reported as finished loads and added to `proxy_bytes`, enough to bring a run noticeably closer to `--proxy-budget-mb`. Only `http(s)` requests and responses are counted now.

## [1.1.0] — 2026-10-15

> **Behaviour changes.** Exit codes: a run whose content was never obtained —
> no answer from the site over plain HTTP, an empty document from a browser
> navigation, a page that lists products but parsed to none — now exits **5**
> (it was 3, or 4). A transport fault AFTER some pages gave rows now writes
> those rows and exits **6** (the browser engines used to discard them and
> exit 5). A URL that is not a homedepot.com host, or no URL at all, now exits
> **2** (it was 1). Output files now take their mode from the umask, or keep
> an existing file's mode, instead of always being **0600**. CSV cells that a
> spreadsheet would execute now start with `'`. The canary now FAILS when no
> exit secret is set, instead of skipping green.

### Fixed

- **The paid captcha rung could not run.** `browser_bridge` called a solver
  function that does not exist and swallowed the error, so a detected
  reCAPTCHA was never solved. It now reconciles the page's static and live
  detections, buys at most ONE solve per page (an allowance checked before
  the purchase and never reset), and buys only what it can use: the engine
  must be able to inject the token, and reCAPTCHA Enterprise — not
  implemented here — is never paid for. No widget has been seen on this site;
  this is the path for when one appears.
- **`http_scraper.py` reported a dead connection or proxy as blocked (exit
  3).** It now reports exit 5, or 6 after earlier rows. A refused proxy
  credential on page N keeps the rows from pages before it.
- **`http_scraper.py` asked a refusing exit the same question again** when
  there was no other exit to move to. A 403 or the interstitial without a
  pool now ends that page after one request.
- **The browser engines lost rows on a transport fault** after page 1, and
  wrote no `.latest_attempt.meta.json`. Both are written now. An unexpected
  exception in our own code is a crash (exit 1), not a "remote error".
- **An empty document** (a navigation that produced nothing) has its own
  message and exit 5, instead of reading as Akamai's refusal.
- **A served listing that parses to zero rows** is reported as a parser
  failure (`stop_reason: parser_found_nothing`), not as an empty category.
- **`finish_run` mapped any unknown reason with zero rows to "empty
  catalogue".** Only a complete run, a hub or an empty listing is exit 4 now.
- **A typed `--category-url` lost to `HOMEDEPOT_URL` in `.env`.** What you
  type wins.
- **Outputs were always 0600.** New files follow the umask; an existing file
  keeps its mode.
- **CSV formula cells.** Strings beginning `=`, `+`, `-`, `@`, tab, CR or LF
  get a leading apostrophe in the CSV only, after list cells are joined;
  numbers and the JSON are untouched. The sidecar records
  `csv_cells_escaped`.
- **`scraper_api_client.py` crashed on the API's response**: it read the
  target status from `status`, which is the API's verdict string. It now
  reads `http_code`, masks the `x-debug` header before logging it, keeps
  earlier rows when a later call fails, and validates `--pages`, `--delay`
  and `--timeout`.
- **`diff_runs.py` tracked columns this repo does not have** and missed
  `store_quantity` and `local_delivery_quantity`. It now tracks this repo's
  own columns and refuses to compare runs that priced different stores; every
  run records its `scope.store_id`.
- **The secret scan read tracked files only.** It now also reads untracked
  files that are not ignored, skips virtualenvs by their `pyvenv.cfg`, and
  says how many files it read.
- **`--dump-html` files were not ignored** (`x_p1.html`); they are now.
- **The README listed `--fingerprint` for two browser engines** that have no
  such flag. The row is gone.
- Contributor docs, issue templates, ignore files, `page_flow.py` and
  `output_writer.py` described another site's catalogue; they describe Home
  Depot's now. Unused policy helpers in `page_flow.py` were removed.

### Changed

- **The canary runs the engine that can work from a runner, and fails when it
  cannot.** With `HOMEDEPOT_PROXY` it runs `http_scraper.py`; with
  `HOMEDEPOT_CDP_ENDPOINT`, Playwright over CDP; with neither, it fails and
  names both. Exit 3, 4, 5 or 6 fails it, and the row floor, core fields and
  pagination are asserted by `ci_checks.py --run-check`.

## [1.0.0] — 2026-09-23

First release. Every number below was measured against the live site, not
inherited.

### Transports

- **`http_scraper.py`** — plain HTTP, and the cheapest path that works here.
  It shells out to system `curl` rather than using `requests`, because that is
  what was measured to work: on the same six session-pinned exits, same
  headers, same minute, curl returned content on 4 and `python-requests` was
  refused on all 6. `httpx` and `curl_cffi` on seven impersonation profiles
  were refused too. Which part of the handshake is scored has not been
  isolated, and nothing here claims otherwise. The proxy is passed to curl on
  stdin via `--config -`, never as `--proxy`, because `ps` reads argv.
- **`playwright_scraper.py`** — the primary browser engine, and over
  `--cdp-endpoint` the transport measured to clear Akamai's interstitial every
  time. It arms the Scraping Browser's own `Captcha.setAutoSolve` on every CDP
  connection and records whether it fired.
- **`selenium_scraper.py`**, **`puppeteer_scraper.py`** — parity engines over
  one shared `browser_bridge.py`, so the challenge ladder, pagination and exit
  codes cannot drift between them.
- **`scraper_api_client.py`** — the browserless 2Captcha Scraper API rung.
- **`catalog_walk.py`** — sitemap discovery. `PLP_CORE_TAX-0.xml` alone holds
  5,304 leaf category URLs, so no crawling is needed to find targets.

### Extraction

- The listing grid comes out of the page's own `window.__APOLLO_STATE__`
  (`base-searchNav-<itemId>` nodes); a product page comes out of its JSON-LD
  `Product` block merged with its Apollo node, because neither is complete
  alone. The JSON-LD on a *listing* page is `FAQPage` + `BreadcrumbList` and
  carries no products at all.
- Products are scoped to the `products(...)` ref list of the model whose
  `metadata.contentType` is `plppage`. A category hub carries 24 `BaseProduct`
  nodes and the **home page** carries 22 — all recommendation carousels, and
  collecting them would return real product data attached to the wrong
  question.
- Seven page states (`content`, `product`, `hub`, `empty`, `challenge`,
  `blocked`, `captcha`), classified correctly **with and without** an HTTP
  status code — Selenium and pyppeteer have no response object to ask.
- `store_id` / `store_name` / `store_postal_code` on every row and in the run
  sidecar: Home Depot prices per location, and a price without its store is
  not a fact.
- `store_quantity` and `local_delivery_quantity` are kept apart. They are two
  pools — the shelf, and what a local same-day delivery can draw on — and they
  disagree (3 vs 23, 2 vs 14, 6 vs 11 across one page, pickup ≤ delivery on
  every row).
- Pagination is `?Nao=<offset>`, step 12. A run terminates on "this page added
  no new sku", never on arithmetic over the page's own `totalProducts`, which
  is live inventory and was measured moving 144 → 143 in four minutes.

### Output

- One row per `itemId`, same field order in JSON and CSV, with a run-metadata
  sidecar. `sku` is the item id from the URL, not the JSON-LD `sku` field —
  that one is the store sku and lives in `store_sku`.
- Exit codes `0` ok · `1` crash · `2` bad usage · `3` blocked · `4` zero
  products · `5` remote/transport error · `6` partial. `3` and `5` are kept
  distinct: a navigation timeout, a locked Scraping Browser profile and a
  proxy credential returning HTTP 407 are all **our** plumbing failing, not
  the site refusing us, and reporting them as `3` sends the reader to the
  anti-bot problem when the answer is elsewhere.
- A run that finds nothing writes nothing. `<out>.latest_attempt.meta.json` is
  written on **every** run whatever the outcome, beside the `<out>.meta.json`
  that describes the dataset — without it a blocked run leaves yesterday's
  `status: complete` sidecar beside yesterday's data.
- All output writes are atomic: temp file in the same directory, `fsync`,
  `os.replace`.

### What the site actually does

- **A US residential exit is necessary and not sufficient.** From a non-US
  address every URL answers 403, `robots.txt` included; from a US address a
  bare user agent still gets 403.
- **Three refusal shapes**, and they want different responses: Akamai's
  address refusal (403, 367 b), Home Depot's own branded error page (403,
  2,410 b, no vendor marker anywhere in it), and Akamai's behavioural
  interstitial — which arrives with **HTTP 200**, so a status check reports it
  as a successful fetch of an empty page.
- **A vanilla Playwright Chromium is refused outright**, 10 of 10 paired
  trials, headless and headful alike. It is never even offered the
  interstitial, while `curl` through the identical exit got 200 on 9 of 10.
  The anti-detect browser is doing load-bearing work here.
- **There is no reCAPTCHA v3 on any page this scraper touches.** Three
  sitekeys sit in the global config blob on every page; an anchor probe with a
  bogus control key shows all three are **v2 checkbox**, and no widget renders
  on a listing or product page.

### Verified

- **10 browser iterations** over the Scraping Browser: 10 of 10 completed
  without error, 176 rows, **0 of 16 invariants violated**. Four repeats of
  one category returned an identical sku set with zero drift in any stable
  field, and those rows matched `sample_output.json` — cut from the *curl*
  transport — on all 24 skus with zero field and zero price differences.
- **Transport parity**: the same category through the browser and through the
  curl-backed HTTP client produced 35 rows each, the same sku set, and zero
  differing fields, including the inventory columns.
- **The auto-solve rung arms and has nothing to do**: `Captcha.setAutoSolve`
  accepted 10/10, **zero** Captcha CDP events, and the one interstitial met
  cleared to content with no solver involvement. The interstitial is satisfied
  by a real browser running its sensor JavaScript, not by a solve.
- **Two targets that must NOT produce a full page did not**: a category hub
  returned 0 rows despite carrying carousel products, and a short category
  returned 7 rows and stopped when page 2 came back empty.
- **524 offline checks**, fixtures cut from real captures and scrubbed of
  session material with a pattern guard for the next one.
- **The Docker image builds and runs**: entrypoint works, Chromium launches
  inside it, all 13 modules importable, and no `.env`, test suite, fixtures or
  `.git` shipped.
- **Both parity engines exercised** in their own virtualenvs — `pip check`
  clean, suite green with that engine's group not skipped, documented guards
  asserted.

### Secret hygiene

- `tools/scan_secrets.py` — one scanner, four scopes (`--staged`,
  `--worktree`, `--range`, `--history`), shared by the git hooks and by CI so
  what your machine enforces and what CI enforces cannot drift apart.
- `.githooks/pre-commit` and `.githooks/pre-push`, installed by
  `tools/install_hooks.sh` through `core.hooksPath` so they are versioned — a
  hook living only in `.git/hooks` protects exactly one clone.
- The scanner refuses a file on several independent grounds: a `.env` variant
  by name, a backup/key-shaped suffix, a 32-hex key, a proxy login shape and a
  Scraping Browser login shape. It stays silent on this repo's own
  documentation templates, because a check that is always red gets switched
  off.
- `.gitignore` covers `.env.*` and `*.bak`, not just the exact name `.env`.

These exist because they were needed: a `.env` backup with three live
credentials was committed during development. The guards that existed then
both failed — `.gitignore` matched the exact name only, and the secret check
walked a list of extensions that did not include `.bak`, so it reported
"nothing credential-shaped" in the commit that carried the keys. Both were
also CI-time checks, which is too late by definition. The regression test
reconstructs that file's shape and asserts it is caught on every ground
separately.

### Known and deliberate

- `availability` is null on product pages. Neither source publishes it there;
  the listing path does. Pinned by a test so a future change is a decision
  rather than a surprise.
- `selenium_scraper.py` and `puppeteer_scraper.py` have not been run against
  the live site.
- `scraper_api_client.py` has not been run.
- The canary has not been dispatched. A GitHub runner is a datacentre address,
  which this edge refuses, so it is written to skip with a `::notice::` when
  the proxy secret is absent; that skip path has not been exercised.
- Every measurement is from one store (121, Cumberland GA). Per-store price
  variation is real and has not been sampled.

[1.1.0]: https://github.com/2scraper/homedepot-scraper/releases/tag/v1.1.0
[1.0.0]: https://github.com/2scraper/homedepot-scraper/releases/tag/v1.0.0
