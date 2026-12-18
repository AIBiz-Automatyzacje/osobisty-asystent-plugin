#!/usr/bin/env python3
"""Zbiera z Pulsa (claude-cron) nieudane uruchomienia jobów z ostatnich dni dla reflecta.

Użycie (z roota vaulta):
    python3 {baseDir}/scripts/puls_awarie.py [--days 7] [--json]

Czyta lokalną instancję (http://localhost:$CLAUDE_CRON_PORT, domyślnie 7777) i, jeśli odpowiada,
instancję na serwerze przez proxy /api/vps/*. Wynik: awarie pogrupowane po jobie i przyczynie
(uruchomienia w odstępie do 10 minut to jeden incydent) oraz joby, których ostatni udany przebieg
zajął co najmniej 80% limitu czasu. Wyłączone joby są tylko policzone. Gdy Puls nie odpowiada,
skrypt mówi to jednym zdaniem i kończy się kodem 0. Tylko biblioteka standardowa.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ZLE = ("failed", "timeout")
OKNO_INCYDENTU = timedelta(minutes=10)
PROG_LIMITU = 0.8
MAKS_STRON = 5          # 5 × 200 uruchomień na status i instancję
LOG_PULSA = re.compile(r"^\[\+[\d.]+s\]")  # linie diagnostyczne Pulsa: CHUNK, CLOSE, TIMEOUT

WZORCE = [
    ("limit_uzycia", re.compile(r"hit your .{0,40}limit|usage limit|rate.?limit|credit balance", re.I)),
    ("siec", re.compile(r"fetch failed|ECONNREFUSED|ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|nie odpowiada|"
                        r"network error|socket hang up", re.I)),
    ("logowanie", re.compile(r"\b401\b|\b403\b|unauthorized|invalid api key|authentication|OAuth token", re.I)),
]


def czas(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def klasyfikuj(status, tekst):
    """Rodzaj przyczyny: limit_czasu | limit_uzycia | siec | logowanie | inne."""
    for nazwa, wz in WZORCE:
        if wz.search(tekst or ""):
            return nazwa
    return "limit_czasu" if status == "timeout" else "inne"


def przyczyna(run):
    """Jedno zdanie z logu: wynik sesji (stream-json), potem ostatnia linia błędu, potem error_msg."""
    for linia in reversed((run.get("stdout") or "").splitlines()):
        linia = linia.strip()
        if not linia.startswith("{"):
            continue
        try:
            o = json.loads(linia)
        except ValueError:
            continue
        if o.get("type") == "result" and o.get("is_error") and o.get("result"):
            return str(o["result"]).strip()[:300]
    linie = [l.strip() for l in (run.get("stderr") or "").splitlines() if l.strip()]
    wlasne = [l for l in linie if not LOG_PULSA.match(l)]
    if wlasne:
        return wlasne[-1][:300]
    for l in reversed(linie):
        if "TIMEOUT" in l:
            return re.sub(r"^\[\+[\d.]+s\]\s*", "", l)[:300]
    return (run.get("error_msg") or "brak komunikatu w logu").strip()[:300]


def pracowal_do_konca(run):
    """Przy limicie czasu: czy job jeszcze pisał, gdy go ubito (ostatni fragment < 60 s wcześniej)."""
    m = re.search(r"last chunk: ([\d.]+)s ago", run.get("stderr") or "")
    return None if not m else float(m.group(1)) < 60


def incydenty(runy):
    """Liczba incydentów: uruchomienia tego samego joba w odstępie do 10 minut liczą się raz."""
    czasy = sorted(t for t in (czas(r.get("started_at")) for r in runy) if t)
    n, poprzedni = 0, None
    for t in czasy:
        if poprzedni is None or t - poprzedni > OKNO_INCYDENTU:
            n += 1
        poprzedni = t
    return n


def grupuj(joby, zle_runy, szczegoly):
    """joby: lista jobów; zle_runy: metadane nieudanych; szczegoly: {id: pełny wiersz}."""
    # Grupa = job + status. Przyczynę bierzemy z pełnego logu NAJNOWSZEGO uruchomienia w grupie
    # (starsze mają tylko metadane), więc różne przyczyny tego samego statusu zlewają się w jedną.
    po_id = {j["id"]: j for j in joby}
    grupy, wylaczone = {}, {}
    for r in zle_runy:
        j = po_id.get(r.get("job_id"))
        if j is None:
            continue
        if not j.get("enabled"):
            wylaczone[j["name"]] = wylaczone.get(j["name"], 0) + 1
            continue
        grupy.setdefault((j["id"], r.get("status")), []).append(r)
    wynik = []
    for (job_id, status), runy in grupy.items():
        j = po_id[job_id]
        runy.sort(key=lambda r: str(r.get("started_at")))
        pelny = next((szczegoly[r["id"]] for r in reversed(runy) if r["id"] in szczegoly), runy[-1])
        tekst = przyczyna(pelny)
        rodzaj = klasyfikuj(status, tekst)
        g = {
            "job_id": job_id, "job": j["name"], "skill": j.get("skill_name") or "",
            "argumenty": j.get("arguments") or "", "cron": j.get("cron_expr") or "",
            "limit_min": round((j.get("timeout_ms") or 0) / 60000, 1),
            "ponowienia": j.get("max_retries"), "rodzaj": rodzaj, "przyczyna": tekst,
            "uruchomien": len(runy), "incydentow": incydenty(runy),
            "pierwsze": str(runy[0].get("started_at")), "ostatnie": str(runy[-1].get("started_at")),
        }
        if status == "timeout":
            g["pracowal_do_konca"] = pracowal_do_konca(pelny)
        wynik.append(g)
    wynik.sort(key=lambda g: (-g["incydentow"], g["job"]))
    return wynik, wylaczone


def blisko_limitu(joby, ostatnie):
    """Joby, których ostatni udany przebieg zajął ≥80% limitu czasu (następny może go przekroczyć)."""
    wynik = []
    for j in joby:
        if not j.get("enabled") or not j.get("timeout_ms"):
            continue
        udane = [r for r in ostatnie if r.get("job_id") == j["id"] and r.get("status") == "success"]
        udane.sort(key=lambda r: str(r.get("started_at")), reverse=True)
        trwania = []
        for r in udane[:3]:
            a, b = czas(r.get("started_at")), czas(r.get("finished_at"))
            if a and b:
                trwania.append(round((b - a).total_seconds() / 60, 1))
        if trwania and trwania[0] * 60000 >= PROG_LIMITU * j["timeout_ms"]:
            wynik.append({"job_id": j["id"], "job": j["name"], "limit_min": round(j["timeout_ms"] / 60000, 1),
                          "ostatnie_przebiegi_min": trwania})
    return wynik


def pobierz(url, timeout=20):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def lista(x, klucz):
    return x if isinstance(x, list) else (x or {}).get(klucz, [])


def zbierz(baza, prefiks, od):
    joby = lista(pobierz(f"{baza}/api/{prefiks}jobs"), "jobs")
    zle = []
    for status in ZLE:
        for strona in range(MAKS_STRON):
            porcja = lista(pobierz(f"{baza}/api/{prefiks}runs?status={status}&limit=200"
                                   f"&offset={strona * 200}&fields=meta"), "runs")
            swieze = [r for r in porcja if (czas(r.get("started_at")) or od) >= od]
            zle += swieze
            if len(porcja) < 200 or len(swieze) < len(porcja):
                break
    # Pełny log tylko dla najnowszego uruchomienia każdej pary (job, status): tani i wystarcza na przyczynę.
    szczegoly, widziane = {}, set()
    for r in sorted(zle, key=lambda r: str(r.get("started_at")), reverse=True):
        klucz = (r.get("job_id"), r.get("status"))
        if klucz in widziane:
            continue
        widziane.add(klucz)
        pelny = pobierz(f"{baza}/api/{prefiks}runs/{r['id']}", timeout=40)
        szczegoly[r["id"]] = pelny.get("run", pelny) if isinstance(pelny, dict) else r
    ostatnie = lista(pobierz(f"{baza}/api/{prefiks}runs/recent?per_job=5"), "runs")
    grupy, wylaczone = grupuj(joby, zle, szczegoly)
    return {"awarie": grupy, "wylaczone": wylaczone, "blisko_limitu": blisko_limitu(joby, ostatnie)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--base", default=f"http://localhost:{os.environ.get('CLAUDE_CRON_PORT', '7777')}")
    ap.add_argument("--json", action="store_true", help="wynik jako JSON zamiast tekstu")
    a = ap.parse_args()
    od = datetime.now(timezone.utc) - timedelta(days=a.days)
    wynik = {}
    for nazwa, prefiks in (("lokalnie", ""), ("serwer", "vps/")):
        try:
            wynik[nazwa] = zbierz(a.base, prefiks, od)
        except Exception as err:  # brak Pulsa albo brak instancji na serwerze to nie błąd reflecta
            wynik[nazwa] = {"niedostepny": str(err)[:120]}
    if a.json:
        print(json.dumps(wynik, ensure_ascii=False, indent=1))
        return
    if all("niedostepny" in w for w in wynik.values()):
        print("Puls nie odpowiada: pomijam krok z awariami jobów.")
        return
    for nazwa, w in wynik.items():
        if "niedostepny" in w:
            print(f"== {nazwa}: instancja nie odpowiada, pominięta")
            continue
        print(f"== {nazwa}: awarie z {a.days} dni")
        if not w["awarie"]:
            print("   brak")
        for g in w["awarie"]:
            dodatek = ""
            if g["rodzaj"] == "limit_czasu":
                dodatek = {True: " · ubity w trakcie pracy", False: " · ubity po ciszy"}.get(
                    g.get("pracowal_do_konca"), "")
            print(f"   job {g['job_id']} „{g['job']}” (skill: {g['skill'] or 'brak'} {g['argumenty']}) · "
                  f"{g['rodzaj']} · incydentów {g['incydentow']}, uruchomień {g['uruchomien']} · "
                  f"limit {g['limit_min']} min{dodatek}")
            print(f"      {g['pierwsze']} → {g['ostatnie']} · {g['przyczyna']}")
        for n, ile in w["wylaczone"].items():
            print(f"   (wyłączony job „{n}”: {ile} nieudanych, pominięty)")
        for b in w["blisko_limitu"]:
            print(f"   blisko limitu: job {b['job_id']} „{b['job']}” · ostatnie udane przebiegi "
                  f"{b['ostatnie_przebiegi_min']} min przy limicie {b['limit_min']} min")


if __name__ == "__main__":
    main()
