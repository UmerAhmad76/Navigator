import json
import logging
import os
import time

from celery import Celery
from psycopg.types.json import Jsonb

from .browser import execute
from .db import db, log
from .service import permitted, review
from .train import MODEL, joblib
from .workflow import workflow, writes

_, rank = joblib.load(MODEL)
app = Celery("navigator", broker=os.getenv("REDIS_URL", "redis://redis:6379/0"))
app.conf.update(
    beat_schedule={
        "dispatch": dict(task="navigator.poll", schedule=2.0, options={"expires": 3})
    },
    worker_prefetch_multiplier=1,
)


@app.task(name="navigator.poll")
def once():
    with db() as c:
        c.execute(
            "update runs set status='Expired',finished=now() where status='Review' and created<now()-interval '30 minutes'"
        )
        for stale in c.execute(
            "select * from runs where status='Running' and started<now()-interval '5 minutes' for update skip locked"
        ).fetchall():
            state = (
                "Queued"
                if not writes(stale["plan"]) and stale["attempts"] < 3
                else "Interrupted"
            )
            c.execute("update runs set status=%s where id=%s", (state, stale["id"]))
            log(c, stale["id"], state + " after lease expiry")
        run = c.execute("""update runs set status='Running',started=now(),attempts=attempts+1 where id=(
        select id from runs where status='Queued' and (due is null or due<=now()) order by id limit 1 for update skip locked) returning *""").fetchone()
    if not run:
        return False
    rid = run["id"]
    plan = run["plan"]

    def guard(index=None, output=None):
        with db() as c:
            if not c.execute(
                "select 1 from runs where id=%s and status='Running' and attempts=%s for update",
                (rid, run["attempts"]),
            ).fetchone():
                raise InterruptedError()
            if not permitted(c, run["tenant"], plan) or (
                plan["intent"] == "inventory"
                and review(c, run["tenant"])
                and not run["approved"]
            ):
                raise PermissionError()
            if index is not None:
                c.execute(
                    "update runs set checkpoint=%s where id=%s",
                    (Jsonb(dict(index=index, output=output)), rid),
                )

    def emit(msg, frame):
        guard()
        with db() as c:
            log(c, rid, msg, frame)

    try:
        guard()
        if plan["intent"] == "workflow":
            cp = run["checkpoint"] or {}
            result = workflow(
                plan,
                rank,
                emit,
                run["approved"],
                guard,
                cp.get("index", 0),
                cp.get("output"),
            )
        else:
            result = execute(plan, rank, emit, run["changed"], run["approved"])
        state = "Done"
    except InterruptedError:
        return True
    except Exception as e:
        logging.error(json.dumps(dict(run=rid, error=type(e).__name__)))
        state = "Failed"
        result = {
            "message": type(e).__name__ + " · Inspect the last capture before retrying."
        }
    with db() as c:
        if c.execute(
            "update runs set status=%s,result=%s,finished=now() where id=%s and status='Running' and attempts=%s",
            (state, Jsonb(result), rid, run["attempts"]),
        ).rowcount:
            log(c, rid, state)
    return True


@app.task(name="navigator.benchmark")
def benchmark(tenant):
    from .benchmark import run

    report = run()
    with db() as c:
        c.execute(
            "insert into evaluations(tenant,report) values(%s,%s)",
            (tenant, Jsonb(report)),
        )


if __name__ == "__main__":
    while True:
        if not once():
            time.sleep(1)
