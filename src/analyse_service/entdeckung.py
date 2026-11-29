"""
Erkennung neuer Problemsituationen (lernfähiger Teil des Smart Service).

Ein kleiner Entscheidungsbaum sucht ohne Vorgabe von Regeln nach Situationen mit vielen schweren
Unfällen. Jedes Blatt des Baums ist eine Situation. Für jedes Blatt wird geprüft:
  1. Ist es auffällig?      Überschuss > 0 und untere Grenze des 95-%-Konfidenzintervalls (Wilson)
                            über dem stadtweiten Durchschnitt
  2. Ist es abgedeckt?      Erfüllen mind. 50 % der Unfälle im Blatt eine Regel aus dem Katalog M1–M7?
Auffällig und nicht abgedeckt → Status "NEU" → Meldung an die Verkehrsbehörde (Human-in-the-loop).
Die Behörde entscheidet, ob eine neue Maßnahme (M8 …) in katalog.py aufgenommen wird.

Merkmale: nur Felder, die in jeder Unfallmeldung enthalten sind (Wetter und Wochentag fehlen im Feed).
"""
import math

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, _tree

try:
    from katalog import KATALOG
except ImportError:
    from katalog import katalog as KATALOG

# kurze Feldnamen aus der Unfallmeldung → Originalspalten des Datensatzes (für den Katalog im Notebook-Format)
SPALTEN = {"Knoten": "Types_of_Junction", "Area": "Area_accident_occured", "Licht": "Light_conditions",
           "Kollision": "Type_of_collision", "Ursache": "Cause_of_accident", "Alter": "Age_band_of_driver"}


def abend_nacht(u):
    return u["Stunde"] >= 20 or u["Stunde"] <= 5


MERKMALE = {
    "Abend/Nacht":           abend_nacht,
    "freie Strecke":         lambda u: u["Knoten"] == "No junction",
    "Wohngebiet":            lambda u: u["Area"] == "Residential areas",
    "Bürogebiet":            lambda u: u["Area"] == "Office areas",
    "Dunkelheit":            lambda u: str(u["Licht"]).startswith("Darkness"),
    "Dunkelheit ohne Licht": lambda u: u["Licht"] == "Darkness - no lighting",
    "Fußgänger":             lambda u: u["Kollision"] == "Collision with pedestrians",
    "Objekt am Rand":        lambda u: u["Kollision"] == "Collision with roadside objects",
    "Fahrer unter 18":       lambda u: u["Alter"] == "Under 18",
    "Überholen/Gegenspur":   lambda u: u["Ursache"] in ("Overtaking", "Driving to the left"),
}
NAMEN = list(MERKMALE)

def regel_id(m):
    return m.get("ID", m.get("id"))


def regel_treffer(unfaelle, katalog):
    treffer = {}
    df = None
    for m in katalog:
        if "Bedingung" in m:
            if df is None:
                df = pd.DataFrame(list(unfaelle)).rename(columns=SPALTEN)
                df["Abend_Nacht"] = ((df["Stunde"] >= 20) | (df["Stunde"] <= 5)).astype(int)
            treffer[regel_id(m)] = np.asarray(m["Bedingung"](df), dtype=bool)
        else:
            treffer[regel_id(m)] = np.array([bool(m["bedingung"](u)) for u in unfaelle])
    return treffer


def wilson_unten(s, n, z=1.96):
    """Untere Grenze des 95-%-Konfidenzintervalls für den Anteil s/n (Wilson)."""
    if n == 0:
        return 0.0
    p = s / n
    mitte = p + z * z / (2 * n)
    rand = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mitte - rand) / (1 + z * z / n)


def entdecken(unfaelle, basis=None, max_tiefe=3, min_blatt=150, min_abdeckung=0.5):
    """Liefert alle Situationen (Blätter) mit Status, sortiert nach Überschuss.
    unfaelle: Liste von dicts (Felder wie in der Unfallmeldung, dazu "schwer" 0/1)
    basis:    stadtweiter Anteil schwerer Unfälle; ohne Angabe aus den Daten berechnet
    """
    if len(unfaelle) < 2 * min_blatt:
        return []
    X = [[int(bool(f(u))) for f in MERKMALE.values()] for u in unfaelle]
    y = np.array([u["schwer"] for u in unfaelle])
    basis = basis if basis is not None else y.mean()

    baum = DecisionTreeClassifier(max_depth=max_tiefe, min_samples_leaf=min_blatt, random_state=0).fit(X, y)
    t = baum.tree_
    treffer = regel_treffer(unfaelle, KATALOG)
    irgendeine = np.any(list(treffer.values()), axis=0) if treffer else np.zeros(len(y), bool)

    def pfade(knoten=0, bed=()):                       # Weg von der Wurzel zu jedem Blatt
        if t.feature[knoten] == _tree.TREE_UNDEFINED:
            yield knoten, bed
            return
        name = NAMEN[t.feature[knoten]]
        yield from pfade(t.children_left[knoten], bed + (f"nicht {name}",))
        yield from pfade(t.children_right[knoten], bed + (name,))

    blatt_von = baum.apply(X)
    ergebnis = []
    for knoten, bed in pfade():
        idx = blatt_von == knoten
        n, s = int(idx.sum()), int(y[idx].sum())
        ueberschuss = s - n * basis
        abgedeckt = float(irgendeine[idx].mean())
        je_regel = {rid: float(tr[idx].mean()) for rid, tr in treffer.items()}
        beste = max(je_regel, key=je_regel.get) if je_regel else "–"

        if ueberschuss <= 0 or wilson_unten(s, n) <= basis:
            status = "unauffällig"
        elif abgedeckt >= min_abdeckung:
            status = f"abgedeckt (v. a. {beste})"
        else:
            status = "NEU"
        ergebnis.append({"situation": " & ".join(bed), "n": n, "schwer": s,
                         "anteil": round(s / n * 100, 1), "ueberschuss": round(float(ueberschuss), 1),
                         "abgedeckt_prozent": int(round(abgedeckt * 100)), "status": status})
    return sorted(ergebnis, key=lambda e: e["ueberschuss"], reverse=True)
