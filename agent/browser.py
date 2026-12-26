import os
import time

from playwright.sync_api import TimeoutError, sync_playwright

from .train import features

SITE = os.getenv("PORTAL", "http://127.0.0.1:8899")
CODES = ["KB-101", "MS-202", "ST-303", "CB-404"]


def launch(pw):
    if endpoint := os.getenv("BROWSER_ENDPOINT"):
        return pw.chromium.connect(endpoint, timeout=12000)
    return pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"),
        chromium_sandbox=os.getenv("CHROMIUM_SANDBOX") == "1",
        args=["--disable-dev-shm-usage"],
    )


def no_redirect(route):
    response = route.fetch(max_redirects=0, timeout=5000)
    if 300 <= response.status < 400:
        route.abort()
    else:
        route.fulfill(response=response)
    response.dispose()


def execute(plan, rank, emit, changed=False, approved=False):
    kind = plan["intent"]
    if kind == "request" and not approved:
        raise PermissionError("Approval required")
    url = SITE + "/index.html" + ("?changed" if changed else "")
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(
            viewport={"width": 960, "height": 620}, service_workers="block"
        )
        page.set_default_timeout(3500)
        page.context.route_web_socket("**/*", lambda ws: ws.close())
        page.context.route(
            "**/*",
            lambda r: (
                no_redirect(r)
                if r.request.url == url and r.request.method == "GET"
                else r.abort()
            ),
        )

        def record(label):
            emit(label, page.screenshot(type="jpeg", quality=80))

        def click(name):
            el = page.get_by_role("button", name=name, exact=True)
            try:
                el.wait_for(timeout=450)
            except TimeoutError:
                controls = page.get_by_role("button")
                labels = controls.all_inner_texts()
                if not labels:
                    raise ValueError("No visible controls")
                scores = sorted(
                    [
                        (float(rank.predict_proba([features(name, x)])[0, 1]), i)
                        for i, x in enumerate(labels)
                    ],
                    reverse=True,
                )
                score, i = scores[0]
                if score < 0.8 or len(scores) > 1 and score - scores[1][0] < 0.25:
                    raise ValueError("Ambiguous control")
                el = page.get_by_role("button", name=labels[i], exact=True)
                record(f"Recovered “{name}” as “{labels[i]}”")
            el.click()
            record(name)

        for attempt in range(3):
            try:
                resp = page.goto(url)
                if resp and resp.ok:
                    break
            except Exception:
                if attempt == 2:
                    raise
            time.sleep(0.25 * 2**attempt)
        else:
            raise ValueError("Portal unavailable")
        record("Opened Depot")
        if kind == "inventory":
            click("Browse inventory")
            page.get_by_label("Stock below").fill(str(plan["threshold"]))
            click("Apply filter")
            rows = page.locator("tbody tr").evaluate_all(
                "rs=>rs.map(r=>Array.from(r.cells,c=>c.innerText))"
            )
            if any(int(r[2]) >= plan["threshold"] for r in rows):
                raise ValueError("Filter mismatch")
            result = {"message": f"{len(rows)} matching products", "rows": rows}
        elif kind == "summary":
            click("View totals")
            result = {"message": page.locator("#totals").inner_text()}
            if "units" not in result["message"]:
                raise ValueError("Missing totals")
        elif kind == "request":
            click("New request")
            page.get_by_label("Product code").select_option(plan["sku"])
            page.get_by_label("Units").fill(str(plan["quantity"]))
            record("Filled approved fields")
            click("Submit request")
            receipt = page.locator("#receipt").inner_text()
            if receipt != f"Requested {plan['quantity']} × {plan['sku']}":
                raise ValueError("Unverified receipt")
            result = {"message": receipt}
        else:
            raise ValueError("Unknown task")
        record("Verified result")
        browser.close()
        return result
