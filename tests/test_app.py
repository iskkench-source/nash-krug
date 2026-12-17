from fastapi.testclient import TestClient

from app.main import app


def login(client, code):
    return client.post("/api/gate", data={"code": code})


def test_index_ok():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "НАШ КРУГ" in response.text
    assert "gateForm" in response.text
    assert "demoBtn" not in response.text


def test_passwords_and_roles():
    with TestClient(app) as c:
        assert login(c, "0000").status_code == 403
        assert login(c, "2010").json()["role"] == "user"
        assert login(c, "2026").json()["role"] == "user"
    with TestClient(app) as c:
        assert login(c, "13241324").json()["role"] == "admin"


def test_user_can_add_but_not_delete():
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00"
        b"\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    with TestClient(app) as c:
        login(c, "2010")
        q = c.post("/api/quotes", data={"text": "Тестовая цитата", "author": "Маша"})
        assert q.status_code == 201
        qid = q.json()["id"]
        assert c.delete(f"/api/quotes/{qid}").status_code == 403
        p = c.post(
            "/api/photos/upload",
            files={"file": ("t.png", png, "image/png")},
            data={"title": "Кадр", "category": "bros"},
        )
        assert p.status_code == 201
        pid = p.json()["id"]
        assert c.delete(f"/api/photos/{pid}").status_code == 403
        assert c.post(f"/api/photos/{pid}/like").status_code == 200
        assert c.post(f"/api/photos/{pid}/comments", data={"text": "Топ"}).status_code == 201


def test_admin_can_delete_everything():
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00"
        b"\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    with TestClient(app) as c:
        login(c, "13241324")
        q = c.post("/api/quotes", data={"text": "Админская цитата", "author": "Я"})
        assert c.delete(f"/api/quotes/{q.json()['id']}").status_code == 200
        p = c.post(
            "/api/photos/upload",
            files={"file": ("t.png", png, "image/png")},
            data={"title": "Кадр", "category": "bros"},
        )
        pid = p.json()["id"]
        cm = c.post(f"/api/photos/{pid}/comments", data={"text": "Коммент"})
        assert c.delete(f"/api/comments/{cm.json()['id']}").status_code == 200
        assert c.delete(f"/api/photos/{pid}").status_code == 200
        assert c.get("/admin").status_code == 200


def test_guest_cannot_mutate():
    with TestClient(app) as c:
        assert c.post("/api/quotes", data={"text": "x", "author": "x"}).status_code == 401
        r = c.get("/admin", follow_redirects=False)
        assert r.status_code == 303
        assert r.headers["location"] == "/"
