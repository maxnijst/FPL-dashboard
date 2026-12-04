# FPL dashboard – Sit down comedy

Dashboard voor FPL-competitie 624478. De data wordt elke avond rond 23:30 (NL-tijd, winter) via GitHub Actions opgehaald en in `data.json` gezet.

| Bestand | Functie |
|---|---|
| `index.html` | Dashboard (nu placeholder), laadt `data.json` via de knop "Ververs data" |
| `data.json` | Stand + punten per gameweek per team |
| `fetch_fpl.py` | Haalt data op uit de FPL-API |
| `.github/workflows/update-fpl.yml` | Dagelijkse automatische update |

Handmatig verversen: tab **Actions** → **Update FPL data** → **Run workflow**.
Zomertijd: zet de cron in `update-fpl.yml` om naar `"30 21 * * *"`.
