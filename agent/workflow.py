"""Declarative, bounded workflows for operator-provisioned origins."""

import json
import os
import time
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError, sync_playwright
from pydantic import BaseModel, Field, model_validator

from .browser import SITE, launch, no_redirect
from .train import features

SITES = json.loads(
    os.getenv("SITES", json.dumps({"Depot": SITE, "Ledger": SITE + "/ledger.html"}))
)


class Step(BaseModel):
    op: Literal[
        "read",
        "table",
        "click",
        "fill",
        "select",
        "pages",
        "expect",
        "upload",
        "download",
    ]
    target: str = Field(min_length=1, max_length=100)
    value: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def valid(self):
        if self.op == "pages" and self.value not in list("12345"):
            raise ValueError("Use 1–5 pages")
        if self.op in ["expect", "select"] and not self.value:
            raise ValueError("Value required")
        return self


class Flow(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    site: str
    steps: list[Step] = Field(min_length=1, max_length=24)

    @model_validator(mode="after")
    def valid(self):
        if self.site not in SITES:
            raise ValueError("Unknown site")
        return self

    def plan(self):
        return dict(intent="workflow", origin=SITES[self.site], **self.model_dump())


def writes(plan):
    return plan["intent"] == "request" or any(
        s["op"] not in ["read", "expect", "table"] for s in plan.get("steps", [])
    )


def allowed(base, url, method, interactive):
    a, b = urlsplit(base), urlsplit(url)
    return (
        a.scheme in ("http", "https")
        and (a.scheme, a.netloc) == (b.scheme, b.netloc)
        and not b.username
        and method in (["GET", "HEAD", "POST"] if interactive else ["GET", "HEAD"])
    )


def resolve(page, target, op, rank, record):
    controls = op in ("click", "pages", "download")
    if controls:
        loc = page.get_by_role("button", name=target, exact=True).or_(
            page.get_by_role("link", name=target, exact=True)
        )
    elif op in ("fill", "select", "upload"):
        loc = page.get_by_label(target, exact=True)
    else:
        loc = page.get_by_label(target, exact=True).or_(
            page.get_by_text(target, exact=True)
        )
    try:
        loc.wait_for(state="attached" if op == "upload" else "visible", timeout=900)
        return loc
    except TimeoutError:
        if not controls:
            raise
    els = page.locator("button:visible,a:visible,[role=button]:visible")
    names = els.evaluate_all(
        "els=>els.slice(0,100).map(e=>e.getAttribute('aria-label')||e.innerText.trim())"
    )
    if not names:
        raise ValueError("No controls")
    scores = rank.predict_proba([features(target, x) for x in names])[:, 1]
    i = int(scores.argmax())
    if scores[i] < 0.8 or len(scores) > 1 and sorted(scores)[-2] > scores[i] - 0.25:
        raise ValueError("Ambiguous control")
    record("Recovered " + target + " as " + names[i][:100])
    return page.get_by_role("button", name=names[i], exact=True).or_(
        page.get_by_role("link", name=names[i], exact=True)
    )


def workflow(plan, rank, emit, approved, guard, start=0, output=None):
    base = SITES[plan["site"]]
    interactive = writes(plan)
    if not approved or base != plan["origin"]:
        raise PermissionError("Approval or origin mismatch")
    output = list(output or [])
    with sync_playwright() as pw:
        browser = launch(pw)
        ctx = browser.new_context(
            service_workers="block", viewport={"width": 1100, "height": 740}
        )
        ctx.route(
            "**/*",
            lambda r: (
                no_redirect(r)
                if allowed(base, r.request.url, r.request.method, interactive)
                else r.abort()
            ),
        )
        ctx.route_web_socket("**/*", lambda ws: ws.close())
        page = ctx.new_page()
        page.set_default_timeout(4500)

        def record(label):
            emit(
                label,
                page.screenshot(
                    type="jpeg", quality=68, mask=[page.locator("input[type=password]")]
                ),
            )

        def table():
            return page.locator("table tr").evaluate_all(
                "rs=>rs.slice(0,200).map(r=>Array.from(r.cells).slice(0,20).map(c=>c.innerText.slice(0,500)))"
            )

        for attempt in range(3):
            guard()
            try:
                response = page.goto(base, wait_until="domcontentloaded")
                if response and response.ok:
                    break
            except TimeoutError:
                pass
            time.sleep(0.2 * 2**attempt)
        else:
            raise ValueError("Site unavailable")
        record("Opened " + plan["site"])
        for i, s in enumerate(plan["steps"][start:], start):
            guard()
            op, t, v = s["op"], s["target"], s["value"]

            def locate():
                return resolve(page, t, op, rank, record)

            if op == "pages":
                for n in range(int(v)):
                    guard()
                    before = table()
                    if not before:
                        raise ValueError("No table")
                    output.append(before)
                    if n + 1 == int(v) or locate().is_disabled():
                        break
                    locate().click()
                    for _ in range(30):
                        if table() != before:
                            break
                        page.wait_for_timeout(100)
                    else:
                        raise ValueError("Pagination stalled")
            elif op == "table":
                loc = page.get_by_role("table", name=t, exact=True)
                loc.wait_for()
                output.append(
                    loc.locator("tr").evaluate_all(
                        "rs=>rs.slice(0,200).map(r=>Array.from(r.cells).slice(0,20).map(c=>c.innerText.slice(0,500)))"
                    )
                )
            else:
                loc = locate()
                if op == "read":
                    output.append(loc.inner_text()[:8000])
                elif op == "expect":
                    from playwright.sync_api import expect

                    expect(loc).to_contain_text(v)
                elif op == "click":
                    loc.click()
                elif op == "fill":
                    loc.fill(v)
                elif op == "select":
                    loc.select_option(v)
                elif op == "upload":
                    loc.set_input_files(
                        dict(name="input.txt", mimeType="text/plain", buffer=v.encode())
                    )
                elif op == "download":
                    with page.expect_download() as dl:
                        loc.click()
                    with TemporaryDirectory() as folder:
                        path = Path(folder) / "output"
                        dl.value.save_as(path)
                        if path.stat().st_size > 65536:
                            raise ValueError("File too large")
                        output.append(path.read_text(encoding="utf8"))
            if len(json.dumps(output)) > 500000:
                raise ValueError("Output limit exceeded")
            guard(i + 1, output)
            record(f"{i + 1}. {op} · {t}")
        ctx.close()
        browser.close()
    return dict(message=f"{len(plan['steps'])} steps completed", output=output)
