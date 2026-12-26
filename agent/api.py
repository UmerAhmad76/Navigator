import asyncio
import csv
import io
import json
import logging
import time
import psycopg
import os
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, BaseModel, Field

from .browser import CODES
from .db import db, log
from .repository import audit, history
from .security import admin, auth, authenticate, limit, router
from .service import review, submit
from .train import MODEL, joblib, parse
from .workflow import SITES, Flow

app = FastAPI(title="Navigator", version="2")
app.include_router(router)
api = APIRouter(prefix="/api", dependencies=[Depends(auth)])
clf, _ = joblib.load(MODEL)
requests = Counter("navigator_requests", "HTTP responses", ["status"])
if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    from .telemetry import instrument

    instrument(app)


logger = logging.getLogger("uvicorn.error")


@app.exception_handler(psycopg.OperationalError)
async def unavailable(request: Request, exc: Exception):
    logger.error(
        json.dumps({"event": "database_unavailable", "type": type(exc).__name__})
    )
    return Response(
        '{"detail":"Database unavailable"}',
        status_code=503,
        media_type="application/json",
    )


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method != "GET" and (
        request.headers.get("x-navigator") != "local"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
    ):
        return Response(status_code=403)
    started = time.monotonic()
    res = await call_next(request)
    if request.url.path.startswith("/api/") and (
        request.method != "GET" or res.status_code >= 400
    ):
        logger.info(
            json.dumps(
                {
                    "route": getattr(request.scope.get("route"), "path", None),
                    "status": res.status_code,
                    "ms": round(1000 * (time.monotonic() - started)),
                }
            )
        )
    requests.labels(str(res.status_code)).inc()
    res.headers.update(
        {
            "X-Frame-Options": "DENY",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    return res


@app.get("/health")
def health():
    with db() as c:
        c.execute("select 1 from accounts limit 1")
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class Submission(BaseModel):
    token: UUID | None = None
    due: AwareDatetime | None = None


class Task(Submission):
    instruction: str = Field(min_length=3, max_length=180)
    changed: bool = False


class Workflow(Submission, Flow):
    pass


@api.post("/runs")
def create(data: Task, u=Depends(auth)):
    try:
        plan = parse(data.instruction, clf)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if "sku" in plan and plan["sku"] not in CODES:
        raise HTTPException(422, "Choose " + ", ".join(CODES))
    with db() as c:
        return submit(c, u, data.instruction, plan, data.changed, data.token, data.due)


@api.post("/workflows")
def create_flow(data: Workflow, u=Depends(auth)):
    with db() as c:
        return submit(
            c,
            u,
            data.name,
            Flow(**data.model_dump()).plan(),
            token=data.token,
            due=data.due,
        )


@api.post("/templates")
def save(data: Flow, u=Depends(auth)):
    with db() as c:
        c.execute(
            "insert into templates values(%s,%s,%s) on conflict(tenant,name) do update set plan=excluded.plan",
            (u["tenant"], data.name, Jsonb(data.model_dump())),
        )
        audit(c, u, "Saved " + data.name)
    return True


@api.get("/runs")
def runs(u=Depends(auth)):
    with db() as c:
        return dict(runs=history(u["tenant"]), review=review(c, u["tenant"]))


@api.get("/workspace")
def workspace(u=Depends(auth)):
    t = u["tenant"]
    with db() as c:
        rules = {
            r["name"]: r for r in c.execute("select * from sites where tenant=%s", (t,))
        }
        return dict(
            user={k: u[k] for k in ("name", "tenant", "role", "mfa")},
            accounts=c.execute(
                "select name,role,otp is not null as mfa from accounts where tenant=%s order by name",
                (t,),
            ).fetchall()
            if u["role"] == "admin"
            else [],
            sites=[
                dict(
                    name=k,
                    url=v,
                    enabled=rules.get(k, {}).get("enabled", True),
                    writes=rules.get(k, {}).get("writes", k == "Depot"),
                )
                for k, v in SITES.items()
            ],
            templates=[
                r["plan"]
                for r in c.execute(
                    "select plan from templates where tenant=%s order by name", (t,)
                )
            ],
            stats=c.execute(
                "select status,count(*) as total,avg(extract(epoch from finished-started)) as seconds from runs where tenant=%s group by status",
                (t,),
            ).fetchall(),
            reports=c.execute(
                "select * from evaluations where tenant=%s order by id desc limit 5",
                (t,),
            ).fetchall(),
            models=json.loads(MODEL.with_suffix(".json").read_text())
            if MODEL.with_suffix(".json").exists()
            else None,
        )


@api.post("/benchmark")
def evaluate(u=Depends(admin)):
    from .worker import benchmark

    limit("benchmark" + u["tenant"], 2)
    with db() as c:
        from .service import permitted

        if not permitted(c, u["tenant"], {"intent": "request"}) or review(
            c, u["tenant"]
        ):
            raise HTTPException(
                403, "Benchmark requires Depot interactions and automatic exports"
            )
        audit(c, u, "Requested Depot simulation benchmark")
    benchmark.delay(u["tenant"])
    return True


class Rule(BaseModel):
    name: str
    enabled: bool
    writes: bool


@api.post("/sites")
def site(data: Rule, u=Depends(admin)):
    if data.name not in SITES:
        raise HTTPException(404)
    with db() as c:
        c.execute(
            "insert into sites values(%s,%s,%s,%s) on conflict(tenant,name) do update set enabled=excluded.enabled,writes=excluded.writes",
            (u["tenant"], data.name, data.enabled, data.writes),
        )
        audit(c, u, data.model_dump_json())
    return True


@api.post("/policy")
def policy(review: bool, u=Depends(admin)):
    with db() as c:
        c.execute(
            "insert into rules values(%s,%s) on conflict(tenant) do update set review=excluded.review",
            (u["tenant"], review),
        )
        if u["tenant"] == "local":
            c.execute("update policy set review_exports=%s where id=1", (review,))
        audit(c, u, f"Export approval {review}")
    return True


@api.post("/runs/{rid}/{decision}")
def decide(rid: int, decision: str, u=Depends(auth)):
    state = {"approve": "Queued", "reject": "Rejected", "cancel": "Cancelled"}.get(
        decision
    )
    if not state:
        raise HTTPException(400)
    with db() as c:
        if not c.execute(
            """update runs set approved=%s,status=%s,finished=case when %s='Queued' then null else now() end
        where id=%s and tenant=%s and ((%s and status in ('Queued','Running','Review')) or
        (status='Review' and created>now()-interval '30 minutes'))""",
            (
                decision == "approve",
                state,
                state,
                rid,
                u["tenant"],
                decision == "cancel",
            ),
        ).rowcount:
            raise HTTPException(409, "Expired or already decided")
        log(c, rid, state + " by " + u["name"])
        audit(c, u, f"{decision} #{rid}")
    return True


@api.get("/events/{rid}")
def events(rid: int, u=Depends(auth)):
    with db() as c:
        return c.execute(
            "select e.id,label,at,frame is not null as capture from events e join runs r on r.id=e.run_id where run_id=%s and tenant=%s order by e.id",
            (rid, u["tenant"]),
        ).fetchall()


@app.websocket("/live/{rid}")
async def live(ws: WebSocket, rid: int):
    if ws.headers.get("origin") not in [
        "http://" + ws.headers["host"],
        "https://" + ws.headers["host"],
    ]:
        return await ws.close(code=1008)
    await ws.accept()
    last = -1
    try:
        while True:
            user = await asyncio.to_thread(authenticate, ws.cookies.get("nav"))
            data = await asyncio.to_thread(events, rid, user)
            if len(data) != last:
                await ws.send_text(json.dumps(data, default=str))
                last = len(data)
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=1)
            except TimeoutError:
                pass
    except (WebSocketDisconnect, HTTPException):
        return


@api.get("/frames/{eid}")
def frame(eid: int, u=Depends(auth)):
    with db() as c:
        row = c.execute(
            "select frame from events e join runs r on r.id=e.run_id where e.id=%s and frame is not null and tenant=%s",
            (eid, u["tenant"]),
        ).fetchone()
        if not row:
            raise HTTPException(404)
        return Response(bytes(row["frame"]), media_type="image/jpeg")


@api.get("/csv/{rid}")
def export(rid: int, u=Depends(auth)):
    with db() as c:
        row = c.execute(
            "select result from runs where id=%s and tenant=%s and status='Done' and plan->>'intent'='inventory'",
            (rid, u["tenant"]),
        ).fetchone()
        if not row:
            raise HTTPException(404)
        buf = io.StringIO()
        csv.writer(buf).writerows([["SKU", "Product", "Units"], *row["result"]["rows"]])
        return Response(
            buf.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=inventory-{rid}.csv"
            },
        )


app.include_router(api)
app.mount("/", StaticFiles(directory="web/dist", html=True, check_dir=False))
