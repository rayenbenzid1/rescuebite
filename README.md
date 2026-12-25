# RescueBite

Plateforme de gestion des surplus alimentaires : **Flask + Redis**, 100 % locale, gratuite, sans API externe.

## 1. Prérequis (Windows)
- Python 3.10+ (`py --version`) — cochez « Add Python to PATH » à l'installation.
- Redis **6.2 ou plus** (GEOSEARCH). Le plus simple : **Docker Desktop**. Alternative : WSL (voir plus bas).

## 2. Installer et démarrer Redis
Avec Docker (PowerShell) :
```powershell
docker run -d --name rescuebite-redis -p 6379:6379 redis:7
docker exec rescuebite-redis redis-cli ping      # doit répondre PONG
```
Redémarrer plus tard : `docker start rescuebite-redis`.

Alternative WSL (Ubuntu) : `wsl --install`, puis dans Ubuntu :
`sudo apt update && sudo apt install -y redis-server && sudo service redis-server start && redis-cli ping`

## 3. Environnement Python et dépendances
```powershell
cd rescuebite-ai
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
(Si l'activation est bloquée : `Set-ExecutionPolicy -Scope Process Bypass`.)

## 4. Configuration
```powershell
copy .env.example .env
```
Modifiez `SECRET_KEY` et, si besoin, `REDIS_URL` (défaut `redis://localhost:6379/0`).

## 5. Données de démonstration
```powershell
python scripts/init_redis.py --reset
```
Comptes (mot de passe `demo1234`) : `client@demo.tn`, `boulangerie@demo.tn`, `patisserie@demo.tn`, `traiteur@demo.tn`, `epicerie@demo.tn`.

## 6. Lancer
```powershell
python app.py
```
Ouvrir http://localhost:5000 (ou lancer `run.bat`, qui fait les étapes 5-6 et vérifie Redis).

## 7. Tests
```powershell
python -m pytest tests -q
```
Les tests utilisent la base Redis n°15 (vidée à chaque test) ; votre base 0 n'est pas touchée.

Structures Redis : Hash, Sorted Set, GEO (voir `docs/RAPPORT.md`).
