# Démo
1. `python scripts/init_redis.py --reset` puis `python app.py`.
2. Explorer : ordre par date limite, puis ville = Bizerte, rayon 10 km.
3. `client@demo.tn` / `demo1234` : réserver, puis essayer de dépasser le stock.
4. `boulangerie@demo.tn` : confirmer la remise, publier un surplus.
5. redis-cli : `ZRANGE products:expiry 0 -1 WITHSCORES`, `HGETALL product:1`, `GEOSEARCH shops:locations FROMLONLAT 9.8739 37.2744 BYRADIUS 20 km WITHDIST`, `TYPE shops:locations`.
