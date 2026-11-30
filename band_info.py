#!/usr/bin/env python3
"""
band_info.py - Zeigt Infos zu einer Band aus der offenen MusicBrainz-Datenbank.

Gibt zu einem eingegebenen Bandnamen aus:
  - Gründungsjahr / -datum und (falls aufgelöst) Auflösungsdatum
  - Herkunftsland
  - Mitglieder (inkl. ehemalige) mit Geburtsdatum, soweit bekannt

Benutzung:
  python band_info.py "The Beatles"
  python band_info.py "Metallica" "Nirvana"        # mehrere Bands
  python band_info.py "The Beatles" --csv beatles.csv   # zusaetzlich CSV speichern
  python band_info.py                               # fragt interaktiv nach dem Namen

Datenquelle: https://musicbrainz.org  (CC0 / frei)
"""

import sys
import csv
import time
import json
import argparse
import urllib.parse
import urllib.request

API = "https://musicbrainz.org/ws/2"
# MusicBrainz verlangt einen aussagekraeftigen, aber neutralen User-Agent.
USER_AGENT = "BandInfoTool/1.0 (lokales Hobby-Tool)"


def _get(url):
    """Holt JSON von einer URL mit gesetztem User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def suche_band(name):
    """Sucht eine Gruppe (Band) und gibt die beste Treffer-ID + Name zurueck."""
    q = urllib.parse.urlencode({
        "query": f'artist:"{name}" AND type:group',
        "fmt": "json",
        "limit": 5,
    })
    data = _get(f"{API}/artist?{q}")
    treffer = data.get("artists", [])
    if not treffer:
        # Fallback: ohne Typ-Einschraenkung
        q = urllib.parse.urlencode({"query": name, "fmt": "json", "limit": 5})
        data = _get(f"{API}/artist?{q}")
        treffer = data.get("artists", [])
    if not treffer:
        return None
    # Bester Treffer = hoechster score
    treffer.sort(key=lambda a: a.get("score", 0), reverse=True)
    best = treffer[0]
    return best["id"], best.get("name", name)


def band_details(mbid):
    """Holt Details inkl. Mitglieder-Beziehungen zu einer Band-ID."""
    time.sleep(1.1)  # MusicBrainz: max. ~1 Anfrage/Sekunde
    q = urllib.parse.urlencode({"inc": "artist-rels", "fmt": "json"})
    return _get(f"{API}/artist/{mbid}?{q}")


def mitglied_geburtsdatum(artist_mbid):
    """Holt das Geburts-/Lebensdatum eines einzelnen Mitglieds."""
    time.sleep(1.1)
    q = urllib.parse.urlencode({"fmt": "json"})
    try:
        data = _get(f"{API}/artist/{artist_mbid}?{q}")
    except Exception:
        return None
    return data.get("life-span", {}).get("begin")


def sammle_band(name):
    """Fragt eine Band ab und gibt ein strukturiertes Ergebnis-Dict zurueck."""
    res = suche_band(name)
    if not res:
        return None
    mbid, echter_name = res
    details = band_details(mbid)

    ls = details.get("life-span", {})
    land = details.get("country") or details.get("area", {}).get("name", "")

    mitglieder = []
    for rel in details.get("relations", []):
        if rel.get("type") == "member of band":
            art = rel.get("artist", {})
            member_mbid = art.get("id")
            mitglieder.append({
                "name": art.get("name", "?"),
                "geburtsdatum": mitglied_geburtsdatum(member_mbid) if member_mbid else None,
                "ehemalig": rel.get("ended", False),
                "von": rel.get("begin") or "",
                "bis": rel.get("end") or "",
            })

    return {
        "band": echter_name,
        "gegruendet": ls.get("begin", ""),
        "aufgeloest": ls.get("end", "") if ls.get("ended") else "",
        "land": land,
        "mitglieder": mitglieder,
    }


def drucke_band(info):
    """Gibt ein Band-Ergebnis-Dict lesbar auf der Konsole aus."""
    print("\n" + "=" * 50)
    print(f"  {info['band']}")
    print("=" * 50)
    print(f"  Gegruendet : {info['gegruendet'] or 'unbekannt'}")
    if info["aufgeloest"]:
        print(f"  Aufgeloest : {info['aufgeloest']}")
    print(f"  Land       : {info['land'] or 'unbekannt'}")

    print(f"\n  Mitglieder ({len(info['mitglieder'])}):")
    if not info["mitglieder"]:
        print("    (keine Mitgliederdaten vorhanden)")
    for m in info["mitglieder"]:
        status = "ehemalig" if m["ehemalig"] else "aktiv"
        zeit = f"{m['von']}–{m['bis']}".strip("–")
        print(f"    - {m['name']}")
        print(f"        Geburtsdatum: {m['geburtsdatum'] or 'unbekannt'}")
        print(f"        In der Band : {zeit or 'unbekannt'} ({status})")
    print()


def schreibe_csv(pfad, ergebnisse):
    """Schreibt alle Ergebnisse als eine CSV-Datei (eine Zeile je Mitglied)."""
    spalten = [
        "band", "gegruendet", "aufgeloest", "land",
        "mitglied", "geburtsdatum", "in_band_von", "in_band_bis", "status",
    ]
    with open(pfad, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=spalten)
        w.writeheader()
        for info in ergebnisse:
            if not info["mitglieder"]:
                w.writerow({
                    "band": info["band"], "gegruendet": info["gegruendet"],
                    "aufgeloest": info["aufgeloest"], "land": info["land"],
                })
                continue
            for m in info["mitglieder"]:
                w.writerow({
                    "band": info["band"],
                    "gegruendet": info["gegruendet"],
                    "aufgeloest": info["aufgeloest"],
                    "land": info["land"],
                    "mitglied": m["name"],
                    "geburtsdatum": m["geburtsdatum"] or "",
                    "in_band_von": m["von"],
                    "in_band_bis": m["bis"],
                    "status": "ehemalig" if m["ehemalig"] else "aktiv",
                })
    print(f"CSV gespeichert: {pfad}  ({len(ergebnisse)} Band(s))")


def main():
    parser = argparse.ArgumentParser(
        description="Band-Infos (Gruendung, Land, Mitglieder, Geburtsdaten) aus MusicBrainz."
    )
    parser.add_argument("namen", nargs="*", help="ein oder mehrere Bandnamen")
    parser.add_argument("--csv", metavar="DATEI", help="Ergebnisse zusaetzlich als CSV speichern")
    args = parser.parse_args()

    namen = args.namen
    if not namen:
        eingabe = input("Bandname (oder mehrere, mit Komma getrennt): ").strip()
        namen = [n.strip() for n in eingabe.split(",") if n.strip()]

    ergebnisse = []
    for name in namen:
        print(f"\nSuche nach: {name} ...")
        try:
            info = sammle_band(name)
        except Exception as e:
            print(f"  Fehler bei '{name}': {e}")
            continue
        if not info:
            print("  -> Keine Band gefunden.")
            continue
        drucke_band(info)
        ergebnisse.append(info)

    if args.csv and ergebnisse:
        schreibe_csv(args.csv, ergebnisse)


if __name__ == "__main__":
    main()
