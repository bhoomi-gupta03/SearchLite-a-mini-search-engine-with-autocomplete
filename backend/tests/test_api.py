import os

os.environ["DATABASE_URL"] = "sqlite:///./test_searchlite.db"
os.environ["ADMIN_TOKEN"] = "test-token"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

AUTH = {"X-Admin-Token": "test-token"}


def test_health_and_search():
    with TestClient(app) as c:
        assert c.get("/health").json()["status"] == "ok"
        r = c.get("/search", params={"q": "binary search"}).json()
        assert r["results"][0]["title"] == "Binary Search"
        assert r["took_ms"] >= 0


def test_suggest():
    with TestClient(app) as c:
        terms = [s["term"] for s in c.get("/suggest", params={"prefix": "tri"}).json()]
        assert "trie" in terms


def test_admin_required_then_crud():
    with TestClient(app) as c:
        body = {"title": "Segment Tree", "body": "Segment trees answer range queries in log n."}
        assert c.post("/documents", json=body).status_code == 401
        doc = c.post("/documents", json=body, headers=AUTH).json()
        assert c.get("/search", params={"q": "segment"}).json()["total"] == 1
        assert c.delete(f"/documents/{doc['id']}", headers=AUTH).status_code == 204
        assert c.get("/search", params={"q": "segment"}).json()["total"] == 0


def test_history_and_popular():
    with TestClient(app) as c:
        c.get("/search", params={"q": "graph"})
        assert c.get("/history").json()[0]["query"] == "graph"
        assert c.get("/popular").json()[0]["rank"] == 1
