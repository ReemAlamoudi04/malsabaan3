"""Chrome smoke test against an isolated Streamlit app with disposable data."""

from pathlib import Path
import base64
import tempfile
import secrets
import socket
import sqlite3
import shutil
import subprocess
import time
import sys
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(browser, url, db):
    ctx = browser.new_context()
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    ctx.set_default_timeout(10000)
    admin = ctx.new_page()
    admin.goto(url + "/?admin=1&admin_lang=en")
    field = admin.locator("input[type=password]").first
    field.fill("test-admin-passphrase")
    field.press("Enter")

    def open_page():
        tab = ctx.new_page()
        tab.goto(url)
        site = tab.frame_locator('iframe[title*="alsabaan_website"]')
        site.locator("#form").wait_for(state="attached")
        site.locator("body").evaluate("""async () => {
          for(let i=0;!hostNonce && i<150;i++)await new Promise(r=>setTimeout(r,50));
          if(!hostNonce || privacyPolicy.approved)throw Error('Unexpected form collection');
        }""")
        return tab, site

    def totals():
        with sqlite3.connect(db) as c:
            return c.execute("SELECT count(*),count(distinct visitor_hash) FROM visits").fetchone()

    def expect_count(n):
        for _ in range(150):
            if totals()[0] == n:
                return
            admin.wait_for_timeout(100)
        raise AssertionError(totals())

    admin.locator(".st-key-go_settings button").click()
    admin.get_by_label("Website WhatsApp and phone number").fill("٠٥٥١٢٣٤٥٦٧")
    admin.get_by_role("button", name="Save office settings").click()
    admin.get_by_text("Office settings saved").wait_for()
    tab, site = open_page()
    assert "phone=966551234567" in site.locator("#waBtn").get_attribute("href")
    assert site.locator('a[href="tel:+966551234567"]').count()
    assert not site.locator("body").evaluate("privacyPolicy.analyticsApproved")
    site.locator("#cookieAccept").click()
    tab.wait_for_timeout(600)
    assert totals() == (0, 0)
    admin.locator(".st-key-go_visits button").click()
    admin.get_by_text("Manage visit recording").click()
    admin.get_by_text("I reviewed the hosting", exact=False).click()
    admin.get_by_role("button", name="Enable recording").click()
    admin.get_by_text("Recording visits from consenting browsers.").wait_for()
    tab.reload()
    expect_count(1)
    tab.reload()
    site.locator("#form").wait_for(state="attached")
    site.locator("body").evaluate("""async () => {
        for(let i=0;(!visitQueued || inflight) && i<150;i++) await new Promise(r=>setTimeout(r,50));
        if(!visitQueued || inflight)throw Error('Reload did not finish');
    }""")
    assert totals() == (1, 1)
    new_tab, site = open_page()
    expect_count(2)
    assert totals() == (2, 1)
    site.locator("body").evaluate("localStorage.clear()")
    refused, site = open_page()
    site.locator("#cookieReject").click()
    refused.wait_for_timeout(800)
    assert totals() == (2, 1)
    site.locator("#cookieSettings").evaluate("e=>e.click()")
    site.locator("#cookieAccept").click()
    expect_count(3)
    assert totals() == (3, 2)
    admin.locator(".st-key-admin_refresh button").click()
    admin.get_by_text("Custom dates", exact=True).click()
    admin.locator(".st-key-visit_start input").wait_for()
    assert admin.locator(".totals dd").all_inner_texts()[:2] == ["3", "2"]
    if not admin.get_by_role("button", name="Pause recording").is_visible():
        admin.get_by_text("Manage visit recording").click()
    admin.get_by_role("button", name="Pause recording").click()
    admin.get_by_text("Recording is off.", exact=False).wait_for()
    _, site = open_page()
    assert not site.locator("body").evaluate("privacyPolicy.analyticsApproved")
    print("Verified WhatsApp, opt-in/out, pause, preview form disabled, custom dates, three visits / two browsers.")


def run():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        folder = Path(tmp)
        for pattern in ("*.py", "admin*.css"):
            for f in ROOT.glob(pattern):
                shutil.copy(f, folder)
        shutil.copytree(ROOT / "website", folder / "website")
        (folder / ".streamlit").mkdir()
        key = base64.b64encode(secrets.token_bytes(32)).decode()
        (folder / ".streamlit/secrets.toml").write_text(
            f'DATA_ENCRYPTION_KEY="{key}"\nADMIN_PASSWORD="test-admin-passphrase"\nPRIVACY_CONFIGURATION_APPROVED="false"\n'
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.headless=true",
                "--server.address=127.0.0.1",
                f"--server.port={port}",
                "--browser.gatherUsageStats=false",
            ],
            cwd=folder,
        )
        try:
            for _ in range(60):
                try:
                    urllib.request.urlopen(url, timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.2)
            browser = p.chromium.launch(channel="chrome")
            exercise(browser, url, folder / "data/preview.sqlite3")
            browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    run()
