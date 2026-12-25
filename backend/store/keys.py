"""Toutes les clés Redis du projet : Hash, Sorted Set et GEO uniquement."""
SEQ = "seq"                        # Hash : compteurs d'identifiants
USERS_BY_EMAIL = "users:by_email"  # Hash : email -> id
EXPIRY = "products:expiry"         # Sorted Set : produits en stock, score = date limite
SHOPS_GEO = "shops:locations"      # GEO : position des commerces

def product(pid): return f"product:{pid}"                               # Hash
def user(uid): return f"user:{uid}"                                     # Hash
def reservation(rid): return f"reservation:{rid}"                       # Hash
def merchant_products(mid): return f"merchant:{mid}:products"           # Sorted Set
def merchant_reservations(mid): return f"merchant:{mid}:reservations"   # Sorted Set
def user_reservations(uid): return f"user:{uid}:reservations"           # Sorted Set
