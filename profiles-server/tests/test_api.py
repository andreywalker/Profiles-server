import hashlib
import uuid

P1 = str(uuid.uuid4())
G1 = str(uuid.uuid4())


def block(last_change_at, ops, device="phone-a", block_id=None):
    return {"id": block_id or str(uuid.uuid4()), "device_id": device, "last_change_at": last_change_at, "ops": ops}


def person(name, group=G1):
    return {"op": "upsert", "kind": "person", "id": P1,
            "data": {"first_name": name, "surname": "Ivanova", "group_id": group}}


# ---------- auth ----------

def test_health(client):
    assert client.get("/api/health").get_json()["status"] == "ok"


def test_register_login_me_logout(client, register):
    headers = register()
    me = client.get("/api/auth/me", headers=headers).get_json()
    assert me["user"]["email"] == "anna@example.com"
    assert me["backup"]["persons"] == 0

    r = client.post("/api/auth/login", json={"email": "ANNA@example.com", "password": "secret123"})
    assert r.status_code == 200

    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_register_errors(client, register):
    register()
    r = client.post("/api/auth/register", json={"email": "anna@example.com", "display_name": "A", "password": "secret123"})
    assert r.status_code == 409
    r = client.post("/api/auth/register", json={"email": "bad", "display_name": "A", "password": "secret123"})
    assert r.status_code == 400
    r = client.post("/api/auth/register", json={"email": "b@b.com", "display_name": "A", "password": "short"})
    assert r.status_code == 400
    assert client.post("/api/auth/register", data="nope").status_code == 400


def test_wrong_password(client, register):
    register()
    r = client.post("/api/auth/login", json={"email": "anna@example.com", "password": "wrongpass"})
    assert r.status_code == 401 and "error" in r.get_json()


def test_no_token(client):
    assert client.get("/api/sync/status").status_code == 401
    assert client.get("/api/sync/status", headers={"Authorization": "Bearer nope"}).status_code == 401


# ---------- sync ----------

def test_push_and_pull(client, register):
    h = register()
    ops = [{"op": "upsert", "kind": "group", "id": G1, "data": {"name": "Friends"}}, person("Anna")]
    r = client.post("/api/sync/push", headers=h, json={"blocks": [block(1000, ops)]})
    assert r.get_json()["accepted"] == 1 and r.get_json()["revision"] == 1

    data = client.get("/api/sync/pull", headers=h).get_json()
    assert data["changed"] and data["persons"][0]["first_name"] == "Anna" and data["groups"][0]["id"] == G1
    assert client.get("/api/sync/pull?since=1", headers=h).get_json()["changed"] is False


def test_push_is_idempotent(client, register):
    h = register()
    b = block(1000, [person("Anna")])
    client.post("/api/sync/push", headers=h, json={"blocks": [b]})
    r = client.post("/api/sync/push", headers=h, json={"blocks": [b, b]})
    assert r.get_json()["accepted"] == 0 and r.get_json()["revision"] == 1


def test_late_older_block_is_ordered_by_time(client, register):
    """Phone B's edit at t=3000 is already on the server; phone A sends an older edit (t=2000) later.
    Result must be as if A's block was applied first, then B's."""
    h = register()
    client.post("/api/sync/push", headers=h, json={"blocks": [block(1000, [person("Anna")], "a")]})
    client.post("/api/sync/push", headers=h, json={"blocks": [block(3000, [person("Anya")], "b")]})
    client.post("/api/sync/push", headers=h, json={"blocks": [block(2000, [person("Annie")], "a")]})
    assert client.get("/api/sync/pull", headers=h).get_json()["persons"][0]["first_name"] == "Anya"


def test_blocks_are_applied_whole(client, register):
    """A: rename + move group at t=1000..1002 (one block, last=1002); B: delete person at 1001.
    Blocks are not interleaved: A (1002) goes after B (1001), so the person comes back edited."""
    h = register()
    client.post("/api/sync/push", headers=h, json={"blocks": [block(500, [person("Anna")])]})
    delete_b = block(1001, [{"op": "delete", "kind": "person", "id": P1}], "b")
    edit_a = block(1002, [person("Anya", group=str(uuid.uuid4()))], "a")
    client.post("/api/sync/push", headers=h, json={"blocks": [delete_b]})
    client.post("/api/sync/push", headers=h, json={"blocks": [edit_a]})
    persons = client.get("/api/sync/pull", headers=h).get_json()["persons"]
    assert len(persons) == 1 and persons[0]["first_name"] == "Anya"


def test_users_are_separated(client, register):
    h1 = register("a@a.com")
    h2 = register("b@b.com")
    client.post("/api/sync/push", headers=h1, json={"blocks": [block(1000, [person("Anna")])]})
    assert client.get("/api/sync/pull", headers=h2).get_json()["persons"] == []


def test_bad_block(client, register):
    h = register()
    r = client.post("/api/sync/push", headers=h, json={"blocks": [{"id": "x"}]})
    assert r.status_code == 400
    bad = block(1, [{"op": "upsert", "kind": "cat", "id": P1, "data": {}}])
    assert client.post("/api/sync/push", headers=h, json={"blocks": [bad]}).status_code == 400


# ---------- photos ----------

def test_photos(client, register):
    h = register()
    jpeg = b"\xff\xd8" + b"fake-jpeg-bytes"
    photo_id = hashlib.sha256(jpeg).hexdigest()

    assert client.post("/api/photos/missing", headers=h, json={"hashes": [photo_id]}).get_json()["missing"] == [photo_id]
    assert client.put(f"/api/photos/{photo_id}", headers=h, data=jpeg).status_code == 201
    assert client.post("/api/photos/missing", headers=h, json={"hashes": [photo_id]}).get_json()["missing"] == []
    assert client.get(f"/api/photos/{photo_id}", headers=h).data == jpeg

    wrong = hashlib.sha256(b"other").hexdigest()
    assert client.put(f"/api/photos/{wrong}", headers=h, data=jpeg).status_code == 400
    other = register("b@b.com")
    assert client.get(f"/api/photos/{photo_id}", headers=other).status_code == 404
