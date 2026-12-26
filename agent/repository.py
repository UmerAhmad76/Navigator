import datetime
import hmac
import json
import os

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

engine = create_engine(
    os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://"),
    poolclass=NullPool,
)


def history(tenant):
    with engine.connect() as conn:
        return [
            dict(r)
            for r in conn.execute(
                text("""select id,instruction,plan,status,created,started,finished,approved,result,changed,due
        from runs where tenant=:tenant order by id desc limit 200"""),
                dict(tenant=tenant),
            ).mappings()
        ]


def signature(previous, tenant, actor, action, stamp):
    return hmac.digest(
        os.environ.get("AUDIT_KEY", os.environ["OPERATOR_KEY"]).encode(),
        json.dumps([previous, tenant, actor, action, stamp]).encode(),
        "sha256",
    ).hex()


def audit(c, user, action):
    tenant, actor = user["tenant"], user["name"]
    c.execute("select pg_advisory_xact_lock(hashtext(%s))", (tenant,))
    row = c.execute(
        "select signature from audit where tenant=%s order by id desc limit 1",
        (tenant,),
    ).fetchone()
    stamp = datetime.datetime.now(datetime.UTC).isoformat()
    sig = signature(row["signature"] if row else "", tenant, actor, action, stamp)
    c.execute(
        "insert into audit(tenant,actor,action,stamp,signature) values(%s,%s,%s,%s,%s)",
        (tenant, actor, action, stamp, sig),
    )
