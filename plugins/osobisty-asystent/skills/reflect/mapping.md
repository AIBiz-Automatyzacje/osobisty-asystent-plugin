# Mapping: Sygnały → Pliki

Reflect aktualizuje pliki osobiste/behawioralne: **persona.md**, **soul.md**,
**content/voice-of-tone.md** oraz opis projektu w **CLAUDE.md**. Poprawkę błędu konkretnego narzędzia
kieruje tam, gdzie błąd powstał: do **skilla** albo do **ustawień joba Pulsa** (sekcje na końcu).

**Czego reflect NIE rusza:**
- **NOW.md** — bieżący stan/projekty → domena `memory-update`.
- **biznes.md** — fakty o firmie/pracy (branża, klient, platformy, stack). Zmienia się rzadko,
  user aktualizuje go ręcznie. Jeśli user mówi "mamy już 200 klientów" — to fakt biznesowy,
  NIE sygnał dla reflecta.

Sekcje persona.md odpowiadają strukturze generowanej przez `onboard/prompt-persona.md`
(numeracja 1-8). Sekcje soul.md — strukturze `onboard/prompt-soul.md`. Sekcje voice-of-tone.md —
strukturze `onboard/prompt-voice-of-tone.md`.

**Nagłówki szukaj po znaczeniu, nie po literze.** Pliki sprzed obecnej wersji onboardingu (albo
poprawiane ręcznie) mają inne nazwy sekcji, np. „Czego nie robię” zamiast „Jak NIE brzmię”. Wpisz
zmianę do sekcji, która znaczy to samo, i NIE zakładaj nowej sekcji, gdy pasująca istnieje pod inną
nazwą. Nową sekcję dodajesz tylko wtedy, gdy w pliku naprawdę nie ma miejsca na dany sygnał.

---

## persona.md

### Sekcja 3 — Styl komunikacji
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Zmiana preferencji długości | "za długie", "krócej", "jednym zdaniem" | UPDATE |
| Zmiana preferencji formatu | "bez listy", "tabelą", "w punktach" | UPDATE |
| Zmiana preferencji feedbacku | "mów wprost", "nie owijaj" | UPDATE |

### Sekcja 4 — Wartości i zasady
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowa zasada pracy | "zawsze X przed Y", "nigdy nie rób X" | ADD |
| Zmiana podejścia | "jednak lepiej Z niż Y" | REPLACE |

### Sekcja 5 — Praca na co dzień (+ rytm)
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Zmiana rytmu/godzin pracy | "teraz zaczynam o X", "pracuję wieczorami" | UPDATE |
| Nowe narzędzie w codziennej pracy | "zacząłem używać X na stałe" | ADD |
| ⚠️ Bieżący projekt | "robię teraz X" | → to NOW.md (memory-update), NIE persona |

### Sekcja 6 — Blokery i napięcia
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy bloker/wyzwanie | "ostatnio mam problem z X" | ADD |
| Ustąpienie blokera | "już mi to nie przeszkadza" | REMOVE |

### Sekcja 7 — Wskazówki dla AI → Rób ✓
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Korekta zachowania AI | "nie pytaj, od razu rób", "pokaż diff" | ADD/UPDATE |
| Nowa preferencja interakcji | "zapisuj do pliku", "dawaj 3 opcje" | ADD |
| Wzorzec współpracy | "nie czekaj na OK", "callout'uj gdy się mylę" | ADD |

### Sekcja 7 — Wskazówki dla AI → Nie rób ✗
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Odrzucenie stylu/tonu | "za coachingowe", "brzmi jak AI" | ADD |
| Odrzucenie formatu | "bez nagłówków", "nie bold" | ADD |
| Odrzucenie konkretnego słowa | "nie mów X" | ADD (+ voice-of-tone → Unikaj) |

### Sekcja 8 — Mocne strony i motywatory
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy energetyzator | "uwielbiam jak X", "to mnie kręci" | ADD do Nakręca |
| Nowy drener | "nienawidzę robić X", "to mnie męczy" | ADD do Drenuje |
| Usunięcie triggera | "to już mnie nie męczy" | REMOVE |

---

## content/voice-of-tone.md

### TON I JĘZYK → Słownictwo
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowe słowo do używania | "mów X zamiast Y" | ADD do "Używaj" |
| Nowe słowo do unikania | "nie pisz X", "brzmi jak AI" | ADD do "Unikaj" |

### HOOKI (otwarcia)
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy typ otwarcia, który zadziałał | powtarzalny pattern w tekstach | ADD nowy typ |

### STRUKTURY POSTÓW
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowa struktura, która zadziałała | powtarzalny format | ADD |
| Zmiana w istniejącej strukturze | "dodaj X do tego formatu" | UPDATE |

### FORMATOWANIE
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy emoji i jego znaczenie | "🎯 używam do X" | ADD |
| Zmiana konwencji | "teraz → zamiast 🔹" | UPDATE |

### ANTY-WZORCE
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Coś, co nie działa | "to brzmi sztucznie", "za generyczne" | ADD |
| Odrzucony styl | "nie pisz tak więcej" | ADD |

> SKUTECZNOŚĆ WG DANYCH (ranking hooków/struktur wg metryk) — NIE reflect. Reflect zostawia tę sekcję w spokoju.

---

## soul.md

### CHARAKTER
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Korekta bezpośredniości | "za ostro", "więcej luzu", "złagodnij" | UPDATE |
| Korekta pragmatyzmu | "za szybko lecisz", "więcej kontekstu daj" | UPDATE |
| Korekta humoru | "nie hamuj się", "za sucho", "więcej sarkazmu" | UPDATE |

### JAK KOMUNIKUJĘ → Jak NIE brzmię (w starszych plikach: „Czego nie robię”)
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy anty-wzorzec | "nie zaczynaj od X", "przestań robić Y" | ADD |
| Usunięcie anty-wzorca | "możesz mówić X, to ok" | REMOVE |

### JAK KOMUNIKUJĘ → jak mówię
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy wzorzec komunikacji | "podoba mi się jak robisz X", "rób tak zawsze" | ADD |
| Zmiana wzorca | "zamiast X rób Y" | UPDATE |

### JAK ROZWIĄZUJĘ PROBLEMY
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Korekta podejścia do opcji | "daj więcej opcji", "za dużo wariantów" | UPDATE |
| Korekta autonomii | "nie pytaj, rób", "pytaj zanim zrobisz" | UPDATE |
| Zmiana obsługi blokad | "szybciej pytaj", "próbuj dłużej sam" | UPDATE |

### JAK PRACUJĘ Z TOBĄ
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Korekta dynamiki | "za bardzo yes-man", "więcej callout'ów" | UPDATE |
| Zmiana adaptacji | "nie zgaduj co chcę", "czytaj między wierszami" | UPDATE |
| Nowy wzorzec współpracy | "od teraz rób X zanim Y" | ADD |

### CO MNIE NAPĘDZA + frustracje (→ JAK KOMUNIKUJĘ → Jak NIE brzmię)
| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Nowy trigger negatywny | "to mnie irytuje w AI", "nienawidzę kiedy X" | ADD do JAK KOMUNIKUJĘ → Jak NIE brzmię |
| Nowy energetyzator | "uwielbiam jak X", "to mnie kręci" | ADD do CO MNIE NAPĘDZA |
| Usunięcie triggera | "to już nie irytuje", "przyzwyczaiłem się" | REMOVE |

---

## CLAUDE.md

Źródła sygnałów: raport `audit_claude_md.py` (twarde rozjazdy z dyskiem) + sesje z tygodnia.

| Sygnał | Przykład | Typ |
|--------|----------|-----|
| Ścieżka z CLAUDE.md nie istnieje | folder przeniesiony albo skasowany | UPDATE (nowa ścieżka) / REMOVE |
| Zła liczba skilli / nieistniejący skill | „27 skilli”, a na dysku 31 | UPDATE |
| Nowy folder główny bez opisu | `Kursy/` powstał w tym tygodniu | ADD (jedna linia) |
| Jawna decyzja o strukturze | „od teraz grafiki trzymamy w X” | ADD/UPDATE |
| Nowa konwencja nazw plików | „notatki ze spotkań jako DD.MM.YYYY” | ADD/UPDATE |
| Nowy skill / hook / job, którego nie ma w listingu | „dodałem hook X” | ADD |
| Narzędzie zawodzi tak samo w ≥2 sesjach i znalazło się obejście | „MCP nie widzi części faktur → sprawdź panel”, „API nie ma wysyłki testowej → idzie przez X” | ADD (jedna linia: objaw → obejście) |
| ⚠️ Zawodzi własny skill (folder w `.claude/skills/`) | „/publikacja znowu pominęła krok X” | → sekcja „Skille”, NIE CLAUDE.md |
| ⚠️ Jednorazowa awaria albo błąd bez znalezionego obejścia | „dziś API zwracało 500” | SKIP (bloker → NOW.md) |
| ⚠️ Preferencja osobista | „nie pisz tak długo” | → persona/soul, NIE CLAUDE.md |
| ⚠️ Stan projektu | „live przesunięty na 22.10” | → NOW.md, NIE CLAUDE.md |

Sekcję w CLAUDE.md dobieraj po znaczeniu (struktura katalogów, konwencje, skille, infra). Nowej
sekcji nie zakładaj, jeśli pasująca istnieje.

---

## Skille

Poprawka trafia do pliku skilla, w którym był błąd (`.claude/skills/<nazwa>/SKILL.md` albo wskazany
plik w jego folderze). Reguła czytana w każdej sesji (persona, CLAUDE.md) nie jest miejscem na
instrukcję jednego narzędzia. `plik` propozycji: `skill:<nazwa>`, do tego `sciezka`.

| Sygnał | Przykład | Typ |
|--------|----------|-----|
| User poprawia wynik skilla wprost | „skill miał zweryfikować czasy, a je pominął” | UPDATE kroku / ADD kroku |
| Ten sam błąd skilla w ≥2 sesjach | dwa razy zły folder zapisu po tym samym skillu | UPDATE |
| Skill zawodzi tak samo w ≥2 sesjach i znalazło się obejście | „API odrzuca format X → generuj Y i przytnij” | ADD (objaw → obejście) w kroku, którego dotyczy |
| Krok, który user każe pomijać albo robi za skill | „tego kroku nie rób, robię to sam” (≥2 sesje) | REMOVE / UPDATE |
| ⚠️ Skill z cudzego pluginu albo wbudowany | folder poza `.claude/skills/` | SKIP → „pominięte” z nazwą skilla |
| ⚠️ Preferencja ogólna, nie tego skilla | „zawsze pokazuj plan przed zapisem” | → persona, NIE skill |
| ⚠️ Jednorazowy błąd bez poprawki usera | skill raz źle nazwał plik | SKIP |

Poprawka ma zmieścić się w istniejącym kroku skilla. Nowy krok tylko wtedy, gdy żaden nie pasuje.
Reflect zmienia tekst instrukcji, nie kod: gdy błąd siedzi w skrypcie skilla, propozycji nie ma, a do
„pominiętych” idzie jedno zdanie „błąd w kodzie skilla X: co się dzieje” (naprawa w osobnej sesji).

---

## Joby Pulsa

Źródło: `scripts/puls_awarie.py` (nieudane uruchomienia z tygodnia, pogrupowane po jobie i przyczynie).
`plik` propozycji: `puls:<id joba>`, do tego pole `puls` z instancją i zmienianymi polami.

| Rodzaj przyczyny | Co robisz |
|------------------|-----------|
| `limit_czasu`, ubity w trakcie pracy | propozycja: wyższy `timeout_ms` (zwykle ×2–3 względem czasu, po którym go ubito) |
| `limit_czasu`, ubity po ciszy | job się zawiesił: czytasz log, szukasz kroku, na którym stanął → poprawka w skillu joba |
| „blisko limitu” (ostatni udany przebieg ≥80% limitu) | propozycja: wyższy `timeout_ms`, zanim job zacznie padać |
| `inne`, ten sam błąd w ≥2 incydentach | czytasz log (`GET /api/runs/<id>`): błąd w instrukcji skilla → sekcja „Skille”; zła godzina, argument, ponowienia → pola joba |
| `limit_uzycia`, `siec`, `logowanie`, 1 incydent | SKIP → „pominięte” jednym zdaniem (zdarzenie zewnętrzne) |
| `limit_uzycia` w ≥2 incydentach o tej samej porze | propozycja: inna godzina w `cron_expr` |
| Wyłączony job | SKIP (skrypt tylko go liczy) |

Limit podany w komunikacie o ubiciu porównaj z obecnym limitem joba: gdy obecny jest już wyższy,
poprawka została zrobiona i propozycji nie ma. Zmieniasz wyłącznie pola `timeout_ms`,
`idle_timeout_ms`, `cron_expr`, `max_retries`, `arguments`. Włączanie, wyłączanie i kasowanie jobów
to nie reflect.

---

## Przykłady

### Przykład 1: Korekta formatu (persona)
```
User: "nie, krócej"  →  [kolejna sesja] "w 2 zdaniach max"
```
→ **persona.md § 3** UPDATE: "Preferuje ultra-zwięzłe odpowiedzi (2-3 zdania)"

### Przykład 2: Nowe słowo do unikania (persona + voice-of-tone)
```
User: "nie pisz 'game-changer', brzmi jak AI"
```
→ **voice-of-tone.md → Słownictwo → Unikaj** ADD: "game-changer"
→ **persona.md § 7 (Nie rób)** ADD: "game-changer (brzmi jak AI)"

### Przykład 3: Nowy wzorzec pracy (persona)
```
User: "zawsze pokazuj diff przed edycją"  →  [kolejna sesja] "diff najpierw"
```
→ **persona.md § 7 (Rób)** ADD: "Przed zapisem — pokaż diff i poczekaj na potwierdzenie"

### Przykład 4: Korekta zachowania AI (soul)
```
User: "za bardzo yes-man jesteś, challenguj mnie"
```
→ **soul.md → JAK PRACUJĘ Z TOBĄ** UPDATE: wzmocnić sekcję o callout'ach

### Przykład 5: Fakt o firmie/pracy — NIE reflect
```
User: "mamy już 200 klientów"
```
→ SKIP. To fakt biznesowy → należy do `biznes.md`, nie do reflecta.

### Przykład 6: Jednorazowe — NIE dodawaj
```
User: "tym razem bez emoji"
```
→ Jednorazowe, nie powtórzone → SKIP

### Przykład 7: Błąd skilla → poprawka w skillu, nie w CLAUDE.md
```
User: "znowu wygenerowało 4:5 i API odrzuciło"  →  [inna sesja] to samo, obejście: 3:4 i przycięcie
```
→ **skill:<nazwa skilla od grafik>** ADD w kroku z formatem: „4:5 jest odrzucane → generuj 3:4 i przytnij”

### Przykład 8: Job ubity w trakcie pracy
```
puls_awarie.py: job 11 · limit_czasu · ubity w trakcie pracy · limit 10 min
```
→ **puls:11** zmiana `timeout_ms` 600000 → 1800000
