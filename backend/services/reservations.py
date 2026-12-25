"""Réservations : Hash + Sorted Set (historique), opérations atomiques en Lua."""
from backend.services.common import AppError, now
from backend.store import keys
from backend.store.client import get_redis


def reserve(user, pid, qty):
    if user["role"] != "client": raise AppError("Seuls les clients peuvent réserver.", 403)
    try: pid, qty = int(pid), int(qty)
    except (TypeError, ValueError): raise AppError("Quantité invalide.")
    if qty < 1: raise AppError("La quantité doit être au moins 1.")
    r = get_redis()
    p = r.hgetall(keys.product(pid))
    if not p: raise AppError("Produit introuvable.", 404)
    if int(p["expires_at"]) <= now(): raise AppError("La date limite est dépassée.", 409)
    rest = r.hincrby(keys.product(pid), "stock", -qty)
    if rest < 0:
        r.hincrby(keys.product(pid), "stock", qty)   # on rend ce qu'on a pris
        raise AppError("Stock insuffisant.", 409)
    if rest == 0: r.zrem(keys.EXPIRY, pid)
    rid = r.hincrby(keys.SEQ, "reservation", 1)
    r.hset(keys.reservation(rid), mapping={
        "id": rid, "product_id": pid, "user_id": user["id"], "qty": qty, "status": "reserved",
        "created_at": now(), "product_name": p["name"], "unit_price": p["price_offer"],
        "shop_name": p["shop_name"], "merchant_id": p["merchant_id"]})
    r.zadd(keys.user_reservations(user["id"]), {rid: now()})
    r.zadd(keys.merchant_reservations(r.hget(keys.reservation(rid), "merchant_id")), {rid: now()})
    return _view(_get(rid)) | {"remaining": rest}


def _view(h):
    h = dict(h)
    for k in ("id", "product_id", "user_id", "qty", "created_at", "merchant_id"): h[k] = int(h[k])
    h["unit_price"] = float(h["unit_price"]); h["total"] = round(h["unit_price"] * h["qty"], 2)
    return h


def _get(rid):
    h = get_redis().hgetall(keys.reservation(rid))
    if not h: raise AppError("Réservation introuvable.", 404)
    return h


def cancel(user, rid):
    h = _get(rid)
    if user["id"] not in (int(h["user_id"]), int(h["merchant_id"])): raise AppError("Accès refusé.", 403)
    r = get_redis()
    if not r.hsetnx(keys.reservation(rid), "closed", 1):   # un seul appel réussit
        raise AppError("Cette réservation ne peut plus être annulée.", 409)
    r.hset(keys.reservation(rid), "status", "cancelled")
    pid = h["product_id"]
    end = r.hget(keys.product(pid), "expires_at")
    if end:
        r.hincrby(keys.product(pid), "stock", int(h["qty"]))
        if int(end) > now(): r.zadd(keys.EXPIRY, {pid: int(end)})
    return _view(_get(rid))


def confirm_pickup(user, rid):
    if user["id"] != int(_get(rid)["merchant_id"]): raise AppError("Accès refusé.", 403)
    r = get_redis()
    if not r.hsetnx(keys.reservation(rid), "closed", 1):
        raise AppError("Cette réservation n'est pas en attente.", 409)
    r.hset(keys.reservation(rid), "status", "picked_up")
    return _view(_get(rid))

def list_for(user):
    r = get_redis()
    k = keys.merchant_reservations(user["id"]) if user["role"] == "merchant" else keys.user_reservations(user["id"])
    pipe = r.pipeline()
    for rid in r.zrevrange(k, 0, 99): pipe.hgetall(keys.reservation(rid))
    out = [_view(h) for h in pipe.execute() if h]
    if user["role"] == "merchant":
        names = {}
        for x in out:
            names.setdefault(x["user_id"], (r.hget(keys.user(x["user_id"]), "name") or "?"))
            x["client_name"] = names[x["user_id"]]
    return out