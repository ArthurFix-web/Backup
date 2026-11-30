#!/usr/bin/env python3
"""
band_info.py - Zeigt Infos zu einer Band aus der offenen MusicBrainz-Datenbank.

Gibt zu einem eingegebenen Bandnamen aus:
  - Gründungsjahr / -datum und (falls aufgelöst) Auflösungsdatum
  - Herkunftsland
  - Mitglieder (inkl. ehemalige) mit Geburtsdatum, soweit bekannt

Benutzung:
  python band_info.py "The Beatles"
  python band_info.py            # fragt dann interaktiv nach dem Namen

Datenquelle: https://musicbrainz.org  (CC0 / frei)
"""

import sys
import time
import json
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


def zeige_band(name):
    print(f"\nSuche nach: {name} ...")
    res = suche_band(name)
    if not res:
        print("  -> Keine Band gefunden.")
        return
    mbid, echter_name = res
    details = band_details(mbid)

    ls = details.get("life-span", {})
    land = details.get("country") or details.get("area", {}).get("name", "unbekannt")

    print("\n" + "=" * 50)
    print(f"  {echter_name}")
    print("=" * 50)
    print(f"  Gegruendet : {ls.get('begin', 'unbekannt')}")
    if ls.get("ended"):
        print(f"  Aufgeloest : {ls.get('end', 'unbekannt')}")
    print(f"  Land       : {land}")

    # Mitglieder aus den Beziehungen filtern
    mitglieder = []
    for rel in details.get("relations", []):
        if rel.get("type") == "member of band":
            art = rel.get("artist", {})
            mitglieder.append({
                "name": art.get("name", "?"),
                "mbid": art.get("id"),
                "ehemalig": rel.get("ended", False),
                "von": (rel.get("begin") or ""),
                "bis": (rel.get("end") or ""),
            })

    print(f"\n  Mitglieder ({len(mitglieder)}):")
    if not mitglieder:
        print("    (keine Mitgliederdaten vorhanden)")
    for m in mitglieder:
        geb = mitglied_geburtsdatum(m["mbid"]) if m["mbid"] else None
        status = "ehemalig" if m["ehemalig"] else "aktiv"
        zeit = f"{m['von']}–{m['bis']}".strip("–")
        print(f"    - {m['name']}")
        print(f"        Geburtsdatum: {geb or 'unbekannt'}")
        print(f"        In der Band : {zeit or 'unbekannt'} ({status})")
    print()


def main():
    if len(sys.argv) > 1:
        namen = [" ".join(sys.argv[1:])]
    else:
        eingabe = input("Bandname (oder mehrere, mit Komma getrennt): ").strip()
        namen = [n.strip() for n in eingabe.split(",") if n.strip()]

    for name in namen:
        try:
            zeige_band(name)
        except Exception as e:
            print(f"  Fehler bei '{name}': {e}")


if __name__ == "__main__":
    main()
