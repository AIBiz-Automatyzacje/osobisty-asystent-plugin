---
name: reflect
description: Analizuje sesje i proponuje kalibrację plików tożsamości — persona.md, soul.md, content/voice-of-tone.md — oraz aktualizację CLAUDE.md projektu (rozjazdy z dyskiem, nowe konwencje). Błąd konkretnego narzędzia kieruje do jego skilla, a powtarzalną awarię joba Pulsa do ustawień joba. Trzy tryby — interactive (bieżąca sesja, zatwierdzasz od razu), weekly (parser 7-dniowych logów → raport HTML do przeglądu z przyciskami „Biorę / Nie biorę”, cron-friendly) i apply (nanosi wybrane propozycje na pliki docelowe). Użyj `/reflect weekly` dla tygodniowego, `/reflect apply 1,4,7` po przeglądzie raportu.
allowed-tools: ["Read", "Edit", "Write", "Bash", "Glob"]
---

# Reflect

Kalibruje pliki **tożsamości i preferencji** na podstawie sesji: `persona.md`, `soul.md`,
`content/voice-of-tone.md`, a do tego pilnuje, żeby **`CLAUDE.md`** projektu zgadzał się z dyskiem
i z konwencjami ustalonymi w sesjach. Bliźniak `memory-update` (ten sam wzorzec: sesje → sygnały →
pliki w `rules/`), ale z polityką **HUMAN APPROVAL** — zmiana tożsamości/charakteru AI to
wysokie ryzyko driftu, więc reflect NIGDY nie zapisuje plików docelowych bez zgody człowieka.

**Cel: mniej poprawek usera po asystencie.** Każdą propozycję sprawdzasz pytaniem „którą poprawkę
z tego tygodnia to usuwa?”. Bez odpowiedzi propozycja odpada, a z dwóch wyżej stoi ta, która usuwa
częstszą poprawkę. Poprawka trafia tam, gdzie powstał błąd: styl i zasady pracy do plików
tożsamości, błąd narzędzia do jego skilla, awaria joba do ustawień joba.

Podział ról (nie wchodź w cudze):
- `memory-update` → `NOW.md` (bieżący stan, auto).
- `biznes.md` → fakty o firmie/pracy (stabilne, edytuje user).
- **reflect → persona / soul / voice-of-tone** (preferencje i styl, approval).
- **reflect → CLAUDE.md** (struktura projektu, konwencje, gdzie co leży; approval). Pamięci
  Claude Code (`~/.claude/projects/.../memory/`) reflect NIE rusza.
- **reflect → skille** (`.claude/skills/<nazwa>/`: poprawka kroku, w którym skill się mylił; approval).
  Skilli z cudzych pluginów nie rusza.
- **reflect → joby Pulsa** (limit czasu, harmonogram, ponowienia joba, który padał; approval).
  Tylko gdy Puls jest zainstalowany; bez niego krok jest pomijany.

Trzy tryby:
- **interactive** (domyślny) — analizuje BIEŻĄCĄ sesję, pokazuje propozycje od razu, pyta o zgodę.
- **weekly** — parser 7-dniowych logów i awarii jobów Pulsa, zapisuje propozycje do `_reflect-pending.json`, renderuje
  z nich stronę `_reflect-raport.html` (zakładka na każdy plik docelowy oraz „Skille” i „Joby Pulsa”, przyciski „Biorę / Nie biorę”)
  i tworzy zadanie-przypomnienie. Bez interakcji, do crona. NIE edytuje plików docelowych.
- **apply** — `/reflect apply 1,4,7` (przycisk „Wyślij do Claude” w raporcie odpala tę komendę jako sesję
  w tle (`claude --bg`) przez link `obsidian://claude-launcher?prompt=…` wtyczki Claude Code Launcher; „Kopiuj” to zapas): nanosi TYLKO te
  propozycje, resztę traktuje jako odrzuconą. Po przebiegu KASUJE JSON i HTML — apply zawsze domyka
  cykl przeglądu. `/reflect apply brak` = odrzucam wszystko, tylko sprzątanie.

Pliki pending żyją w `.claude/` — CELOWO poza `.claude/rules/`, bo wszystko z `rules/` ładuje się
do kontekstu każdej sesji i pending zjadałby tokeny do czasu przeglądu.

**Raport czyta człowiek, nie model.** User ma zrozumieć każdą propozycję w 10 sekund bez
otwierania pliku docelowego: co ZROBISZ inaczej (pierwsza osoba, prosty język, konkretna sytuacja),
po czym to poznałeś (sytuacje i jego cytaty z datą). Zakazane w polach dla człowieka: „ADD/UPDATE”,
nazwy sekcji jako treść, skróty robocze, ścieżki zamiast opisu, żargon. Dokładny tekst do pliku
żyje osobno (`stare`/`nowe`) i w raporcie jest schowany pod „Dokładny tekst w pliku”.

---

## 1. Wykryj tryb

- `/reflect weekly` → tryb **weekly**.
- `/reflect apply` → tryb **apply**.
- W przeciwnym razie → **interactive**.

---

## Tryb INTERACTIVE (domyślny)

### 2i. Załaduj pliki kontekstowe
```
.claude/rules/persona.md
.claude/rules/soul.md
.claude/rules/content/voice-of-tone.md   (jeśli istnieje)
CLAUDE.md albo .claude/CLAUDE.md          (ten, który istnieje; oba — jeśli są oba)
```
Zapamiętaj strukturę sekcji każdego pliku.

### 3i. Przeczytaj mapping
Otwórz `mapping.md` w tym skillu — mapuje sygnały na sekcje i pliki.

### 4i. Przeskanuj BIEŻĄCĄ sesję
Szukaj sygnałów z mappingu. Dla każdego trafienia:
- **Jawne** (user wprost powiedział) → kandydat
- **Powtórzone** (min. 2x w tej sesji) → kandydat
- **Jednorazowe + ukryte** → SKIP

### 5i. Pokaż propozycje
Do 3 propozycji — w czacie, każda w tym samym układzie co karta raportu (bez tabel):
```
**1. [tytuł: co zrobię inaczej, jednym zdaniem]**
Co się zmieni: [1–3 zdania, pierwsza osoba, konkretna sytuacja]
Skąd to wiem: [sytuacja z sesji + cytat]
Zapis: [plik albo skill, gdzie] → [nowy tekst]
```
Błąd skilla z bieżącej sesji idzie do tego skilla (`mapping.md` → „Skille”), nie do CLAUDE.md.
Na końcu: „Które biorę? (np. „1 i 3”, „wszystkie”, „żadna”)”.
Więcej niż 3 → zapisz JSON wg „Format pending” i wyrenderuj raport HTML jak w 6w; apply po wyborze.
Jeśli brak → "Brak nowych obserwacji. Sesja zgodna z profilem."

### 6i. Po zatwierdzeniu
- Edytuj wskazane pliki (tylko zatwierdzone pozycje)
- Zaktualizuj datę na końcu pliku (`*Ostatnia edycja: DD.MM.YYYY*`)

---

## Tryb WEEKLY (cron-friendly, bez interakcji)

Weekly NIE edytuje plików docelowych — tylko zapisuje propozycje do przeglądu.

### 2w. Setup (cross-platform — Windows-safe)
> ⚠️ Na Windows `command -v python3` zwraca stub ze Sklepu Microsoft (`...WindowsApps/python3`),
> który NIE jest realnym interpreterem. Poniższy blok go pomija. Uruchamiaj z roota vaulta —
> **NIE rób `cd`** (skrypt liczy katalog sesji z workspace; `MEMORY_UPDATE_WORKSPACE` przypina go na sztywno).
> ```bash
> # Interpreter Python — pomiń stub MS Store (WindowsApps)
> PYTHON=""
> for cand in python3 python; do
>   p=$(command -v "$cand" 2>/dev/null) || continue
>   case "$p" in *WindowsApps*) continue;; esac
>   PYTHON="$p"; break
> done
> [ -z "$PYTHON" ] && PYTHON=python
> # Przypnij vault (odporne na cd) + katalog tmp widoczny dla Read (nie /tmp — niewidoczne na Win)
> export MEMORY_UPDATE_WORKSPACE="${CLAUDE_PROJECT_DIR:-$PWD}"
> mkdir -p .claude/tmp
> rm -f .claude/tmp/reflect-*.txt   # resztki po przerwanym przebiegu
> ```

### 3w. Parsuj 7-dniowe logi
```bash
$PYTHON {baseDir}/scripts/parse_sessions.py --days 7 2>.claude/tmp/reflect-stats.txt > .claude/tmp/reflect-dialog.txt
cat .claude/tmp/reflect-stats.txt
```
Jeśli 0 sesji → pomiń ekstrakcję sygnałów z sesji (5w), ale audyt CLAUDE.md (3w-b) zrób i tak.

### 3w-b. Audyt CLAUDE.md względem dysku
```bash
$PYTHON {baseDir}/scripts/audit_claude_md.py > .claude/tmp/reflect-claude-md.txt
cat .claude/tmp/reflect-claude-md.txt
```
Skrypt podaje twarde rozjazdy: ścieżki z CLAUDE.md, których nie ma na dysku, komendy `/skill` bez
zainstalowanego skilla, złą liczbę skilli i foldery główne nieopisane w CLAUDE.md. Każdy rozjazd
zweryfikuj (np. folder przeniesiony → znajdź nową lokalizację `find`/`ls`) i zamień w propozycję
UPDATE/REMOVE/ADD. Komendę, która jest wbudowana w Claude Code albo pochodzi z pluginu spoza
`~/.claude/plugins`, pomiń. Folder nieopisany: zaproponuj jedną linię opisu tylko wtedy, gdy z jego
zawartości jasno wynika, do czego służy — inaczej wpisz go do „Odrzucone” z pytaniem.

### 3w-c. Awarie jobów Pulsa
```bash
$PYTHON {baseDir}/scripts/puls_awarie.py --days 7 > .claude/tmp/reflect-puls.txt
cat .claude/tmp/reflect-puls.txt
```
Skrypt podaje nieudane uruchomienia z tygodnia pogrupowane po jobie i przyczynie (ponowienia w ciągu
10 minut to jeden incydent) oraz joby, których ostatni udany przebieg zajął co najmniej 80% limitu
czasu. „Puls nie odpowiada” → pomiń krok bez wpisu w raporcie. Każdą grupę zamień w propozycję albo
w pozycję „pominięte” wg `mapping.md` → „Joby Pulsa”. Gdy przyczyna to `inne`, przeczytaj log
ostatniego nieudanego uruchomienia (`curl -s http://localhost:${CLAUDE_CRON_PORT:-7777}/api/runs/<id>`,
dla instancji na serwerze `/api/vps/runs/<id>`), zanim cokolwiek zaproponujesz.

### 4w. Załaduj pliki + mapping
Jak w 2i/3i: persona, soul, content/voice-of-tone, CLAUDE.md, `mapping.md`. Listę własnych skilli
weź z dysku (`ls .claude/skills/`); `SKILL.md` konkretnego skilla czytasz dopiero, gdy jest dla
niego sygnał.

### 4w-b. Podział dialogu na kawałki + agenci (pełne pokrycie)
Dialog z tygodnia ma zwykle kilka MB — za dużo na jeden kontekst. Potnij go na granicach sesji,
po ~450 KB na kawałek (liczba kawałków wynika z rozmiaru, nie jest stała):
```bash
$PYTHON - <<'EOF'
import re
t = open('.claude/tmp/reflect-dialog.txt', encoding='utf-8').read()
parts = re.split(r'(?=\n={60}\nSESJA: )', t)
LIMIT = 450_000  # bajty; kawałek zamykamy po przekroczeniu, sesji nie dzielimy
chunks, cur = [], ''
for p in parts:
    if cur and len((cur + p).encode('utf-8')) > LIMIT:
        chunks.append(cur); cur = ''
    cur += p
if cur: chunks.append(cur)
for i, c in enumerate(chunks, 1):
    open(f'.claude/tmp/reflect-chunk{i}.txt', 'w', encoding='utf-8').write(c)
print(len(chunks))
EOF
wc -l .claude/tmp/reflect-chunk*.txt
```
Każdy kawałek dostaje osobnego agenta (Opus, równolegle). W prompcie agenta MUSZĄ być:
- **Czytaj każdą linię przez Read z offset/limit, po kolei, aż do końca pliku.** Zakazane:
  własne skróty i streszczenia pliku (awk/sed z obcinaniem wiadomości, lista samych wiadomości
  usera, `cut -c`), czytanie wyrywkowe, grep zamiast czytania. Grep wolno tylko do powrotu po
  kontekst cytatu, który już przeczytał.
- Wolno pominąć jedynie wklejony kod/JSON/logi bez słów usera — każdy taki zakres podaje z numerami linii.
- Na końcu odpowiedzi obowiązkowa linia:
  `POKRYCIE: przeczytane <zakresy linii> z <N> · pominięte: <zakresy> (<powód>)`.

Po powrocie agentów zweryfikuj pokrycie: zakresy przeczytane + pominięte muszą dać 1..N z `wc -l`
tego kawałka. Agent z dziurą (albo bez linii POKRYCIE) dostaje dokończenie brakującego zakresu
przez SendMessage. Jeśli mimo to zostanie luka, opisz ją w
polu `pokrycie_uwagi` JSON-a: który kawałek, jakie dni, ile linii. Liczby z weryfikacji wpisz też do
pola `pokrycie` (`X z Y`).

### 5w. Ekstrakcja sygnałów (mocniejszy filtr)
Scal sygnały od agentów z 4w-b. Filtr **ostrzejszy** niż interactive:
- Dodawaj tylko sygnały **jawne** LUB **powtórzone min. 2x w różnych sesjach** tygodnia.
- Jednorazowa intensywna sesja ≠ wzorzec → SKIP.
- `soul.md` = **najwyższy próg**: tylko gdy user JAWNIE prosił o zmianę charakteru (nie inference).
- Pomiń stabilne fakty o firmie/pracy (→ biznes.md) i bieżące projekty (→ NOW.md).
- **CLAUDE.md:** tylko trwałe ustalenia o projekcie — gdzie co leży, konwencje nazw, nowy skill
  lub infrastruktura, zmieniony sposób pracy z plikami. Próg: jawna decyzja usera („od teraz
  zapisujemy X w Y”) albo to samo ustalenie w ≥2 sesjach. Do tego potknięcia narzędzi: to samo
  narzędzie zawiodło w ten sam sposób w ≥2 sesjach i w sesji znalazło się obejście → jedna linia
  „objaw → obejście” w sekcji o infrastrukturze (w `dlaczego` podaj obie sesje z datą). Preferencje osobiste → persona/soul,
  nie CLAUDE.md. Szczegóły w `mapping.md` → sekcja CLAUDE.md.
- **Skille:** gdy zawiodło albo zostało poprawione przez usera narzędzie, które jest własnym skillem
  (folder w `.claude/skills/`), propozycja idzie do pliku tego skilla, nie do CLAUDE.md ani persony.
  Próg: user poprawił wynik skilla wprost albo ten sam błąd w ≥2 sesjach. W prompcie agentów z 4w-b
  dopisz: przy każdej poprawce usera podaj, który skill albo narzędzie pracowało tuż przed nią.
  Szczegóły w `mapping.md` → „Skille”.
- **Joby Pulsa:** propozycje z kroku 3w-c wg `mapping.md` → „Joby Pulsa”. Jednorazowe zdarzenia
  zewnętrzne (limit użycia, sieć, logowanie) idą do „pominiętych”.

### 6w. Zapisz propozycje do JSON i wyrenderuj raport (NIE edytuj plików!)
Zapisz `.claude/_reflect-pending.json` (root `.claude/`, NIE `rules/`) wg sekcji „Format pending”.
Każda propozycja ma pola dla człowieka (`tytul`, `co_sie_zmieni`, `dlaczego`, `cytaty`, `sila`) i pola
dla apply (`plik`, `sekcja`, `rodzaj`, `stare`, `nowe`). Pola dla człowieka piszesz po polsku dla
kogoś, kto nie widział sesji: zasady z ramki „Raport czyta człowiek” na górze + self-check wg
`rules/content/ai-writing-patterns.md` (bez pauz —, bez kalk). Kolejność: najpierw reguły łamane
w wielu sesjach, potem nowe zasady, potem CLAUDE.md, na końcu skille i joby Pulsa. Numery `id` od 1, ciągłe.

Potem render i otwarcie w przeglądarce:
```bash
$PYTHON {baseDir}/scripts/render_report.py
open .claude/_reflect-raport.html   # macOS; Windows (Git Bash): start "" .claude/_reflect-raport.html; Linux: xdg-open. Tylko w sesji interaktywnej; z crona pomiń
```
Jeśli zero sygnałów — NIE twórz plików (i nie twórz zadania w 7w).

### 7w. Utwórz zadanie-przypomnienie
Jeśli powstały propozycje — wywołaj skill `utworz-zadanie`:
> tytuł: `🧠 Przejrzyj N propozycji reflect (raport: .claude/_reflect-raport.html)`
> termin: dziś, priorytet: normalny (bez linku — Obsidian nie pokazuje folderu `.claude/`)

### 8w. Podsumuj
Krótko: ile propozycji, do których plików, pełna ścieżka raportu HTML. Przypomnij flow:
otwórz raport → „Biorę / Nie biorę” przy każdej → „Wyślij do Claude” na dole → sesja w tle sama nanosi zmiany (podgląd w `claude agents`).

---

## Tryb APPLY (nanosi wybrane propozycje)

Materializuje decyzję usera z raportu HTML: nanosi TYLKO propozycje o numerach z argumentu.
Reszta = odrzucona — apply kończy się skasowaniem pending, niezależnie ile wybrano.

### 2a. Wczytaj pending i argument
Przeczytaj `.claude/_reflect-pending.json`. Nie istnieje → sprawdź stary format
`.claude/_reflect-pending.md` (u starszych instalacji `.claude/rules/_reflect-pending.md`; checkboxy `- [x]` = wybrane); nie ma żadnego →
"Brak propozycji do naniesienia. Odpal `/reflect weekly`." i zakończ.

Argument: lista numerów (`1,4,7` albo `1 4 7`) albo `brak`. Bez argumentu → nic nie ruszaj, otwórz
raport (komendą z kroku 6w; brak HTML → wyrenderuj go `render_report.py`) i napisz:
"Wybierz propozycje w raporcie i kliknij na dole „Wyślij do Claude”." Numer spoza
listy → zgłoś i zakończ bez zmian.

### 3a. Załaduj pliki docelowe
Przeczytaj pliki wybranych propozycji (`persona.md` / `soul.md` / `content/voice-of-tone.md` /
`CLAUDE.md`). Zapamiętaj strukturę sekcji. Dla `skill:<nazwa>` czytasz plik z pola `sciezka`
(musi leżeć w `.claude/skills/<nazwa>/`; inna ścieżka → zgłoś i pomiń tę propozycję). Dla
`puls:<id>` pobierz obecny stan joba (`GET /api/jobs/<id>`, instancja z pola `puls.instancja`).

### 4a. Nanieś wybrane
Dla każdej wybranej propozycji (pole `sekcja` mówi gdzie):
- `nowa` → dodaj `nowe` jako nową linię na końcu sekcji.
- `dopisek` → doklej `nowe` do istniejącej linii wskazanej w `sekcja` (albo jako kolejne zdanie
  w tym samym punkcie listy).
- `zmiana` → zamień `stare` na `nowe` (Edit z dokładnym dopasowaniem).
- `usuniecie` → usuń `stare`.
Zachowaj idiom pliku (wcięcia, myślniki, styl sąsiednich linii). Po naniesieniu zaktualizuj
`*Ostatnia edycja: DD.MM.YYYY*` (lub `*Ostatnia aktualizacja:*`) na końcu każdego ruszonego pliku
(pliki skilli nie mają tej linii, więc jej nie dodajesz).

**Propozycja `puls:<id>`:** wyślij tylko pola z `puls.pola` i sprawdź wynik odczytem:
```bash
BAZA="http://localhost:${CLAUDE_CRON_PORT:-7777}/api"      # instancja „serwer” → $BAZA/vps
curl -s -X PUT "$BAZA/jobs/<id>" -H "Content-Type: application/json" -d '<puls.pola jako JSON>'
curl -s "$BAZA/jobs/<id>"
```
Dozwolone pola: `timeout_ms`, `idle_timeout_ms`, `cron_expr`, `max_retries`, `arguments`. Inne pole
w propozycji albo job, którego obecna wartość różni się od `stare` (ktoś zmienił go po raporcie) →
nie zmieniaj, zgłoś w podsumowaniu. Odczyt po zmianie musi pokazać nową wartość; inaczej zgłoś błąd.

### 5a. Skasuj pending (zawsze)
Skasuj `.claude/_reflect-pending.json`, `.claude/_reflect-raport.html` (i stary `.md`, jeśli był) —
także gdy zostały niewybrane propozycje (user je widział i nie wziął = odrzucił; realny sygnał
kolejny weekly i tak wykryje). Domknij zadanie: w `Zadania/Dashboard.md` (u starszych instalacji: `to_do.md`) zmień `- [ ]` na `- [x]`
w linii „🧠 Przejrzyj … propozycji reflect” (archiwizację zrobi `/daily`).

### 6a. Podsumuj (prostym językiem)
Lista naniesionych jako tytuły z raportu („#4 Instrukcje klikania podaję tak, jak widzisz je na
ekranie → persona.md”), liczba odrzuconych z tytułami, potwierdzenie skasowania i domknięcia
zadania. Bez diffów w czacie — pliki są w gicie.

---

## Format pending (`.claude/_reflect-pending.json`)

```json
{
  "wygenerowane": "2026-11-02",
  "zakres": "26.10–2.11",
  "sesje": 153,
  "pokrycie": "29 705 z 29 705",
  "propozycje": [
    {
      "id": 1,
      "plik": "persona.md",
      "tytul": "W wiadomościach do innych nie dopisuję nic od siebie",
      "co_sie_zmieni": "Gdy piszę za Ciebie maila albo wiadomość do pracownika, idzie tylko to, co powiedziałeś. …",
      "dlaczego": "Zasada już jest, a w tym tygodniu złamałem ją w 5 sesjach: …",
      "cytaty": ["2.11: „to była informacja dla Ciebie”"],
      "sila": "łamane w 5 sesjach",
      "sekcja": "Unikaj → „Dokładania w draftach dla osób trzecich…”",
      "rodzaj": "dopisek",
      "stare": "",
      "nowe": "Dotyczy też: odpowiedzi w toczącym się wątku …"
    }
  ],
  "pominiete": [{"co": "Zmiany w charakterze (soul.md)", "dlaczego": "nie prosiłeś wprost"}],
  "pokrycie_uwagi": ["Przeczytane wszystkie linie logów. Pominięte tylko wklejone JSON-y bez Twoich słów."]
}
```
- `plik`: `persona.md` | `soul.md` | `voice-of-tone.md` | `CLAUDE.md` | `skill:<nazwa>` | `puls:<id joba>` (zakładki raportu).
- `skill:<nazwa>` wymaga pola `sciezka` (np. `.claude/skills/<nazwa>/SKILL.md`); `sekcja` to krok skilla.
- `puls:<id>` wymaga pola `puls`: `{"instancja": "lokalnie" | "serwer", "job_id": 11, "pola": {"timeout_ms": 1800000}}`;
  `sekcja` to nazwa joba, `rodzaj` zawsze `zmiana`, `stare` i `nowe` zapisane dla człowieka („limit czasu 10 min” → „limit czasu 30 min”).
- `tytul`: jedno zdanie, pierwsza osoba, CO zrobię inaczej (nie nazwa reguły).
- `co_sie_zmieni`: 1–3 zdania, sytuacja + zachowanie, które user zauważy.
- `dlaczego`: co się działo w tygodniu, z datami i liczbą powtórzeń; `cytaty`: jego słowa z datą.
- `sila`: krótka etykieta („powiedziałeś wprost”, „łamane w 5 sesjach”, „sprawdzone na dysku”).
- `rodzaj`: `nowa` | `dopisek` | `zmiana` | `usuniecie`; `stare` tylko przy `zmiana`/`usuniecie`.
- `pominiete` i `pokrycie_uwagi` też prostym językiem — raport chowa je pod rozwijanym blokiem.

---

## Zasady

- **interactive:** human approval inline — pokaż diff, czekaj na zgodę.
- **weekly:** NIGDY nie edytuj `persona/soul/voice-of-tone/CLAUDE.md`, plików skilli ani jobów Pulsa — zapisuj WYŁĄCZNIE `_reflect-pending.json` + raport HTML.
- **apply:** nanoś TYLKO numery z argumentu (wybór w raporcie = zgoda); na koniec ZAWSZE skasuj JSON i HTML (niewybrane = odrzucone).
- **Pending ZAWSZE w `.claude/_reflect-pending.json` + `.claude/_reflect-raport.html`** — nigdy w `rules/` (auto-load do kontekstu).
- Tylko sygnały **jawne** lub **powtórzone ≥2x**. Jednorazowe → SKIP.
- `soul.md` = najwyższy próg (zmiana charakteru tylko na wyraźną prośbę usera).
- **NIE rusz**: NOW.md (memory-update), biznes.md (fakty o firmie/pracy), pamięć Claude Code (`~/.claude/projects/.../memory/`).
- **CLAUDE.md i persona.md** mają być krótkie: propozycja dopisania zastępuje albo skraca istniejącą linię, gdy się da. Pojedynczą wpadkę uogólniasz do zasady, zamiast dopisywać wyjątek; bez historii zmian i dat.
- **NIE duplikuj** informacji już obecnych w plikach.
- interactive: pokaż propozycję PRZED edycją; apply: zgodą jest wybór w raporcie.
- **Skille i joby:** poprawka narzędzia idzie do jego skilla, nie do reguł czytanych w każdej sesji; zmieniasz tekst instrukcji, nie kod. W Pulsie zmieniasz tylko ustawienia istniejącego joba, nigdy go nie włączasz, nie wyłączasz i nie kasujesz.
- **Bez sekretów:** haseł, tokenów, kluczy i danych logowania nie cytujesz ani w propozycji, ani w `cytaty`, ani w raporcie. Cytat z sekretem skracasz albo pomijasz, najwyżej nazwa („token bota Discord”).
- Cleanup: po weekly usuń pliki tymczasowe (`rm -f .claude/tmp/reflect-*.txt`), także gdy przebieg się nie udał.
- Testy: `cd {baseDir}/scripts && python3 test_audit_claude_md.py && python3 test_render_report.py && python3 test_puls_awarie.py`.
