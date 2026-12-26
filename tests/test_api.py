import os
import unittest
import uuid

from fastapi.testclient import TestClient

from agent.api import app
from agent.db import db, init


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = "test_" + uuid.uuid4().hex
        with db() as c:
            c.execute("create schema " + cls.schema)
        os.environ["PGOPTIONS"] = "-c search_path=" + cls.schema
        init()

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("PGOPTIONS")
        with db() as c:
            c.execute("drop schema " + cls.schema + " cascade")

    def setUp(self):
        self.client = TestClient(app, headers={"X-Navigator": "local"})
        self.client.post(
            "/api/login", json={"key": os.environ["OPERATOR_KEY"]}
        ).raise_for_status()

    def test_private(self):
        self.assertEqual(TestClient(app).get("/api/runs").status_code, 401)
        self.assertEqual(
            TestClient(app).post("/api/login", json={"key": "x"}).status_code, 403
        )

    def test_decision(self):
        rid = self.client.post(
            "/api/runs", json={"instruction": "Restock KB-101 with 8 units"}
        ).json()
        path = f"/api/runs/{rid}/"
        self.assertEqual(self.client.post(path + "approve").status_code, 200)
        self.assertEqual(self.client.post(path + "approve").status_code, 409)
        self.assertEqual(self.client.post(path + "reject").status_code, 409)

    def test_bad_sku(self):
        self.assertEqual(
            self.client.post(
                "/api/runs", json={"instruction": "Restock XX-900 with 5 units"}
            ).status_code,
            422,
        )

    def test_read_policy(self):
        self.client.post("/api/policy?review=true").raise_for_status()
        rid = self.client.post(
            "/api/runs", json={"instruction": "Export stock below 10"}
        ).json()
        self.assertEqual(
            self.client.get("/api/runs").json()["runs"][0]["status"], "Review"
        )
        self.assertEqual(self.client.get(f"/api/csv/{rid}").status_code, 404)
