import threading, time
from app import create_app
from backend.services import reservations
from backend.store import keys
from backend.store.client import get_redis
from tests.conftest import make, publish


def test_role_protection(client):
    make(client, "client", "c@test.tn")
    assert client.post("/api/products", json={}).status_code == 403


def test_product_crud(client):
    make(client, "merchant", "m@test.tn")
    p = publish(client)
    assert p["id"] == 1 and p["status"] == "available"
    assert client.put(f"/api/products/{p['id']}", json={"stock": 4, "price_offer": 1.0}).json["product"]["stock"] == 4
    assert client.put(f"/api/products/{p['id']}", json={"price_offer": 9}).status_code == 400
    assert client.post("/api/products", json={"name": "x", "category": "Boulangerie", "stock": 1, "price_initial": 2, "price_offer": 1, "expires_at": 5}).status_code == 400
    assert client.delete(f"/api/products/{p['id']}").status_code == 200
    assert client.get(f"/api/products/{p['id']}").status_code == 404


def test_cannot_edit_other_merchant_product(client):
    make(client, "merchant", "m1@test.tn"); p = publish(client); client.post("/api/logout")
    make(client, "merchant", "m2@test.tn")
    assert client.put(f"/api/products/{p['id']}", json={"stock": 1}).status_code == 403


def test_geo_search(client):
    make(client, "merchant", "bz@test.tn"); publish(client, name="Bizerte pain")
    client.post("/api/logout")
    d = {"name": "t", "email": "tn@test.tn", "password": "motdepasse1", "role": "merchant", "shop_name": "Tunis shop", "city": "Tunis"}
    client.post("/api/register", json=d); publish(client, name="Tunis pain")
    near = client.get("/api/products?lat=37.2744&lon=9.8739&radius=20").json["products"]
    assert [p["name"] for p in near] == ["Bizerte pain"] and near[0]["distance_km"] < 1
    assert len(client.get("/api/products?city=Tunis&radius=20").json["products"]) == 1      # recherche par ville
    assert len(client.get("/api/products").json["products"]) == 2


def test_no_overselling_under_concurrency(client):
    make(client, "merchant", "m@test.tn"); p = publish(client, stock=10); client.post("/api/logout")
    users = [make(create_app().test_client(), "client", f"u{i}@test.tn") for i in range(30)]
    results = []
    def go(u):
        try: reservations.reserve(u, p["id"], 1); results.append(True)
        except Exception: results.append(False)
    ts = [threading.Thread(target=go, args=(u,)) for u in users]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sum(results) == 10                                                            # exactement 10 réussites
    h = get_redis().hgetall(keys.product(p["id"])); assert h["stock"] == "0" and get_redis().zscore(keys.EXPIRY, p["id"]) is None


def test_urgency_reserve_cancel_pickup(client):
    make(client, "merchant", "m@test.tn")
    publish(client, name="Tard", expires_at=int(time.time()) + 7200)
    p = publish(client, name="Urgent", stock=2, expires_at=int(time.time()) + 600)
    assert [x["name"] for x in client.get("/api/products").json["products"]] == ["Urgent", "Tard"]
    client.post("/api/logout"); make(client, "client", "c@test.tn")
    rid = client.post("/api/reserve", json={"product_id": p["id"], "qty": 2}).json["reservation"]["id"]
    assert get_redis().zscore(keys.EXPIRY, p["id"]) is None           # épuisé : retiré
    assert client.post(f"/api/reservations/{rid}/cancel").status_code == 200
    assert get_redis().zscore(keys.EXPIRY, p["id"]) is not None       # annulé : remis
    rid = client.post("/api/reserve", json={"product_id": p["id"], "qty": 1}).json["reservation"]["id"]
    client.post("/api/logout"); client.post("/api/login", json={"email": "m@test.tn", "password": "motdepasse1"})
    assert client.post(f"/api/reservations/{rid}/confirm").json["reservation"]["status"] == "picked_up"
    assert client.post(f"/api/reservations/{rid}/cancel").status_code == 409
    r = get_redis(); assert {r.type(k) for k in r.keys()} <= {"hash", "zset"}
