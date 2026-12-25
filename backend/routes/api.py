"""API JSON. La logique est dans backend/services."""
from functools import wraps
from flask import Blueprint, jsonify, request, session
from backend.services import auth, products, reservations
from backend.services.common import AppError
from config import CATEGORIES, CITIES

api = Blueprint("api", __name__, url_prefix="/api")


@api.errorhandler(AppError)
def _app_error(e):
    return jsonify(error=e.message), e.status


def current_user():
    return auth.get_user(session.get("uid"))


def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            u = current_user()
            if not u: raise AppError("Connexion requise.", 401)
            if role and u["role"] != role: raise AppError("Action réservée au rôle « %s »." % role, 403)
            return fn(u, *a, **kw)
        return wrapper
    return deco


def _loc():
    f = lambda k: float(request.args[k]) if request.args.get(k) not in (None, "") else None
    try: return f("lat"), f("lon")
    except ValueError: raise AppError("Coordonnées invalides.")


# ---------- Authentification ----------
@api.post("/register")
def register():
    u = auth.register(request.get_json(force=True, silent=True) or {})
    session.clear(); session["uid"] = u["id"]; session.permanent = True
    return jsonify(user=u), 201


@api.post("/login")
def login():
    d = request.get_json(force=True, silent=True) or {}
    u = auth.login(d.get("email"), d.get("password"))
    session.clear(); session["uid"] = u["id"]; session.permanent = True
    return jsonify(user=u)


@api.post("/logout")
def logout():
    session.clear(); return jsonify(ok=True)


@api.get("/me")
def me():
    return jsonify(user=current_user(), categories=CATEGORIES, cities={k: list(v) for k, v in CITIES.items()})


# ---------- Produits ----------
@api.get("/products")
def list_products():
    lat, lon = _loc(); a = request.args
    items = products.list_products(lat, lon, a.get("radius"), a.get("city"), a.get("category"), a.get("q"))
    return jsonify(products=items, count=len(items))


@api.get("/products/<int:pid>")
def get_product(pid): return jsonify(product=products.get(pid))


@api.post("/products")
@login_required("merchant")
def create_product(u): return jsonify(product=products.create(u, request.get_json(force=True, silent=True) or {})), 201


@api.put("/products/<int:pid>")
@login_required("merchant")
def update_product(u, pid): return jsonify(product=products.update(u, pid, request.get_json(force=True, silent=True) or {}))


@api.delete("/products/<int:pid>")
@login_required("merchant")
def delete_product(u, pid): products.delete(u, pid); return jsonify(ok=True)


@api.get("/my/products")
@login_required("merchant")
def my_products(u): return jsonify(products=products.merchant_products(u["id"]))


# ---------- Réservations ----------
@api.post("/reserve")
@login_required("client")
def reserve(u):
    d = request.get_json(force=True, silent=True) or {}
    return jsonify(reservation=reservations.reserve(u, d.get("product_id"), d.get("qty"))), 201


@api.get("/reservations")
@login_required()
def my_reservations(u): return jsonify(reservations=reservations.list_for(u))


@api.post("/reservations/<int:rid>/cancel")
@login_required()
def cancel(u, rid): return jsonify(reservation=reservations.cancel(u, rid))


@api.post("/reservations/<int:rid>/confirm")
@login_required("merchant")
def confirm(u, rid): return jsonify(reservation=reservations.confirm_pickup(u, rid))


