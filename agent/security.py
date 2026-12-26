import base64
import hashlib
import os
import secrets
import time
from typing import Literal

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .db import db
from .repository import audit, signature

router = APIRouter(prefix="/api")
key = os.environ["OPERATOR_KEY"]
if len(key) < 16:
    raise RuntimeError("Generate an operator key")


def derive(value):
    return hashlib.sha256(value.encode()).digest()


signing = derive("jwt" + os.getenv("JWT_SECRET", key))
vault = Fernet(base64.urlsafe_b64encode(derive("vault" + os.getenv("VAULT_KEY", key))))
hasher = PasswordHasher(parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe())


class Login(BaseModel):
    tenant: str = Field(default="local", pattern=r"^[\w-]{1,48}$")
    name: str = Field(default="operator", pattern=r"^[\w-]{1,48}$")
    key: str = Field(max_length=150)
    code: str = Field(default="", max_length=6)


class Account(Login):
    role: Literal["admin", "operator", "viewer"]
    key: str = Field(min_length=14, max_length=150)


def authenticate(token):
    try:
        sid = jwt.decode(
            token or "",
            signing,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again")
    with db() as c:
        user = c.execute(
            """select s.id,s.name,s.tenant,a.role,a.otp is not null as mfa from sessions s join accounts a using(tenant,name)
        where s.id=%s and expires>now()""",
            (sid,),
        ).fetchone()
    if not user:
        raise HTTPException(401, "Session expired")
    return user


def auth(request: Request):
    user = authenticate(request.cookies.get("nav"))
    if (
        request.method == "POST"
        and user["role"] == "viewer"
        and request.url.path not in ["/api/logout", "/api/mfa", "/api/revoke"]
    ):
        raise HTTPException(403, "Read only")
    return user


def admin(user=Depends(auth)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin required")
    return user


def issue(c, u, response, sid=None):
    sid = sid or secrets.token_urlsafe()
    refresh = secrets.token_urlsafe(48)
    c.execute(
        """insert into sessions values(%s,%s,%s,%s,now()+interval '8 hours')
    on conflict(id) do update set digest=excluded.digest""",
        (sid, u["tenant"], u["name"], derive(refresh).hex()),
    )
    for name, value, ttl in [
        (
            "nav",
            jwt.encode(
                dict(sub=sid, exp=int(time.time()) + 900), signing, algorithm="HS256"
            ),
            900,
        ),
        ("refresh", refresh, 28800),
    ]:
        response.set_cookie(
            name,
            value,
            max_age=ttl,
            httponly=True,
            samesite="strict",
            secure=os.getenv("HTTPS") == "1",
        )
    return True


def limit(bucket, maximum):
    with db() as c:
        c.execute("delete from throttles where expires<now()")
        n = c.execute(
            """insert into throttles values(%s,1,now()+interval '1 minute')
        on conflict(bucket) do update set hits=throttles.hits+1 returning hits""",
            (bucket,),
        ).fetchone()["hits"]
    if n > maximum:
        raise HTTPException(429, "Try again in one minute")


@router.post("/login")
def login(data: Login, request: Request, response: Response):
    limit(request.client.host, 15)
    with db() as c:
        if (data.tenant, data.name) == ("local", "operator") and secrets.compare_digest(
            data.key.encode(), key.encode()
        ):
            c.execute(
                "insert into accounts values('local','operator',%s,'admin') on conflict do nothing",
                (hasher.hash(key),),
            )
        u = c.execute(
            "select * from accounts where tenant=%s and name=%s for update",
            (data.tenant, data.name),
        ).fetchone()
        try:
            hasher.verify(u["password"] if u else dummy, data.key)
        except VerifyMismatchError:
            raise HTTPException(401, "Check credentials and MFA code")
        if not u:
            raise HTTPException(401)
        if u["otp"]:
            tick = int(time.time()) // 30
            if (u["last_code"] or 0) >= tick or not pyotp.TOTP(
                vault.decrypt(u["otp"]).decode()
            ).verify(data.code):
                raise HTTPException(401, "Use a fresh MFA code")
            c.execute(
                "update accounts set last_code=%s where tenant=%s and name=%s",
                (tick, data.tenant, data.name),
            )
        audit(c, u, "Sign in")
        return issue(c, u, response)


@router.post("/refresh")
def rotate(request: Request, response: Response):
    with db() as c:
        u = c.execute(
            "select * from sessions where digest=%s and expires>now() for update",
            (derive(request.cookies.get("refresh", "")).hex(),),
        ).fetchone()
        if not u:
            raise HTTPException(401)
        return issue(c, u, response, u["id"])


@router.post("/logout")
def logout(response: Response, u=Depends(auth)):
    with db() as c:
        c.execute("delete from sessions where id=%s", (u["id"],))
        audit(c, u, "Sign out")
    for cookie in ["nav", "refresh"]:
        response.delete_cookie(cookie)
    return True


@router.post("/revoke")
def revoke(u=Depends(auth)):
    with db() as c:
        c.execute(
            "delete from sessions where tenant=%s and name=%s and id<>%s",
            (u["tenant"], u["name"], u["id"]),
        )
        audit(c, u, "Revoked other sessions")
    return True


class Code(BaseModel):
    code: str = ""


@router.post("/mfa")
def enroll(data: Code, u=Depends(auth)):
    limit(u["id"], 8)
    args = (u["tenant"], u["name"])
    with db() as c:
        a = c.execute(
            "select pending,otp from accounts where tenant=%s and name=%s for update",
            args,
        ).fetchone()
        if a["otp"]:
            raise HTTPException(409, "Already enabled")
        if not data.code:
            seed = pyotp.random_base32()
            c.execute(
                "update accounts set pending=%s where tenant=%s and name=%s",
                (vault.encrypt(seed.encode()).decode(), *args),
            )
            return seed
        if not a["pending"] or not pyotp.TOTP(
            vault.decrypt(a["pending"]).decode()
        ).verify(data.code):
            raise HTTPException(400, "Invalid code")
        c.execute(
            "update accounts set otp=pending,pending=null,last_code=%s where tenant=%s and name=%s",
            (int(time.time()) // 30, *args),
        )
        c.execute(
            "delete from sessions where tenant=%s and name=%s and id<>%s",
            (*args, u["id"]),
        )
        audit(c, u, "MFA enabled")
    return True


@router.post("/accounts")
def create(data: Account, u=Depends(admin)):
    if u["tenant"] != data.tenant and (u["tenant"], u["name"]) != ("local", "operator"):
        raise HTTPException(403)
    with db() as c:
        if not c.execute(
            "insert into accounts(tenant,name,password,role) values(%s,%s,%s,%s) on conflict do nothing",
            (data.tenant, data.name, hasher.hash(data.key), data.role),
        ).rowcount:
            raise HTTPException(409, "Account exists")
        audit(c, u, f"Created {data.tenant}/{data.name} ({data.role})")
    return True


@router.get("/audit")
def records(u=Depends(admin)):
    with db() as c:
        rows = c.execute(
            "select * from audit where tenant=%s order by id", (u["tenant"],)
        ).fetchall()
        prev = ""
        for r in rows:
            if (
                signature(prev, r["tenant"], r["actor"], r["action"], r["stamp"])
                != r["signature"]
            ):
                raise HTTPException(409, "Audit verification failed")
            prev = r["signature"]
        return rows[::-1][:100]
