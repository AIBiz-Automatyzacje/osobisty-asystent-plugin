#!/usr/bin/env python3
"""Renderuje raport reflecta (JSON z propozycjami) do strony HTML do przeglądu.

Użycie (z roota vaulta):
    python3 {baseDir}/scripts/render_report.py \
        [--in .claude/_reflect-pending.json] [--out .claude/_reflect-raport.html]

Strona: zakładka na każdy plik docelowy oraz zbiorcze „Skille” i „Joby Pulsa”, przy każdej
propozycji „Biorę” / „Nie biorę”.
Decyzje trzyma localStorage przeglądarki; pasek na dole składa komendę
`/reflect apply 1,4,7` do skopiowania. Tylko biblioteka standardowa.
"""
import argparse
import html
import json
import sys
from pathlib import Path

# Kolejność zakładek i opis pliku zrozumiały bez znajomości vaulta.
PLIKI = [
    ("persona.md", "Jak z Tobą pracuję",
     "Twoje instrukcje dla mnie: kiedy pytam o zgodę, w jakiej formie oddaję robotę, "
     "co sprawdzam, zanim coś powiem, czego mam nie robić."),
    ("soul.md", "Mój charakter",
     "Jakim jestem partnerem: ton, bezpośredniość, humor. Zmieniam tylko na Twoją wyraźną prośbę."),
    ("voice-of-tone.md", "Jak piszę w Twoim imieniu",
     "Styl tekstów, które czytają inni: wpisy, maile, odpowiedzi w społeczności, opisy lekcji."),
    ("CLAUDE.md", "Mapa vaulta",
     "Gdzie co leży, jakich skilli używam do czego, konwencje plików i serwery. "
     "Czytam to na starcie każdej sesji."),
]

# Zakładki zbiorcze: `plik` propozycji to prefiks + cel („skill:nazwa”, „puls:11”).
GRUPY = [
    ("skill:", "skille", "Skille", "instrukcje narzędzi",
     "Poprawki w instrukcjach konkretnych narzędzi. Błąd naprawiam tam, gdzie powstał, "
     "zamiast dopisywać kolejną zasadę czytaną w każdej sesji."),
    ("puls:", "puls", "Joby Pulsa", "zadania automatyczne",
     "Zadania, które uruchamiają się same i w tym tygodniu padały albo były blisko limitu czasu. "
     "„Biorę” zmienia ustawienie joba w Pulsie."),
]


def grupa(plik):
    """Krotka z GRUPY dla propozycji „skill:…”/„puls:…” (z niepustym celem) albo None."""
    for g in GRUPY:
        if str(plik).startswith(g[0]) and len(str(plik)) > len(g[0]):
            return g
    return None


RODZAJ = {
    "nowa": "Nowa zasada",
    "dopisek": "Dopisek do zasady, którą już masz",
    "zmiana": "Zmiana istniejącego zapisu",
    "usuniecie": "Usunięcie zapisu",
}


def e(s):
    return html.escape(str(s or ""), quote=True)


def karta(p):
    pid = int(p["id"])
    cytaty = "".join(f"<li>{e(c)}</li>" for c in p.get("cytaty") or [])
    cytaty_html = f'<ul class="quotes">{cytaty}</ul>' if cytaty else ""
    stare = p.get("stare") or ""
    nowe = p.get("nowe") or ""
    zapis = ""
    if stare:
        zapis += f'<div class="old"><span>Było</span><p>{e(stare)}</p></div>'
    if nowe:
        zapis += f'<div class="new"><span>{"Będzie" if stare else "Dopiszę"}</span><p>{e(nowe)}</p></div>'
    skad = ""
    if p.get("dlaczego") or cytaty_html:
        dl = f'<p>{e(p["dlaczego"])}</p>' if p.get("dlaczego") else ""
        skad = f'<div class="block"><h4>Skąd to wiem</h4>{dl}{cytaty_html}</div>'
    sekcja = f' · {e(p["sekcja"])}' if p.get("sekcja") else ""
    sila = f'<span class="pill pill-ghost">{e(p["sila"])}</span>' if p.get("sila") else ""
    g = grupa(p.get("plik"))
    cel, szczegoly = "", "Dokładny tekst w pliku"
    if g and g[0] == "skill:":
        cel = f'<span class="pill pill-cel">skill: {e(p["plik"][len(g[0]):])}</span>'
        szczegoly = "Dokładny tekst w instrukcji skilla"
    elif g:
        cel = f'<span class="pill pill-cel">job: {e(p.get("sekcja") or p["plik"][len(g[0]):])}</span>'
        szczegoly, sekcja = "Dokładna zmiana ustawienia", ""
    rodzaj = "Zmiana ustawienia joba" if g and g[0] == "puls:" else RODZAJ.get(p.get("rodzaj"), p.get("rodzaj", ""))
    return f"""
<article class="card" data-id="{pid}">
  <div class="card-top">
    <span class="num">#{pid}</span>
    <span class="pill">{e(rodzaj)}</span>
    {cel}{sila}
  </div>
  <h3>{e(p["tytul"])}</h3>
  <div class="block">
    <h4>Co się zmieni</h4>
    <p>{e(p["co_sie_zmieni"])}</p>
  </div>
  {skad}
  <details>
    <summary>{szczegoly}{sekcja}</summary>
    <div class="diff">{zapis}</div>
  </details>
  <div class="actions">
    <button class="btn yes" data-v="tak">Biorę</button>
    <button class="btn no" data-v="nie">Nie biorę</button>
  </div>
</article>"""


# Link do strony zbiorczej raportów; pokazuje się tylko w vaulcie, który ją ma.
POWROT = '<a class="powrot" href="../Zasoby/Raporty/index.html" aria-label="Wróć do listy raportów">← <span>Raporty</span></a>'


def render(data, vault=""):
    props = data.get("propozycje") or []
    tabs, panels = [], []
    first = True
    for plik, nazwa, opis in PLIKI:
        items = [p for p in props if p.get("plik") == plik]
        tab_id = plik.replace(".", "-")
        tabs.append(
            f'<button class="tab{" active" if first else ""}" data-tab="{tab_id}">'
            f'<b>{e(nazwa)}</b><small>{e(plik)} · {len(items)}</small></button>'
        )
        body = "".join(karta(p) for p in items) or \
            '<p class="empty">W tym tygodniu bez propozycji do tego pliku.</p>'
        panels.append(
            f'<section class="panel{" active" if first else ""}" id="{tab_id}">'
            f'<p class="file-intro"><b>{e(plik)}</b>: {e(opis)}</p>{body}</section>'
        )
        first = False
    for prefiks, tab_id, nazwa, podpis, opis in GRUPY:
        items = [p for p in props if grupa(p.get("plik")) and p["plik"].startswith(prefiks)]
        tabs.append(f'<button class="tab" data-tab="{tab_id}"><b>{e(nazwa)}</b>'
                    f'<small>{e(podpis)} · {len(items)}</small></button>')
        body = "".join(karta(p) for p in items) or \
            '<p class="empty">W tym tygodniu bez propozycji w tej zakładce.</p>'
        panels.append(f'<section class="panel" id="{tab_id}">'
                      f'<p class="file-intro"><b>{e(nazwa)}</b>: {e(opis)}</p>{body}</section>')

    pominiete = "".join(
        f'<li><b>{e(x.get("co"))}</b>: {e(x.get("dlaczego"))}</li>'
        for x in data.get("pominiete") or []
    )
    pokrycie = "".join(f"<li>{e(x)}</li>" for x in data.get("pokrycie_uwagi") or [])
    extra = ""
    if pominiete or pokrycie:
        extra = '<details class="extra"><summary>Co świadomie pominąłem i jak dokładnie przeczytałem logi</summary>'
        if pominiete:
            extra += f"<h4>Pominięte</h4><ul>{pominiete}</ul>"
        if pokrycie:
            extra += f"<h4>Pokrycie logów</h4><ul>{pokrycie}</ul>"
        extra += "</details>"

    meta = (f'{e(data.get("zakres", ""))} · {e(data.get("sesje", "?"))} sesji · '
            f'przeczytane {e(data.get("pokrycie", "?"))} linii logów')
    raport_id = e(data.get("wygenerowane", "raport"))
    ids = json.dumps([int(p["id"]) for p in props])

    return TEMPLATE.replace("{{TABS}}", "".join(tabs)) \
        .replace("{{PANELS}}", "".join(panels)) \
        .replace("{{EXTRA}}", extra) \
        .replace("{{META}}", meta) \
        .replace("{{DATA}}", raport_id) \
        .replace("{{COUNT}}", str(len(props))) \
        .replace("{{IDS}}", ids) \
        .replace("{{POWROT}}", POWROT if Path("Zasoby/Raporty/index.html").exists() else "") \
        .replace("{{VAULT}}", json.dumps(vault))


TEMPLATE = r"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reflect · propozycje</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{--ink:#141414;--canvas:#FAF8F4;--card:#fff;--alt:#F6F3EC;--accent:#E8590C;--muted:#6E6A61;--line:#E5E1D8;--ok:#2F9E44;--no:#9a958a}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;
 background-image:linear-gradient(rgba(20,20,20,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(20,20,20,.045) 1px,transparent 1px);background-size:32px 32px;padding-bottom:120px}
.wrap{max-width:860px;margin:0 auto;padding:40px 16px}
.eyebrow{color:var(--muted);font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase}
h1{font-family:'Archivo Black',sans-serif;text-transform:uppercase;letter-spacing:-.02em;font-size:40px;line-height:1.05;margin:8px 0 12px}
h1 mark{background:var(--accent);color:#fff;padding:0 8px}
.lead{font-size:18px;max-width:640px;margin:0 0 6px}
.meta{color:var(--muted);font-size:14px;margin:0 0 28px}
.how{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 20px;margin-bottom:28px}
.how ol{margin:6px 0 0;padding-left:20px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px;position:sticky;top:0;background:var(--canvas);padding:10px 0;z-index:2}
.tab{border:2px solid var(--ink);background:var(--card);border-radius:10px;padding:8px 14px;cursor:pointer;text-align:left;font:inherit;color:var(--ink)}
.tab b{display:block;font-size:15px}.tab small{color:var(--muted);font-size:12px}
.tab.active{background:var(--ink);color:#fff;box-shadow:3px 3px 0 var(--accent)}.tab.active small{color:#ddd}
.panel{display:none}.panel.active{display:block}
.file-intro{color:var(--muted);margin:0 0 18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin-bottom:16px;box-shadow:0 2px 10px rgba(20,20,20,.05);transition:opacity .2s}
.card.tak{border-color:var(--ok);box-shadow:0 0 0 2px var(--ok)}
.card.nie{opacity:.5}
.card-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.num{font-family:'Archivo Black',sans-serif;color:var(--accent);font-size:18px}
.pill{background:var(--accent);color:#fff;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;border-radius:99px;padding:3px 10px}
.pill-ghost{background:#fff;color:var(--ink);border:1px solid var(--line)}
.pill-cel{background:var(--ink);text-transform:none;letter-spacing:0}
h3{font-size:20px;line-height:1.3;margin:10px 0 12px}
h4{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 0 4px}
.block{margin-bottom:12px}.block p{margin:0}
.quotes{margin:8px 0 0;padding-left:18px;color:#3a3833;font-size:15px}.quotes li{margin-bottom:4px}
details summary{cursor:pointer;color:var(--muted);font-size:14px;font-weight:600}
.diff{margin-top:10px;display:grid;gap:8px}
.diff span{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em}
.diff p{margin:2px 0 0;font-size:14px}
.old{background:#f3efe7;border-left:3px solid var(--no);padding:8px 12px;border-radius:6px}.old p{text-decoration:line-through;color:var(--muted)}
.new{background:#eef7f0;border-left:3px solid var(--ok);padding:8px 12px;border-radius:6px}
.actions{display:flex;gap:10px;margin-top:16px}
.btn{font:600 15px Inter,sans-serif;border-radius:10px;padding:9px 18px;cursor:pointer;border:2px solid var(--ink);background:#fff;color:var(--ink)}
.btn.yes.on{background:var(--ok);border-color:var(--ok);color:#fff}
.btn.no.on{background:var(--ink);color:#fff}
.empty{color:var(--muted);font-style:italic}
.extra{background:var(--alt);border:1px solid var(--line);border-radius:14px;padding:14px 20px;margin-top:28px;font-size:15px}
.bar{position:fixed;left:0;right:0;bottom:0;background:var(--ink);color:#fff;z-index:5}
.bar .in{max-width:860px;margin:0 auto;padding:12px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.bar .stat{font-size:14px}.bar .stat b{color:var(--accent)}
.bar code{background:#2a2a2a;padding:6px 10px;border-radius:6px;font-size:14px;flex:1;min-width:180px;overflow-wrap:anywhere}
.bar button{font:700 14px Inter,sans-serif;background:var(--accent);color:#fff;border:0;border-radius:8px;padding:9px 14px;cursor:pointer}
.bar button.ghost{background:transparent;border:1px solid #666;color:#ddd}
@media (max-width:600px){h1{font-size:30px}}
.powrot{display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 14px;margin:0 0 24px;border:2px solid #141414;border-radius:10px;background:#fff;color:#141414;font:600 14px/1 Inter,system-ui,sans-serif;text-decoration:none}
.powrot:hover{background:#141414;color:#fff}.powrot:focus-visible{outline:3px solid #E8590C;outline-offset:2px}
@media(min-width:1140px){.powrot{position:fixed;top:20px;left:16px;z-index:20;margin:0}}
</style></head><body>
<div class="wrap">
  {{POWROT}}
  <div class="eyebrow">Reflect · przegląd tygodnia</div>
  <h1>Czego się <mark>nauczyłem</mark> o pracy z Tobą</h1>
  <p class="lead">Propozycje zmian w moich instrukcjach do przejrzenia: {{COUNT}}. Każda mówi, co zrobię inaczej i po czym to poznałem.</p>
  <p class="meta">{{META}}</p>
  <div class="how"><b>Jak to przejrzeć</b>
    <ol><li>Przeklikaj zakładki i przy każdej propozycji kliknij „Biorę” albo „Nie biorę”.</li>
    <li>Na dole kliknij „Wyślij do Claude”. Claude naniesie to, co wziąłeś, jako sesja w tle (podgląd w „claude agents”). Gdyby nie ruszyła, „Kopiuj” wrzuca komendę do schowka.</li>
    <li>Wchodzi tylko to, co wziąłeś. Reszta przepada, a jeśli wróci w kolejnym tygodniu, znów ją zobaczysz.</li></ol>
  </div>
  <nav class="tabs">{{TABS}}</nav>
  {{PANELS}}
  {{EXTRA}}
</div>
<div class="bar"><div class="in">
  <span class="stat">Biorę <b id="nTak">0</b> · Nie biorę <b id="nNie">0</b> · Bez decyzji <b id="nBrak">0</b></span>
  <code id="cmd">Najpierw wybierz propozycje</code>
  <button id="send">Wyślij do Claude</button>
  <button id="copy" class="ghost">Kopiuj</button>
</div></div>
<script>
const KEY='reflect-decyzje-{{DATA}}', IDS={{IDS}}, VAULT={{VAULT}};
let st={};try{st=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(st))}catch(e){}}
function paint(){
  document.querySelectorAll('.card').forEach(c=>{const v=st[c.dataset.id];c.classList.toggle('tak',v==='tak');c.classList.toggle('nie',v==='nie');
    c.querySelectorAll('.btn').forEach(b=>b.classList.toggle('on',b.dataset.v===v))});
  const tak=IDS.filter(i=>st[i]==='tak'),nie=IDS.filter(i=>st[i]==='nie');
  nTak.textContent=tak.length;nNie.textContent=nie.length;nBrak.textContent=IDS.length-tak.length-nie.length;
  cmd.textContent=tak.length?'/reflect apply '+tak.join(','):'/reflect apply brak';
}
document.querySelectorAll('.card .btn').forEach(b=>b.onclick=()=>{const id=b.closest('.card').dataset.id;st[id]=st[id]===b.dataset.v?undefined:b.dataset.v;save();paint()});
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{document.querySelectorAll('.tab,.panel').forEach(x=>x.classList.remove('active'));t.classList.add('active');document.getElementById(t.dataset.tab).classList.add('active');window.scrollTo({top:0})});
send.onclick=()=>{location.href='obsidian://claude-launcher?vault='+encodeURIComponent(VAULT)+'&prompt='+encodeURIComponent(cmd.textContent);send.textContent='Wysłane ✓';setTimeout(()=>send.textContent='Wyślij do Claude',1500)};
copy.onclick=async()=>{const t=cmd.textContent;try{await navigator.clipboard.writeText(t)}catch(e){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()}copy.textContent='Skopiowane ✓';setTimeout(()=>copy.textContent='Kopiuj',1500)};
paint();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=".claude/_reflect-pending.json")
    ap.add_argument("--out", default=".claude/_reflect-raport.html")
    ap.add_argument("--vault", default=Path.cwd().name, help="nazwa vaulta Obsidiana (domyślnie folder, z którego odpalasz)")
    a = ap.parse_args()
    src = Path(a.inp)
    if not src.exists():
        sys.exit(f"Brak pliku {src}")
    data = json.loads(src.read_text(encoding="utf-8"))
    for p in data.get("propozycje") or []:
        for k in ("id", "plik", "tytul", "co_sie_zmieni"):
            if not p.get(k):
                sys.exit(f"Propozycja {p.get('id', '?')}: brak pola „{k}”")
        g = grupa(p["plik"])
        if p["plik"] not in {x[0] for x in PLIKI} and not g:
            sys.exit(f"Propozycja {p['id']}: nieznany plik {p['plik']}")
        if g and g[0] == "skill:" and not p.get("sciezka"):
            sys.exit(f"Propozycja {p['id']}: skill bez pola „sciezka”")
        if g and g[0] == "puls:":
            pu = p.get("puls") or {}
            if not pu.get("job_id") or not isinstance(pu.get("pola"), dict) or not pu["pola"]:
                sys.exit(f"Propozycja {p['id']}: job Pulsa bez pola „puls” (job_id, pola)")
    Path(a.out).write_text(render(data, a.vault), encoding="utf-8")
    print(Path(a.out).resolve())


if __name__ == "__main__":
    main()
