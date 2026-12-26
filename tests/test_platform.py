import os, uuid, pyotp, pytest
from fastapi.testclient import TestClient
from agent.api import app
from agent.db import db, init
from agent.worker import once
from agent.workflow import allowed, Flow
from agent.train import train


@pytest.fixture
def client(monkeypatch):
    schema = "suite_" + uuid.uuid4().hex
    with db() as c:
        c.execute("create schema " + schema)
    with monkeypatch.context() as m:
        m.setenv("PGOPTIONS", "-c search_path=" + schema)
        init()
        with TestClient(app, headers={"x-navigator": "local"}) as session:
            session.post(
                "/api/login", json={"key": os.environ["OPERATOR_KEY"]}
            ).raise_for_status()
            yield session
    with db() as c:
        c.execute("drop schema " + schema + " cascade")


def test_mfa(client):
    old = client.cookies["refresh"]
    client.post("/api/refresh").raise_for_status()
    assert client.cookies["refresh"] != old
    with TestClient(app, headers={"x-navigator": "local"}) as other:
        other.cookies.set("refresh", old)
        assert other.post("/api/refresh").status_code == 401
    seed = client.post("/api/mfa", json={}).json()
    client.post("/api/mfa", json={"code": pyotp.TOTP(seed).now()}).raise_for_status()
    client.post("/api/revoke").raise_for_status()
    assert client.get("/api/workspace").json()["user"]["mfa"]
    client.post("/api/logout").raise_for_status()
    assert (
        client.post("/api/login", json={"key": os.environ["OPERATOR_KEY"]}).status_code
        == 401
    )


def test_scope(client):
    data = dict(tenant="other", name="bob", role="viewer", key="test-only-example")
    client.post("/api/accounts", json=data).raise_for_status()
    rid = client.post(
        "/api/runs", json={"instruction": "Read dashboard summary"}
    ).json()
    assert client.get("/api/audit").json()
    client.post("/api/login", json=data).raise_for_status()
    assert not client.get("/api/runs").json()["runs"]
    assert not client.get("/api/events/" + str(rid)).json()
    assert client.get("/api/audit").status_code == 403
    assert (
        client.post(
            "/api/runs", json={"instruction": "Read dashboard summary"}
        ).status_code
        == 403
    )


def test_schedule(client):
    data = dict(
        instruction="Read dashboard summary",
        token=str(uuid.uuid4()),
        due="2099-01-01T00:00:00Z",
    )
    rid = client.post("/api/runs", json=data).json()
    assert client.post("/api/runs", json=data).json() == rid
    assert not once()
    client.post(f"/api/runs/{rid}/cancel").raise_for_status()
    assert not once()


def test_workflow(client):
    flow = dict(
        site="Ledger",
        name="Accounts",
        steps=[
            dict(op=op, target=t, value=v)
            for op, t, v in [
                ("read", "Balance", ""),
                ("table", "Invoices", ""),
                ("fill", "Reference", "AV12"),
                ("click", "Save reference", ""),
                ("expect", "Saved", "AV12"),
                ("upload", "Attachment", "hello"),
                ("download", "Download", ""),
                ("pages", "Continue", "2"),
            ]
        ],
    )
    assert client.post("/api/workflows", json=flow).status_code == 403
    client.post(
        "/api/sites", json=dict(name="Ledger", enabled=True, writes=True)
    ).raise_for_status()
    client.post("/api/templates", json=flow).raise_for_status()
    rid = client.post("/api/workflows", json=flow).json()
    client.post(f"/api/runs/{rid}/approve").raise_for_status()
    assert once()
    run = client.get("/api/runs").json()["runs"][0]
    assert run["status"] == "Done", client.get(f"/api/events/{rid}").json()
    assert run["result"]["output"][-1][-1] == ["B18", "80"]
    assert run["result"]["output"][2] == "Ledger"
    eid = client.get(f"/api/events/{rid}").json()[-2]["id"]
    assert client.get(f"/api/frames/{eid}").content.startswith(b"\xff\xd8")


def test_crash(client):
    rid = client.post(
        "/api/runs", json={"instruction": "Restock KB-101 with 8 units"}
    ).json()
    with db() as c:
        c.execute(
            "update runs set status='Running',started=now()-interval '10 minutes' where id=%s",
            (rid,),
        )
    assert not once()
    assert client.get("/api/runs").json()["runs"][0]["status"] == "Interrupted"


def test_origin():
    for url in [
        "http://app",
        "https://app.evil",
        "https://app@evil",
        "file:///etc/passwd",
    ]:
        assert not allowed("https://app", url, "GET", False)
    assert not allowed("https://app", "https://app", "POST", False)
    with pytest.raises(ValueError):
        Flow(
            site="unknown",
            name="test",
            steps=[dict(op="pages", target="Next", value="7")],
        )


def test_model(tmp_path, monkeypatch):
    monkeypatch.setattr("agent.train.MODEL", tmp_path / "model.joblib")
    assert "accuracy" in train()


def test_regressions(client, monkeypatch):
    import json
    from agent.worker import benchmark

    monkeypatch.setattr(benchmark, "delay", benchmark.run)
    client.post("/api/benchmark").raise_for_status()
    results = client.get("/api/workspace").json()["reports"][0]["report"]
    print("BENCHMARK_JSON=" + json.dumps(results))
    assert len(results) == 8
    client.post("/api/policy?review=true").raise_for_status()
    assert client.post("/api/benchmark").status_code == 403
    assert all(r["passed"] for r in results), results


def test_stream_csv(client):
    assert client.get("/health").status_code == 200
    assert client.get("/metrics").status_code == 200
    assert client.get("/api/frames/0").status_code == 404
    rid = client.post("/api/runs", json={"instruction": "Export stock below 10"}).json()
    assert once()
    with client.websocket_connect(
        f"/live/{rid}", headers={"origin": "http://testserver"}
    ) as ws:
        assert ws.receive_json()[-1]["label"] == "Done"
    assert "KB-101" in client.get(f"/api/csv/{rid}").text


def test_fail_closed(client):
    flow = dict(
        site="Ledger", name="Missing", steps=[dict(op="read", target="Missing")]
    )
    rid = client.post("/api/workflows", json=flow).json()
    client.post(f"/api/runs/{rid}/approve").raise_for_status()
    client.post(
        "/api/sites", json=dict(name="Ledger", enabled=False, writes=False)
    ).raise_for_status()
    assert once()
    assert client.get("/api/runs").json()["runs"][0]["status"] == "Failed"
    with db() as c:
        c.execute("update audit set actor='tampered'")
    assert client.get("/api/audit").status_code == 409


def test_workflow_validation():
    with pytest.raises(ValueError):
        Flow(site="Ledger", name="Try", steps=[dict(op="expect", target="Balance")])
    with pytest.raises(ValueError):
        Flow(site="elsewhere", name="Try", steps=[dict(op="read", target="Balance")])


def test_throttle(client):
    for _ in range(14):
        assert client.post("/api/login", json={"key": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"key": "wrong"}).status_code == 429


def test_resume(client):
    data = dict(
        site="Ledger",
        name="Balance",
        steps=[dict(op="read", target="Old label"), dict(op="read", target="Balance")],
    )
    rid = client.post("/api/workflows", json=data).json()
    client.post(f"/api/runs/{rid}/approve").raise_for_status()
    with db() as c:
        c.execute(
            """update runs set status='Running',started=now()-interval '10 minutes',
        checkpoint='{"index":1,"output":["first"]}' where id=%s""",
            (rid,),
        )
    assert once()
    assert client.get("/api/runs").json()["runs"][0]["result"]["output"] == [
        "first",
        "£240 outstanding",
    ]


def test_legacy_database(monkeypatch):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config

    schema = "legacy_" + uuid.uuid4().hex
    with db() as c:
        c.execute("create schema " + schema)
    try:
        with monkeypatch.context() as m:
            m.setenv("PGOPTIONS", "-c search_path=" + schema)
            with db() as c:
                c.execute(
                    Path("migrations/001.sql").read_text().split("ALTER TABLE runs")[0]
                )
                c.execute(
                    "insert into runs(instruction,plan,status) values('preserve me','{}','Done')"
                )
                c.execute(
                    "insert into events(run_id,label,frame) values(1,'test',%s)",
                    (b"original",),
                )
                c.execute("update policy set review_exports=true")
            command.upgrade(Config("alembic.ini"), "head")
            command.upgrade(Config("alembic.ini"), "head")
            with db() as c:
                assert c.execute("select * from runs").fetchone()["tenant"] == "local"
                assert (
                    c.execute("select * from events").fetchone()["frame"] == b"original"
                )
                assert c.execute("select * from rules").fetchone()["review"]
    finally:
        with db() as c:
            c.execute("drop schema " + schema + " cascade")


def test_invalid_actions(client):
    assert (
        client.post("/api/runs", json={"instruction": "delete everything"}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/sites", json={"name": "unknown", "enabled": True, "writes": True}
        ).status_code
        == 404
    )
    assert client.post("/api/runs/1/retry").status_code == 400
    first = dict(instruction="Read dashboard summary", token=str(uuid.uuid4()))
    client.post("/api/runs", json=first).raise_for_status()
    assert client.post("/api/runs", json={**first, "changed": True}).status_code == 409
    assert client.post("/api/mfa", json={"code": "wrong"}).status_code == 400
    assert (
        client.post(
            "/api/accounts",
            json=dict(name="operator", key="wrongtestpassonly", role="viewer"),
        ).status_code
        == 409
    )
