from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from .db import log
from .repository import audit
from .workflow import SITES, writes


def permitted(c, tenant, plan):
    site = plan.get("site", "Depot")
    row = c.execute(
        "select * from sites where tenant=%s and name=%s", (tenant, site)
    ).fetchone()
    return site in SITES and (
        row["enabled"] and (row["writes"] or not writes(plan))
        if row
        else site == "Depot" or not writes(plan)
    )


def review(c, tenant):
    row = c.execute("select review from rules where tenant=%s", (tenant,)).fetchone()
    return bool(row and row["review"])


def submit(
    c,
    user,
    instruction,
    plan,
    changed=False,
    token: UUID | None = None,
    due: datetime | None = None,
):
    tenant = user["tenant"]
    if not permitted(c, tenant, plan):
        raise HTTPException(403, "Blocked by site rules")
    status = (
        "Review"
        if writes(plan)
        or plan["intent"] == "workflow"
        or (plan["intent"] == "inventory" and review(c, tenant))
        else "Queued"
    )
    row = c.execute(
        """insert into runs(tenant,instruction,plan,changed,status,token,due) values(%s,%s,%s,%s,%s,%s,%s)
    on conflict(tenant,token) do nothing returning id""",
        (
            tenant,
            instruction,
            Jsonb(plan),
            changed,
            status,
            str(token) if token else None,
            due,
        ),
    ).fetchone()
    if not row:
        old = c.execute(
            "select * from runs where tenant=%s and token=%s", (tenant, str(token))
        ).fetchone()
        if (old["plan"], old["changed"], old["due"], old["instruction"]) != (
            plan,
            changed,
            due,
            instruction,
        ):
            raise HTTPException(409, "Submission key reused")
        return old["id"]
    rid = row["id"]
    log(c, rid, "Awaiting approval" if status == "Review" else "Queued")
    audit(c, user, f"{status} #{rid}")
    return rid
