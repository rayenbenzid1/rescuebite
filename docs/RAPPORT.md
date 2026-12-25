# RescueBite : sauver les surplus alimentaires avec Redis

## Problématique
Les commerces alimentaires jettent des invendus encore consommables. Il faut les proposer vite, à des clients proches, avant la date limite, sans vendre deux fois la même unité.

## Application
Le commerçant publie un surplus (quantité, prix réduit, date limite). Le client cherche près de chez lui et réserve. Le commerçant confirme la remise. Flask + Redis, en local.

## Pourquoi Redis plutôt qu'une base relationnelle ?
- Les données sont en mémoire : les lectures de stock sont très rapides.
- Le tri par urgence et la recherche par distance sont natifs (Sorted Set, GEO), sans index spatial à installer.
- HINCRBY diminue le stock de façon atomique ; si le résultat est négatif, la réservation est annulée.
- Limites : requêtes analytiques pauvres ; la durabilité demande d'activer RDB ou AOF.

## Structures utilisées
| Structure | Clés | Rôle | Commandes |
|---|---|---|---|
| Hash | `product:*`, `user:*`, `reservation:*`, `users:by_email`, `seq` | Fiches et compteurs | HSET, HGETALL, HINCRBY, HSETNX |
| Sorted Set | `products:expiry`, `merchant:*:products`, `*:reservations` | Urgence (score = date limite) et listes datées | ZADD, ZRANGEBYSCORE, ZREVRANGE, ZREM |
| GEO | `shops:locations` | Commerces proches | GEOADD, GEOSEARCH |

## Validation
Tests automatisés : droits, CRUD, recherche GEO, urgence, réservation, annulation, remise, et 30 réservations simultanées sur 10 unités (10 réussites).
