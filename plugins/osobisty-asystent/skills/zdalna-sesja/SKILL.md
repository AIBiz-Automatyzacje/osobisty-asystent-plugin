---
name: zdalna-sesja
description: Zarządzanie zdalnymi sesjami Claude Code (tmux + Remote Control) na VPS z poziomu lokalnego komputera — bez ręcznego wchodzenia na serwer. Odpala nazwane sesje (możesz mieć kilka równolegle), listuje żywe, ubija i pokazuje jak się podłączyć. Używaj gdy user mówi — "odpal zdalną sesję", "nowa sesja na VPS/serwerze", "uruchom claude na serwerze", "postaw sesję marketing/research na VPS", "pokaż/wylistuj sesje na serwerze", "jakie sesje chodzą na VPS", "ubij sesję na VPS", "zamknij zdalną sesję", "sesja remote control", "podłącz się do sesji na serwerze". Sesje działają w tle na VPS i sterujesz nimi z telefonu/weba przez Remote Control.
allowed-tools: ["Bash(node \"${CLAUDE_SKILL_DIR}/scripts/vps-session.js\" list)", "Bash(node \"${CLAUDE_SKILL_DIR}/scripts/vps-session.js\" attach *)", "Read"]
argument-hint: "[new <nazwa> | list | kill <nazwa> | attach <nazwa>]"
---

# zdalna-sesja — zdalne sesje Claude Code na VPS

Odpala i pilnuje sesji Claude Code na serwerze **z lokalnego komputera**. Nie wchodzisz ręcznie na VPS — jedna komenda stawia nazwaną sesję w `tmux`, w której Claude startuje od razu z Remote Control. Możesz mieć kilka sesji naraz (np. `marketing`, `research`, `klient-x`) i sterować każdą z telefonu lub weba.

## Model połączenia (dlaczego tak)

`ssh root@<VPS> → su - claude → tmux → claude --remote-control`

- Wchodzimy na VPS jako **root** (klucz SSH), ale Claude leci pod userem **`claude`** — sesja nie powinna mieć pełnej władzy nad serwerem (root ma zresztą zablokowany tryb bez zgód).
- Sesja żyje w `tmux`, więc działa dalej po zamknięciu Twojego terminala.
- `--remote-control <nazwa>` włącza sterowanie z telefonu/weba i od razu nazywa sesję.
- Sesja tmux i sesja Remote Control mają **tę samą nazwę** — łatwo je skojarzyć.

## Konfiguracja (jednorazowo)

Skill czyta dane serwera z `.env` w roocie vaulta. Wymagane jest JEDNO z dwóch:

```
VPS_HOST=<tailscale-ip-serwera>     # świeży VPS po B1: login jako root, Claude pod userem claude
VPS_SSH=vps                          # albo alias z ~/.ssh/config (login od razu jako claude, bez su)
```

`VPS_HOST` sprawdzisz na VPS komendą `tailscale ip -4`.

Opcjonalne (mają rozsądne domyślne):

```
VPS_USER=root                        # user SSH przy VPS_HOST (domyślnie root)
VPS_RUN_AS=claude                    # user, pod którym chodzi Claude (przy logowaniu jako root domyślnie claude)
VPS_VAULT_PATH=/home/claude/vault    # katalog roboczy sesji (domyślnie /home/claude/vault)
VPS_BEZ_ZGOD=1                       # sesje nie pytają o zgodę (domyślnie pytają; patrz „Zgody”)
```

Starsza nazwa `VPS_REMOTE_USER` działa tak samo jak `VPS_RUN_AS`.

Wymóg wstępny: klucz SSH działa do VPS po Tailscale IP (jak przy instalacji z lekcji B1).

## Zgody

Sesja domyślnie pyta o zgodę na polecenia i zmiany plików, a Ty zatwierdzasz je w telefonie (chyba że ustawienia Claude Code na serwerze mówią inaczej).

Tryb bez pytań włącza `new <nazwa> --bez-zgod` albo `VPS_BEZ_ZGOD=1` w `.env`. ⚠️ Sesja wykona wtedy na serwerze każde polecenie, także takie, które podsunie jej treść z maila, strony albo cudzego pliku. Asystent używa tego trybu tylko na wyraźną prośbę usera i mówi o ryzyku jednym zdaniem.

## Komendy

Wszystko przez skrypt `scripts/vps-session.js` (Node, zero zależności):

| Cel | Komenda |
|-----|---------|
| Nowa nazwana sesja | `node scripts/vps-session.js new <nazwa>` |
| Sesja bez pytań o zgodę (ryzyko, patrz „Zgody”) | `node scripts/vps-session.js new <nazwa> --bez-zgod` |
| Żywe sesje na VPS | `node scripts/vps-session.js list` |
| Ubij sesję | `node scripts/vps-session.js kill <nazwa>` |
| Podgląd w terminalu | `node scripts/vps-session.js attach <nazwa>` |
| Podgląd komendy bez łączenia | dowolna akcja + `--dry-run` |

Nazwa sesji: litery, cyfry, `-` i `_` (max 40 znaków) — walidowane, żeby nie dało się wstrzyknąć komendy.

## Jak działać (dla asystenta)

1. Odpalaj komendy przez **Bash** dokładnie w tej postaci: `node "${CLAUDE_SKILL_DIR}/scripts/vps-session.js" <akcja>`. Tylko `list` i `attach` idą bez pytania; `new` i `kill` user zatwierdza sam, bo zmieniają coś na serwerze.
2. **`new`** — po sukcesie powiedz userowi, że sesja o danej nazwie działa i można się podłączyć z telefonu/weba przez Remote Control (ta sama nazwa).
3. **`list`** — pokaż surowy output tmux (nazwy + czy przypięte).
4. **`kill`** — potwierdź którą sesję ubijasz zanim odpalisz, jeśli nazwa niejednoznaczna.
5. **`attach`** — skill tylko **wypisuje** komendę; user wkleja ją sam w swoim terminalu (attach jest interaktywny, wymaga TTY). Wyjście z podglądu bez ubijania sesji: `Ctrl+B`, potem `D`.
6. Gdy w `.env` nie ma ani `VPS_HOST`, ani `VPS_SSH` — poproś usera o dopisanie jednego z nich (patrz Konfiguracja), nie zgaduj adresu.
7. Przy diagnozie budowanej komendy używaj `--dry-run` — pokazuje pełny `ssh` i skrypt wykonywany na VPS bez łączenia z serwerem.

## Uwagi

- Sesja to `exec claude ...` w tmux — gdy Claude się zamknie (`/exit`), sesja tmux znika sama.
- `list` przy zerowej liczbie sesji zwraca `(brak aktywnych sesji)` zamiast błędu.
- Skill NIE trzyma żadnych sekretów — tylko adres serwera w `.env` (poza gitem).

## Strażnik (stała sesja `glowna-sesja`)

Opcjonalny dodatek dla osób z Pulsem na VPS. `scripts/straznik.js` chodzi tam jako job Pulsa „Zdalna sesja — strażnik” (co 5 minut, skrypt bez Claude'a) i pilnuje, żeby jedna stała sesja (domyślnie `glowna-sesja`, inna nazwa przez zmienną `STRAZNIK_SESJA`) była widoczna w telefonie:

- brak sesji → stawia nową,
- brak połączenia w dwóch sprawdzeniach z rzędu (np. sesja zarchiwizowana z telefonu) → zamyka starą i stawia nową; pracującej sesji nie rusza,
- wylogowanie albo koniec logowania za mniej niż 3 dni → job kończy się błędem i Puls wysyła powiadomienie (jeśli job ma je włączone), najwyżej raz na dobę na powód.

Połączenie czyta z `bridgeSessionId` w `~/.claude/sessions/<pid>.json`. To pole nieudokumentowane: gdy zniknie po aktualizacji, strażnik alarmuje i niczego nie ubija. Stan trzyma w `~/.claude/straznik-sesji.json`. Podgląd bez zmian: `node straznik.js --dry-run` (na VPS). Testy: `node --test` w `scripts/`.

**Chcesz na chwilę wyłączyć sesję?** Najpierw wyłącz job w Pulsie, inaczej strażnik postawi ją z powrotem.

### Włączenie strażnika (jednorazowo, na VPS)

1. Skopiuj cały folder `scripts/` tego skilla do stałego miejsca w vaultcie na VPS, np. `<vault>/.claude/scripts/zdalna-sesja/`. Folder pluginu zmienia ścieżkę przy każdej aktualizacji, a job potrzebuje stałej. Po aktualizacji pluginu skopiuj folder ponownie.
2. W Pulsie na VPS dodaj job typu skrypt: `job_type: "script"`, `command` = pełna ścieżka do skopiowanego `straznik.js`, `cron_expr: "*/5 * * * *"`, `timeout_ms: 120000`. Włącz w nim powiadomienia, żeby alarm do Ciebie dotarł.
   Strażnik też stawia sesję, która pyta o zgodę. Tryb bez pytań: `VPS_BEZ_ZGOD=1` w środowisku Pulsa na VPS (ryzyko opisane w „Zgody”).
3. Sprawdź na VPS: `node straznik.js --dry-run` wypisuje stan sesji i planowaną akcję, niczego nie zmienia.

### Ponowne logowanie na VPS (ok. raz w miesiącu)

Remote Control wymaga pełnego logowania claude.ai; token Pulsa z `claude setup-token` nie wystarcza.

1. `tmux new -d -x 400 -s login "env -u CLAUDE_CODE_OAUTH_TOKEN ~/.local/bin/claude auth login; sleep 600"`, potem `tmux capture-pane -p -J -t login` daje link.
2. User loguje się na to samo konto co w telefonie i odsyła kod (całość, razem z częścią po `#`).
3. `tmux send-keys -t login -l '<kod>'`, potem osobno `Enter`. Sprawdzenie: `claude auth status`.
4. `tmux kill-session -t login`. Rozłączoną sesję strażnik wymieni sam.
