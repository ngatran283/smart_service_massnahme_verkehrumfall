# Analyse-Service – API

Basis-URL: `http://localhost:8000`

## `POST /analyse` – Unfallmeldung auswerten
Aufruf durch ThingsBoard (Rule Chain) für jede Meldung.

**Input**
```json
{"ts_ms": 1767225600000, "Zelle": "998_4309", "schwer": 1, "Stunde": 22,
 "Knoten": "No junction", "Area": "Residential areas", "Licht": "Darkness - no lighting",
 "Kollision": "Collision with roadside objects", "Ursache": "Overspeed", "Alter": "18-30",
 "latitude": 9.0125, "longitude": 38.7609}
```

**Output**
```json
{"zelle": "998_4309", "unfaelle_90T": 18, "schwer_90T": 7, "ueberschuss_90T": 4.0,
 "relevant": true, "massnahme_id": "M1, M7",
 "massnahme": "Abendliche Geschwindigkeitskontrollen, Tempo 30, Verkehrsberuhigung"}
```

## `POST /neuberechnen` – Hotspots und KPIs
Automatisch alle 60 s.

**Input:** kein Body

**Output**
```json
{"vermiedene_schwere_Unfaelle_DiD": 11.5, "Kosten_je_vermiedenem_Unfall_EUR": 5658,
 "Umsetzungsquote_Prozent": 67, "Aktualisierungsdauer_s": 0.005,
 "Durchschnitt_schwer_Prozent": 16.9,
 "Hotspots": "Zelle 1000_4309, Zelle 1000_4308, Zelle 992_4307"}
```

## `POST /entdecken` – neue Problemsituationen
Automatisch alle 10 Minuten.

**Input:** kein Body

**Output**
```json
{"neu": [{"situation": "nicht Überholen/Gegenspur & freie Strecke & Fahrer unter 18",
          "n": 160, "schwer": 40, "anteil": 25.0, "ueberschuss": 13.0,
          "abgedeckt_prozent": 42, "status": "NEU"}],
 "alle": ["…"]}
```