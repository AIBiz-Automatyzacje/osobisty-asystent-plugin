---
name: kie-generate
description: Generuje grafiki I WIDEO AI przez Kie.ai — grafiki (Nano Banana 3 / GPT Image 2.5 / Nano Banana 2 / Nano Banana Pro) oraz wideo/animacje czterema silnikami do wyboru i porównania (Kling 3.0, Seedance 2.0, Seedance 2.5 do 30 s, MiniMax H3; text-to-video i image-to-video z first/end frame). Umie też zmienić tylko fragment grafiki (maska), rozbić ją na warstwy, wyciąć obiekty do przezroczystych PNG, powiększyć do 8K i zrobić grafikę na podstawie filmu z YouTube. Używaj gdy user chce wygenerować grafikę, obrazek, zmienić datę lub napis na gotowej grafice, wyciąć osobę lub obiekt ze zdjęcia, rozłożyć grafikę na warstwy, powiększyć obraz, wideo, animację, klip, rolkę AI, ożywić grafikę, zrobić seamless loop, animować postać/pixel-art albo porównać kilka modeli wideo na tym samym promptcie. Interaktywnie pyta o prompt i parametry, zapisuje do folderu na grafiki w workspace lub wskazanej lokalizacji.
allowed-tools: ["Bash", "Read", "Write", "Glob"]
---

# Kie Generate

Skill do generowania grafik AI przez API Kie.ai.

## Wybór modelu

Domyślnie używaj **Nano Banana 3** (`nano-banana-3`, Google; domyślny od 9.12.2026). Jeden model do text-to-image i do edycji (do 14 obrazów referencyjnych), pełna lista proporcji łącznie z 4:5. Cennik (kie.ai/nano-banana-3, 9.12.2026): 1K $0.02, 2K $0.03, 4K $0.045, 8K $0.09.

**GPT Image 2.5 Sunburst** (`gpt-image-2.5` → `gpt-image-2-5-sunburst-*` w API Kie) to poprzedni domyślny: wariant „optimized for quality”, wolniejszy. Skrypt automatycznie wybiera text-to-image lub image-to-image w zależności od tego czy podano `--image`. **Flare** (`gpt-image-2.5-flare`) to mniejszy, szybszy wariant. GPT Image-2 (2.0) wycofany 15.09.2026.

Przełączaj się tylko gdy user wprost o to poprosi:

| User mówi | Przekaż `--model` |
|-----------|-------------------|
| (nic, default), "Nano", "Nano Banana", "banana" | `nano-banana-3` |
| "GPT", "GPT Image", "Sunburst" | `gpt-image-2.5` (Sunburst) |
| "flare" | `gpt-image-2.5-flare` |
| "Nano Banana 2" | `nano-banana-2` |
| "Nano Banana Pro" | `nano-banana-pro` |

**Nano Banana 3 przy edycji:** `edit` bez maski rysuje cały obraz od nowa: w teście z 9.12.2026 (1 próba) napisy zostały poprawne, ale przy `--ratio auto` kadr zmienił proporcje (4:5 → 3:4) i układ się przesunął. Gdy zmiana dotyczy jednego miejsca, użyj maski (sekcja „Dodatkowe możliwości Nano Banana 3”); bez maski podawaj `--ratio` wprost. Gdy zdjęcie albo zrzut ekranu ma zostać nietknięty (ramka brandowa wokół fotki), użyj `--model gpt-image-2.5`.

**GPT Image 2.5 ograniczenia:** brak `--format` (API go ignoruje), krótsza lista ratio (bez 1:4, 1:8, 4:1, 8:1). `--resolution` 1K/2K/4K działa (cennik: 1K $0.03, 2K $0.05, 4K $0.08). Skrypt sprawdza magic bytes odpowiedzi: przy rozjeździe bezpiecznie zmienia rozszerzenie, a z `--strict-format` przerywa bez zapisu. Jeśli format ma być gwarantowany (np. PNG do dalszego kroku), przełącz na `nano-banana-2` i użyj `--strict-format`.

## Wymagania

W `.env` workspace'u:

| Zmienna | Opis | Tryby |
|---------|------|-------|
| `KIE_API_KEY` | Klucz API Kie.ai (kie.ai) | wszystkie |
| `IMGBB_API_KEY` | Klucz API ImgBB (imgbb.com/api) — temporary hosting reference images | wszystkie z obrazem wejściowym (`edit`, `compose`, `remove-bg`, `layers`, `segment`, `upscale`) |

Biblioteki Python: `requests`.

**Pierwsza konfiguracja:** jeśli user prosi o "setup", "konfigurację", "onboarding kie-generate" — przeprowadź go przez checklistę z [ONBOARDING.md](ONBOARDING.md).

## Tryby pracy

| Tryb | Opis | Kiedy użyć |
|------|------|------------|
| `generate` | text → image | Nowa grafika od zera |
| `edit` | image + instruction → image | Modyfikacja istniejącej grafiki |
| `compose` | multiple images + instruction → image | Łączenie elementów z kilku obrazków |
| `edit` + maska | image + obszar + instruction → image | Zmiana jednego miejsca (data, godzina, literówka, jeden element) |
| `remove-bg` | image → image (transparent) | Usunięcie tła z grafiki |
| `segment` | image → folder PNG (transparent) | Wycięcie wskazanych osób lub obiektów, każdy osobno |
| `layers` | image → folder PNG | Tło bez elementów + każdy element na osobnej warstwie |
| `upscale` | image → image | Powiększenie do 2K, 4K albo 8K |

## Workflow

1. **Rozpoznaj tryb** na podstawie inputu użytkownika:
   - Brak obrazków → `generate`
   - 1 obrazek + instrukcja edycji → `edit`; zmiana dotyczy jednego miejsca → `edit` z `--mask-box`
   - 2+ obrazków + instrukcja → `compose`
   - Użytkownik prosi o usunięcie tła → `remove-bg`; o wycięcie konkretnej osoby lub rzeczy → `segment`
   - „rozbij na warstwy”, „samo tło bez napisów”, elementy do animacji → `layers`
   - „powiększ”, „do druku”, „w lepszej rozdzielczości” → `upscale`
   - „zrób grafikę z tego filmu / rolki” → `generate` z `--video`

2. **Zapytaj o szczegóły** (jeśli nie podane):
   - Co ma być na grafice? (prompt)
   - Proporcje? (domyślnie 1:1, dla social media często 16:9)
   - Rozdzielczość? (1K/2K/4K/8K, domyślnie 1K)
   - Gdzie zapisać? (domyślnie wg sekcji „Domyślna lokalizacja”)

3. **Zbuduj prompt** według zasad z [prompting-guide.md](prompting-guide.md):
   - 7-elementowa struktura (styl, scena, subject, kamera, światło, tekstury, negacje)
   - Blok `TEXT CONTENT TO DISPLAY` jeśli są konkretne teksty — napisy generuje się razem z grafiką

4. **Zastosuj brand**, jeśli grafika dotyczy marki usera i w workspace istnieje `.claude/kie-brand.md` (tworzy go onboarding skilla) — wczytaj go i trzymaj się kolorów, stylu i listy „czego unikać”. Pliku nie ma → generuj bez brandu.

5. **Wywołaj skrypt** i poinformuj o wyniku

## Użycie skryptu

> **Cross-platform Python:** Przed uruchomieniem skryptów ustaw interpreter (na Windows `python3` to stub ze Sklepu Microsoft):
> ```bash
> PYTHON=""
> for cand in python3 python; do
>   p=$(command -v "$cand" 2>/dev/null) || continue
>   case "$p" in *WindowsApps*) continue;; esac
>   PYTHON="$p"; break
> done
> [ -z "$PYTHON" ] && PYTHON=python
> ```

```bash
# Generate (text → image) — domyślnie Nano Banana 3
$PYTHON {baseDir}/scripts/kie_image.py generate "prompt" output.png
$PYTHON {baseDir}/scripts/kie_image.py generate "prompt" output.png --ratio 16:9 --resolution 2K --task-file task.json

# Generate ze starszym modelem Nano Banana
$PYTHON {baseDir}/scripts/kie_image.py generate "prompt" output.png --model nano-banana-pro

# Generate / edit z GPT Image 2.5 (skrypt sam wybiera text-to-image vs image-to-image)
$PYTHON {baseDir}/scripts/kie_image.py generate "prompt" output.png --model gpt-image-2.5 --ratio 16:9 --resolution 2K
$PYTHON {baseDir}/scripts/kie_image.py edit "instruction" output.png --image input.png --model gpt-image-2.5

# Edit (image + instruction → image)
$PYTHON {baseDir}/scripts/kie_image.py edit "instruction" output.png --image input.png

# Compose (multiple images → image)
$PYTHON {baseDir}/scripts/kie_image.py compose "instruction" output.png --image img1.png --image img2.png

# Remove background
$PYTHON {baseDir}/scripts/kie_image.py remove-bg input.png output.png

# Zmiana tylko we wskazanym miejscu (x1,y1,x2,y2 jako ułamki 0-1 albo piksele)
$PYTHON {baseDir}/scripts/kie_image.py edit "Replace the text inside the orange badge with exactly: 17 GRUDNIA 19:00. Keep font and color." output.png --image input.png --mask-box 0.04,0.06,0.28,0.155

# Grafika na podstawie filmu (link YouTube albo plik lokalny)
$PYTHON {baseDir}/scripts/kie_image.py generate "prompt + TEXT CONTENT TO DISPLAY" output.jpg --video "https://youtu.be/ID" --ratio 4:5

# Przezroczyste tło od razu przy generowaniu
$PYTHON {baseDir}/scripts/kie_image.py generate "sticker of orange scissors" output.png --background transparent

# Wycięcie obiektów i warstwy — wynik to folder
$PYTHON {baseDir}/scripts/kie_image.py segment input.png wyciete/ --object "the man in the white t-shirt" --object "the mascot"
$PYTHON {baseDir}/scripts/kie_image.py layers input.png warstwy/

# Powiększenie
$PYTHON {baseDir}/scripts/kie_image.py upscale input.png output.jpg --resolution 4K

# Odzysk obrazu po przerwanym pollingu — nie tworzy drugiego taska
$PYTHON {baseDir}/scripts/kie_image.py recover <task_id> output.png
$PYTHON {baseDir}/scripts/kie_image.py recover --task-file task.json
```

## Parametry

| Parametr | Opcje | Domyślnie |
|----------|-------|-----------|
| `--model` | nano-banana-3, nano-banana-2, nano-banana-pro, gpt-image-2.5 (Sunburst), gpt-image-2.5-flare | nano-banana-3 |
| `--ratio` | 1:1, 1:4*, 1:8*, 2:3, 3:2, 3:4, 4:1*, 4:3, 4:5, 5:4, 8:1*, 9:16, 16:9, 21:9, auto | 1:1 |
| `--resolution` | 1K, 2K, 4K, 8K* | 1K (z maską, w `layers` i `segment`: dopasowana do źródła; `upscale`: 2K) |
| `--format` | png, jpg, webp* | wg rozszerzenia pliku wyjściowego |
| `--background` | auto, transparent, opaque* | auto |
| `--video` | link YouTube, URL albo plik MP4/MOV/WebM* | brak |
| `--mask-box` / `--mask` | obszar `x1,y1,x2,y2` (można powtórzyć) / własny PNG: białe = zmień, czarne = zostaw* | brak |
| `--task-file` | ścieżka JSON; atomowy zapis task_id przed pollingiem | brak |
| `--strict-format` | przerwij bez zapisu, gdy magic bytes ≠ rozszerzenie | off |

*\* Proporcje 1:4, 1:8, 4:1, 8:1 — dostępne tylko w Nano Banana 3 i Nano Banana 2*
*\* 8K, webp, `--background`, `--video` i maska — tylko Nano Banana 3*
*\* GPT Image 2.5 ignoruje `--format`; w GPT Image 2.5 ratio musi być z listy: auto, 1:1, 5:4, 9:16, 21:9, 16:9, 4:3, 3:2, 4:5, 3:4, 2:3*

Do publikacji w sieci podawaj wynik jako `.jpg`: ten sam obraz w PNG waży kilka razy więcej. PNG zostaw dla przezroczystości i dalszej obróbki.

## Dodatkowe możliwości Nano Banana 3

Wnioski z testów z 11.12.2026 (1–3 próby na tryb). Płatność za każdy obraz w wyniku wg rozdzielczości: 1K $0.02, 2K $0.03, 4K $0.045, 8K $0.09.

**Maska (`edit`, `compose`).** Obejrzyj obraz, podaj obszar w `--mask-box` z małym zapasem wokół elementu, skrypt sam zrobi maskę. Poza obszarem różnic nie widać (średnio ok. 1/255 na kanał), ale piksele nie są identyczne. Proporcje muszą zostać `auto`; maski nie łączy się z `--background` ani `--video`.

**Wideo jako źródło (`--video`).** Publiczny link YouTube albo plik do 100 MB i 10 minut. Teksty i punkty podaj w bloku `TEXT CONTENT TO DISPLAY`: model sam wybierający punkty pominął jeden z pięciu. Z podaną listą główne teksty były poprawne, ale w drobnych dopiskach pojawiła się literówka, więc przeczytaj całą grafikę przed oddaniem.

**`segment`.** Do 6 obiektów (`--object`, opis po angielsku działa dobrze) albo `--marked` z kopią obrazu, na której obiekt jest zaznaczony na czerwono. Zasłonięte fragmenty model dorysowuje. `--placement centered` rysuje obiekt od nowa, więc przy twarzach i logo zostaw `original`.

**`layers`.** Najpierw bez opisów: wtedy warstwy złożyły się w obraz zgodny z oryginałem. Gdy nagłówek był nazwany jako osobna warstwa (`--prompt` albo `--layer`), w obu próbach wrócił powiększony i przesunięty. Złóż warstwy i porównaj z oryginałem, zanim użyjesz ich dalej. Płacisz za każdą warstwę razem z tłem.

**`upscale`.** Wyostrza napisy i krawędzie, ale lekko zmienia twarze i drobne detale. Używaj do grafik z tekstem i druku, nie do zdjęć osób.

„Internal Error” w tych trybach bywa chwilowy i nie zjada kredytów: powtórz raz to samo polecenie.

## Proporcje - kiedy które

| Proporcja | Użycie |
|-----------|--------|
| `1:1` | Instagram post, avatar |
| `16:9` | YouTube thumbnail, banner, X post |
| `9:16` | Instagram/TikTok story, reel |
| `4:3` | Prezentacja |

## Domyślna lokalizacja

Folder zapisu (sprawdź w tej kolejności, ścieżki względne od głównego folderu workspace'u):
1. `KIE_OUTPUT_DIR` z `.env` workspace'u (`grep -E '^KIE_OUTPUT_DIR=' .env`), jeśli ustawione,
2. `Marketing/media/`, jeśli taki folder istnieje,
3. w przeciwnym razie `media/` (utwórz przy pierwszym zapisie, `mkdir -p`).

Nazwy opisowe, np. `post-automatyzacja-2026-01-23.png`, `infografika-korzysci-ai.png`.

## Jak działa upload reference images

Dla trybów z obrazem wejściowym (`edit`, `compose`, `remove-bg`, `layers`, `segment`, `upscale`) Kie.ai wymaga publicznego URL-a dla inputowych obrazków. Skrypt uploaduje plik do **ImgBB** (TTL 1h, auto-delete), dostaje publiczny URL i przekazuje go do API. Limit: **32 MB** na plik. Retry 3× z exponential backoff przy błędach 5xx/sieci. Tryb `generate` nie używa ImgBB i nie wymaga `IMGBB_API_KEY`; lokalny plik z `--video` idzie do magazynu Kie.ai.

## Obsługa błędów

**Kie.ai:**

| Kod | Znaczenie |
|-----|-----------|
| 401 | Sprawdź `KIE_API_KEY` |
| 402 | Brak środków na koncie Kie.ai |
| 429 | Rate limit — poczekaj |

**ImgBB:**

| Sytuacja | Rozwiązanie |
|----------|-------------|
| `IMGBB_API_KEY not configured` | Dodaj klucz do `.env` (imgbb.com/api) |
| `File too large: X MB (limit 32 MB)` | Skompresuj lub zmniejsz rozdzielczość przed uploadem |
| `ImgBB upload failed after 3 attempts` | Problem sieci/API ImgBB — spróbuj ponownie za chwilę |

---

## Wideo — Kling 3.0 · Seedance 2.0 · Seedance 2.5 · MiniMax H3

Do generowania wideo i animacji służy osobny skrypt `scripts/kie_video.py` (ten sam flow API co grafiki: createTask → recordInfo → download). Wymaga tylko `KIE_API_KEY` — obrazy wejściowe uploaduje przez natywny magazyn kie.ai (nie ImgBB).

Cztery silniki za jednym interfejsem — po to, żeby ten sam prompt puścić kilkoma modelami i porównać wynik:

| `--model` | Model w API | Sterowanie jakością | Dźwięk | Uwagi |
|-----------|-------------|---------------------|--------|-------|
| `kling` (default) | `kling-3.0/video` | `--mode std/pro/4K` | tak | 3-15 s, aspect 16:9 / 9:16 / 1:1 |
| `seedance` | `bytedance/seedance-2` | `--resolution 480p/720p/1080p/4k` | tak | 4-15 s, aspect też 4:3, 21:9, `adaptive` |
| `seedance25` | `bytedance/seedance-2-5` | `--resolution 480p/720p` | tak | **4-30 s** — jedyny silnik z klipami dłuższymi niż 15 s; aspect domyślnie `adaptive`, obraz do 30 MB. Cena beta: 720p ~$0.315/s bez wideo wejściowego |
| `minimax` | `minimax-h3/image-to-video`<br>`minimax-h3/text-to-video` | `--resolution 768P/2K` | nie | 4-15 s, obraz do 30 MB; **i2v nie przyjmuje `--aspect-ratio`** (kadr bierze z klatki) |

`kie_video.py models` wypisuje tę ściągę w terminalu, bez wywoływania API.

Skrypt waliduje kombinacje przed wysłaniem taska — `--mode` przy Seedance, `--resolution` przy Klingu czy `--sound` przy MiniMaksie kończą się czytelnym błędem, a nie spalonym zleceniem. Różnice, które builder ukrywa: Kling bierze klatki jako listę `image_urls`, pozostałe dwa jako osobne `first_frame_url` / `last_frame_url`; `duration` to string w Klingu, a integer w reszcie.

**Porównanie silników na jednym promptcie:**

```bash
for M in kling seedance seedance25 minimax; do
  $PYTHON {baseDir}/scripts/kie_video.py image-to-video "opis ruchu" out_$M.mp4 \
    --model $M --first sprite.png --end sprite.png --duration 5 &
done; wait
```

### Kiedy używać

| User mówi | Komenda |
|-----------|---------|
| "wygeneruj wideo", "zrób klip", opis sceny bez obrazka | `generate` (text-to-video) |
| "ożyw tę grafikę", "animuj postać", ma obraz startowy | `image-to-video` |
| "seamless loop", "zapętlona animacja pixel-art" | `image-to-video` z `--first` = `--end` (ten sam plik) |
| "długi klip", "wideo powyżej 15 sekund" | `--model seedance25 --duration 16-30` (jedyny silnik z takim zakresem) |
| "porównaj modele", "zrób to drugim modelem", "który silnik lepszy" | ta sama komenda z różnym `--model` |
| "jakie mamy modele wideo" | `models` |
| polling się urwał, mam task_id | `recover` |

### Komendy

> Ustaw interpreter `$PYTHON` tym samym blokiem co przy grafikach (pomija atrapę Pythona ze Sklepu Microsoft).

```bash
# Lista silników i ich parametrów (bez wywołania API)
$PYTHON {baseDir}/scripts/kie_video.py models

# Text → video
$PYTHON {baseDir}/scripts/kie_video.py generate "prompt sceny" out.mp4 --duration 5 --aspect-ratio 16:9
$PYTHON {baseDir}/scripts/kie_video.py generate "prompt sceny" out.mp4 --model seedance --resolution 1080p
$PYTHON {baseDir}/scripts/kie_video.py generate "prompt sceny" out.mp4 --model seedance25 --duration 20

# Image → video: first frame + opcjonalny end frame
$PYTHON {baseDir}/scripts/kie_video.py image-to-video "opis ruchu" out.mp4 --first frame.png --aspect-ratio 16:9 --task-file video-task.json
$PYTHON {baseDir}/scripts/kie_video.py image-to-video "opis ruchu" out.mp4 --first start.png --end koniec.png --aspect-ratio 1:1
$PYTHON {baseDir}/scripts/kie_video.py image-to-video "opis ruchu" out.mp4 --model minimax --first start.png --resolution 2K

# Odzysk po przerwanym pollingu (NIE płacisz drugi raz)
$PYTHON {baseDir}/scripts/kie_video.py recover <task_id> out.mp4
$PYTHON {baseDir}/scripts/kie_video.py recover --task-file video-task.json
```

### Parametry wideo

| Parametr | Opcje | Domyślnie |
|----------|-------|-----------|
| `--model` | kling, seedance, seedance25, minimax | kling |
| `--duration` | 3–15 s (Kling) · 4–15 s (Seedance 2.0, MiniMax) · 4–30 s (Seedance 2.5) | 5 |
| `--aspect-ratio` | zależnie od silnika — patrz tabela wyżej | 16:9 (generate) / brak (image-to-video) |
| `--resolution` | Seedance 2.0: 480p/720p/1080p/4k · Seedance 2.5: 480p/720p · MiniMax: 768P/2K | 720p / 2K |
| `--mode` | **tylko Kling:** std (720p), pro (1080p), 4K | std |
| `--sound` | flaga — Kling i oba Seedance (MiniMax nie generuje dźwięku) | off |
| `--task-file` | atomowy JSON z task_id zapisany przed pollingiem | brak |

### Jak działa image_urls (first / end frame)

W trybie single-shot: `--first` = klatka początkowa (index 0), `--end` = klatka końcowa (index 1). Dla image-to-video podaj jawne `--aspect-ratio` (wyjątek: MiniMax, który bierze kadr z klatki); skrypt nie zgaduje 1:1. Obrazy: **prawdziwy JPG/PNG**, limit zależy od silnika. Plik WebP podszywający się pod `.png` jest odrzucany przed płatnym taskiem — skrypt nie instaluje ani nie zakłada `ffmpeg`.

### Przykład: zapętlona animacja (seamless loop)

Keyframe 1024×1024 (1:1), ten sam plik jako first i end frame daje płynną zapętloną animację (np. postać pixel-art):

```bash
$PYTHON {baseDir}/scripts/kie_video.py image-to-video \
  "pixel-art egg character, subtle idle bounce animation, seamless loop, retro game sprite" \
  egg_idle_loop.mp4 --first egg.png --end egg.png --duration 5 --aspect-ratio 1:1 --mode std
```

### Ważne o wideo

- **Rendery są WOLNE.** Polling ma budżet 40 min. Z `--task-file` task_id jest zapisany atomowo NATYCHMIAST po createTask i przed pollingiem; stdout nadal pokazuje `>>> RECOVERY`. Po przerwaniu użyj `recover`, nigdy ponownego `generate`.
- **Ceny (orientacyjnie):** std ~27 kredytów/s, 4K ~30 kredytów/s → wideo 5s std ≈ 135 kredytów. Nieudane taski nie zjadają kredytów.
- Uruchamiaj generację wideo w tle (`run_in_background`) albo z dużym timeoutem — nie blokuj sesji na 40 min.

---

## Referencje

- Zasady tworzenia promptów: [prompting-guide.md](prompting-guide.md)
- Brand usera: `.claude/kie-brand.md` w workspace (tworzy onboarding, krok 6)
