"""Run against an isolated workspace. Creates a real sample run."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    p = browser.new_page(viewport=dict(width=1330, height=880))
    p.on("pageerror", lambda err: print("ERROR", err))
    p.goto(os.getenv("APP_URL", "http://127.0.0.1:8000"))
    p.get_by_label("Operator key").fill(os.environ["OPERATOR_KEY"])
    p.get_by_text("Open workspace").click()
    p.get_by_text("Run task", exact=True).click()
    p.get_by_text("2 matching products").wait_for(timeout=60000)
    p.get_by_role("img", name="Depot at the selected step").wait_for()
    with p.expect_download() as dl:
        p.get_by_text("Download CSV").click()
    assert "KB-101" in dl.value.path().read_text()
    p.get_by_text("← Run desk").click()
    p.get_by_text("Restock form").click()
    p.get_by_text("Run task", exact=True).click()
    p.get_by_text("Reject", exact=True).click()
    p.get_by_text("Rejected", exact=True).wait_for()
    p.get_by_text("← Run desk").click()
    for w in [1330, 390]:
        p.set_viewport_size(dict(width=w, height=880))
        p.evaluate("document.fonts.ready")
        p.screenshot(path=f"/tmp/desk{w}.png")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.set_viewport_size(dict(width=1330, height=880))
    p.get_by_role("button", name="Workflow builder").click()
    p.get_by_text("Save template", exact=True).click()
    p.get_by_text("Template saved").wait_for()
    p.get_by_text("Send for review").click()
    p.get_by_text("Approve", exact=True).click()
    p.get_by_text("2 steps completed").wait_for(timeout=60000)
    p.get_by_text("← Workflow builder").click()
    p.get_by_role("button", name="Models", exact=True).click()
    p.get_by_text("XGBoost", exact=True).wait_for()
    browser.close()
    print("Desktop, mobile, login, export, review and rejection passed")
