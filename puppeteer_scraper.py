#!/usr/bin/env python3
"""homedepot.com scraper — pyppeteer engine.

Behaves identically to `playwright_scraper.py`. **pyppeteer is effectively
unmaintained** and its own README points at Playwright; it is kept for parity
with the rest of this family and should not be anyone's first choice.

Unlike Selenium it CAN use an authenticated Scraping Browser endpoint:
`browserWSEndpoint` takes a full `ws://user:pass@host:port` and authenticates
on the WebSocket upgrade.

    python3 puppeteer_scraper.py \
        --url https://www.homedepot.com/b/Tools-Power-Tools-Saws-Miter-Saws/N-5yc1vZc2d7 \
        --pages 3
"""

from __future__ import annotations

import asyncio
import os
import platform
import subprocess
import sys

import browser_bridge
import captcha_solver
import proxy_meter
import proxy_pool

# Module level — see selenium_scraper.py.
from pyppeteer import connect, launch


# Reading the page is quick; past this the browser is asked whether it is
# still there.
READ_TIMEOUT_S = 15


class PuppeteerDriver:
    name = "pyppeteer"

    def __init__(self, args):
        self.args = args
        self._loop = None
        self._browser = None
        self._page = None
        self.media_blocked = False

    def _run(self, coro):
        return self._loop.run_until_complete(coro)

    def start(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        if self.args.cdp_endpoint:
            try:
                self._browser = self._run(connect(
                    browserWSEndpoint=self.args.cdp_endpoint))
            except Exception as exc:
                raise browser_bridge.BridgeError(
                    "could not connect over CDP: %s: %s"
                    % (type(exc).__name__,
                       browser_bridge.mask_text(str(exc)))) from None
        else:
            options = {"headless": self.args.headless, "args": ["--lang=en-US"]}
            pool = proxy_pool.from_args(self.args)
            credentials = None
            if pool:
                bare, user, password = _split(pool.current)
                options["args"].append("--proxy-server=%s" % bare)
                if user:
                    credentials = {"username": user, "password": password}
            chromium_path = getattr(self.args, "chromium_path", None)
            if chromium_path:
                options["executablePath"] = chromium_path
            else:
                _check_bundled_chromium()
            try:
                self._browser = self._run(launch(**options))
            except Exception as exc:  # noqa: BLE001 - pyppeteer raises several types
                raise browser_bridge.BridgeError(
                    "the browser did not start (%s: %s). %s"
                    % (type(exc).__name__,
                       browser_bridge.mask_text(str(exc)).strip() or "no reason given",
                       "Check --chromium-path." if chromium_path
                       else _NO_BUNDLED_CHROMIUM)) from None
            self._page = self._run(self._browser.newPage())
            if credentials:
                # Through CDP, never on the command line; see _answer_proxy_auth.
                self._run(_answer_proxy_auth(self._page, credentials["username"],
                                             credentials["password"]))
            if proxy_pool.should_block_media(self.args, proxy_in_use=bool(pool)):
                self._run(proxy_pool.pyppeteer_block_media(self._page))
                self.media_blocked = True
            if pool:
                self._run(proxy_meter.current().attach_pyppeteer(self._page))  # --proxy-budget-mb
        if self._page is None:
            self._page = self._run(self._browser.newPage())

    def navigate(self, url):
        response = self._run(self._page.goto(
            url, {"waitUntil": "domcontentloaded",
                  "timeout": self.args.timeout * 1000}))
        return response.status if response else None

    def _connected(self):
        conn = getattr(self._browser, "_connection", None)
        return bool(getattr(conn, "_connected", True))

    def _read(self, call, quiet):
        """A bounded page read: a dead browser is a BridgeError, a page that
        is only navigating gives `quiet` and is retried by the caller. With
        the browser killed between calls, an unbounded page.content() never
        settled and the run hung for good (measured 2026-11-27)."""
        try:
            return self._run(asyncio.wait_for(call(), READ_TIMEOUT_S))
        except Exception as exc:
            if browser_bridge.browser_gone(exc):
                raise browser_bridge.browser_closed_error(exc) from None
            if not self._connected():
                raise browser_bridge.BridgeError(
                    "the browser closed: the CDP connection dropped (%s)"
                    % type(exc).__name__) from None
            return quiet

    def content(self):
        return self._read(lambda: self._page.content(), "")

    def count(self, selector):
        found = self._read(lambda: self._page.querySelectorAll(selector), None)
        return 0 if found is None else len(found)

    def attr(self, selector, name):
        async def read():
            node = await self._page.querySelector(selector)
            if node is None:
                return None
            return await self._page.evaluate("(el, n) => el.getAttribute(n)", node, name)
        return self._read(read, None)

    # The paid captcha rung's two page operations. pyppeteer evaluates an
    # arrow function and passes extra arguments to it.
    def recaptcha_discovery(self):
        return self._run(self._page.evaluate(
            captcha_solver.RECAPTCHA_DISCOVERY_JS))

    def inject_captcha_token(self, token):
        return bool(self._run(self._page.evaluate(
            captcha_solver.INJECT_TOKEN_JS, token)))

    def sleep(self, ms):
        self._run(asyncio.sleep(ms / 1000.0))

    def stop(self):
        try:
            if self._browser is not None:
                if self.args.cdp_endpoint:
                    # A remote browser is not ours to close: disconnect, and
                    # let the Scraping Browser end its own session.
                    if self._page is not None:
                        self._run(self._page.close())
                    self._run(self._browser.disconnect())
                else:
                    self._run(self._browser.close())
        except Exception:
            pass
        finally:
            if self._loop is not None:
                self._drain()
                self._loop.close()

    def _drain(self):
        """Finish pyppeteer's background tasks on the loop before closing it.

        Its websocket reader and close handshake were still pending when the
        loop closed, and printed seven "Event loop is closed" / "Task was
        destroyed" tracebacks after every CDP run (2026-12-15)."""
        try:
            pending = [t for t in asyncio.all_tasks(self._loop) if not t.done()]
            for task in pending:
                task.cancel()
            if pending:
                self._loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True))
            self._loop.run_until_complete(self._loop.shutdown_asyncgens())
        except Exception:  # noqa: BLE001 - best effort at shutdown
            pass


def _split(url):
    """`(host:port, user, password)` for a proxy URL."""
    from urllib.parse import urlparse
    parts = urlparse(url or "")
    host = parts.hostname or ""
    if parts.port:
        host = "%s:%d" % (host, parts.port)
    scheme = parts.scheme or "http"
    return "%s://%s" % (scheme, host), parts.username, parts.password


_NO_BUNDLED_CHROMIUM = (
    "pyppeteer's own Chromium download is an old build that does not run "
    "everywhere (it is x86_64-only and exits at once on an arm64 Mac); point "
    "--chromium-path at an installed Chrome or Chromium, e.g. the one "
    "`playwright install chromium` downloads.")


def _is_x86_64_on_arm64_mac(exe: str) -> bool:
    """True for an x86_64-only Mach-O on an arm64 Mac.

    pyppeteer downloads such a build there (r1181205). It answers `--version`
    under Rosetta but closes at once when launched, after a 30 s wait and with
    an empty reason (2026-12-15), so `--version` alone does not tell.
    """
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return False
    try:
        with open(exe, "rb") as f:
            head = f.read(8)
    except OSError:
        return False
    # 64-bit Mach-O, little-endian magic, then cputype CPU_TYPE_X86_64.
    return head[:4] == b"\xcf\xfa\xed\xfe" and head[4:8] == b"\x07\x00\x00\x01"


def _check_bundled_chromium() -> None:
    """Refuse pyppeteer's downloaded Chromium up front when it cannot run.

    A Chromium not downloaded yet is left to `launch()`, which downloads it.
    """
    try:
        from pyppeteer.chromium_downloader import chromium_executable
        exe = str(chromium_executable())
    except Exception:  # noqa: BLE001 - layout differs between pyppeteer versions
        return
    if not os.path.exists(exe):
        return
    if _is_x86_64_on_arm64_mac(exe):
        ok = False
    else:
        try:
            ok = subprocess.run([exe, "--version"], capture_output=True,
                                timeout=20).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
    if not ok:
        raise browser_bridge.BridgeError(
            "the browser did not start (pyppeteer's own Chromium at %s does "
            "not run here). %s" % (exe, _NO_BUNDLED_CHROMIUM))


async def _answer_proxy_auth(page, user: str, password: str):
    """Proxy credentials through CDP `Fetch.authRequired`.

    `page.authenticate` rides on Network.setRequestInterception, which
    Chrome 157+ removed, so with a current Chrome (--chromium-path) a proxy's
    407 went unanswered. The Fetch domain works on old and new builds.
    """
    client = page._client

    def paused(event):
        asyncio.ensure_future(client.send(
            "Fetch.continueRequest", {"requestId": event["requestId"]}))

    def auth(event):
        asyncio.ensure_future(client.send("Fetch.continueWithAuth", {
            "requestId": event["requestId"],
            "authChallengeResponse": {"response": "ProvideCredentials",
                                      "username": user,
                                      "password": password}}))

    client.on("Fetch.requestPaused", paused)
    client.on("Fetch.authRequired", auth)
    await client.send("Fetch.enable", {"handleAuthRequests": True,
                                       "patterns": [{"urlPattern": "*"}]})


def main(argv=None) -> int:
    parser = browser_bridge.build_parser(
        "Scrape homedepot.com with pyppeteer.")
    parser.add_argument(
        "--chromium-path", default=None,
        help="Chrome or Chromium binary to launch instead of pyppeteer's own "
             "download, which is x86_64-only and does not start on an arm64 "
             "Mac. Ignored with --cdp-endpoint.")
    args = browser_bridge.parse_args(parser, argv)
    return browser_bridge.run(args, PuppeteerDriver(args))


if __name__ == "__main__":
    sys.exit(main())
