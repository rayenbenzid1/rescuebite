"""Produits : Hash (fiche), Sorted Set (urgence), GEO (commerces proches)."""
from backend.services.common import AppError, now
from backend.store import keys
from backend.store.client import get_redis
from config import CATEGORIES, CITIES, Config


def view(h):
    p = dict(h)
    for k in ("id", "stock", "expires_at", "merchant_id"): p[k] = int(p[k])
    for k in ("price_initial", "price_offer", "lat", "lon"): p[k] = float(p[k])
    p["seconds_left"] = max(0, p["expires_at"] - now())
    p["status"] = "expired" if not p["seconds_left"] else "sold_out" if not p["stock"] else "available"
    return p


def _validate(d, creating=True):
    out = {}
    if "name" in d or creating:
        if not (d.get("name") or "").strip(): raise AppError("Le nom du produit est obligatoire.")
        out["name"] = d["name"].strip()[:80]
    if "category" in d or creating:
        if d.get("category") not in CATEGORIES: raise AppError("Catégorie invalide.")
        out["category"] = d["category"]
    if "description" in d: out["description"] = (d.get("description") or "").strip()[:300]
    try:
        if "stock" in d or creating:
            out["stock"] = int(d["stock"])
            if out["stock"] < 0 or (creating and out["stock"] < 1): raise ValueError
        for k in ("price_initial", "price_offer"):
            if k in d or creating: out[k] = round(float(d[k]), 2)
        if "expires_at" in d or creating: out["expires_at"] = int(float(d["expires_at"]))
    except (KeyError, TypeError, ValueError):
        raise AppError("Quantité, prix ou date limite invalide.")
    if "price_initial" in out and out["price_initial"] <= 0: raise AppError("Le prix initial doit être positif.")
    if "price_offer" in out and out["price_offer"] < 0: raise AppError("Le prix proposé est invalide.")
    return out


def _index(pid):
    """products:expiry ne contient que les produits réservables."""
    r = get_redis(); stock, end = r.hmget(keys.product(pid), "stock", "expires_at")
    if int(stock) > 0 and int(end) > now(): r.zadd(keys.EXPIRY, {pid: int(end)})   # ZADD
    else: r.zrem(keys.EXPIRY, pid)                                                 # ZREM


def create(merchant, d):
    r = get_redis(); f = _validate(d)
    if f["price_offer"] > f["price_initial"]: raise AppError("Le prix proposé ne peut pas dépasser le prix initial.")
    if f["expires_at"] <= now(): raise AppError("La date limite doit être dans le futur.")
    pid = r.hincrby(keys.SEQ, "product", 1)
    f.update(id=pid, merchant_id=merchant["id"], shop_name=merchant["shop_name"], lat=merchant["lat"], lon=merchant["lon"])
    r.hset(keys.product(pid), mapping=f)
    r.zadd(keys.merchant_products(merchant["id"]), {pid: now()})
    _index(pid)
    return get(pid)


def get(pid):
    h = get_redis().hgetall(keys.product(pid))
    if not h: raise AppError("Produit introuvable.", 404)
    return view(h)


def _own(merchant, pid):
    p = get(pid)
    if p["merchant_id"] != merchant["id"]: raise AppError("Ce produit ne vous appartient pas.", 403)
    return p


def update(merchant, pid, d):
    p = _own(merchant, pid); f = _validate(d, False)
    if f.get("price_offer", p["price_offer"]) > f.get("price_initial", p["price_initial"]):
        raise AppError("Le prix proposé ne peut pas dépasser le prix initial.")
    if f: get_redis().hset(keys.product(pid), mapping=f)
    _index(pid)
    return get(pid)


def delete(merchant, pid):
    _own(merchant, pid); r = get_redis()
    r.delete(keys.product(pid)); r.zrem(keys.EXPIRY, pid); r.zrem(keys.merchant_products(merchant["id"]), pid)


def _load(pids):
    pipe = get_redis().pipeline()
    for pid in pids: pipe.hgetall(keys.product(pid))
    return [view(h) for h in pipe.execute() if h]


def merchant_products(mid):
    return _load(get_redis().zrevrange(keys.merchant_products(mid), 0, -1))


def list_products(lat=None, lon=None, radius=None, city=None, category=None, q=None):
    """Produits réservables, les plus urgents d'abord."""
    r = get_redis()
    pids = r.zrangebyscore(keys.EXPIRY, now() + 1, "+inf")          # déjà triés par date limite
    if lat is None and city in CITIES: lat, lon = CITIES[city]
    dist = None
    if lat is not None and lon is not None:
        shops = r.geosearch(keys.SHOPS_GEO, longitude=lon, latitude=lat, unit="km", withdist=True,
                            radius=float(radius or Config.DEFAULT_RADIUS_KM))
        dist = {int(member.split(":")[1]): round(float(d), 2) for member, d in shops}
    out = []
    for p in _load(pids):
        if dist is not None and p["merchant_id"] not in dist: continue
        if category and p["category"] != category: continue
        if q and q.lower() not in (p["name"] + " " + p["shop_name"]).lower(): continue
        p["distance_km"] = dist[p["merchant_id"]] if dist else None
        out.append(p)
    return out
