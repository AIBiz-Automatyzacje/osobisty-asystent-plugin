#!/usr/bin/env python3
"""
Kie.ai Image Generator - Nano Banana 3 (default) / Nano Banana 2 / Nano Banana Pro / GPT Image 2.5

Usage:
    # Generate (text → image)
    python kie_image.py generate "prompt" output.png
    python kie_image.py generate "prompt" output.png --ratio 16:9 --resolution 2K
    python kie_image.py generate "prompt" output.png --task-file image-task.json --strict-format

    # Recover without a second createTask
    python kie_image.py recover <task_id> output.png
    python kie_image.py recover --task-file image-task.json

    # Edit (image + instruction → image)
    python kie_image.py edit "change background to sunset" output.png --image input.png

    # Compose (multiple images + instruction → image)
    python kie_image.py compose "combine these in collage style" output.png --image img1.png --image img2.png

    # Remove background
    python kie_image.py remove-bg input.png output.png

    # Edit only a marked area (Nano Banana 3)
    python kie_image.py edit "change the date to 17.12" output.png --image input.png --mask-box 0.05,0.07,0.25,0.15

    # Image based on a video (public YouTube link or local MP4/MOV/WebM)
    python kie_image.py generate "infographic with 5 points: ..." output.png --video https://youtu.be/ID

    # Split into layers / cut out objects (many files → output directory)
    python kie_image.py layers input.png layers_dir --num-layers 4
    python kie_image.py segment input.png cutouts_dir --object "the man" --object "the mascot"

    # Upscale
    python kie_image.py upscale input.png output.png --resolution 4K

Examples:
    python kie_image.py generate "futuristic city at night, neon lights" city.png
    python kie_image.py edit "add orange glow effect" result.png --image photo.png --resolution 2K
    python kie_image.py compose "style transfer: apply style from first to second" out.png --image style.png --image content.png
    python kie_image.py remove-bg photo.png photo_nobg.png
"""

import argparse
import json
import os
import struct
import sys
import tempfile
import time
import zlib

import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env_loader import find_workspace, load_env
WORKSPACE = find_workspace(script_path=__file__)
load_env(WORKSPACE)

# Kie.ai
KIE_API_KEY = os.environ.get("KIE_API_KEY")
BASE_URL = "https://api.kie.ai/api/v1"

# ImgBB (temporary public URL hosting for reference images)
IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY")
IMGBB_EXPIRATION = 3600  # 1h TTL, Kie.ai pobiera w sekundę
IMGBB_MAX_SIZE_MB = 32

ASPECT_RATIOS = ["1:1", "1:4", "1:8", "2:3", "3:2", "3:4", "4:1", "4:3", "4:5", "5:4", "8:1", "9:16", "16:9", "21:9", "auto"]
MODELS = ["nano-banana-3", "nano-banana-2", "nano-banana-pro", "gpt-image-2.5", "gpt-image-2.5-flare"]
DEFAULT_MODEL = "nano-banana-3"
GPT_MODELS = {"gpt-image-2.5": "sunburst", "gpt-image-2.5-flare": "flare"}
RESOLUTIONS = ["1K", "2K", "4K", "8K"]  # 8K tylko Nano Banana 3
FORMATS = ["png", "jpg", "webp"]  # webp tylko Nano Banana 3
BACKGROUNDS = ["auto", "transparent", "opaque"]
PLACEMENTS = ["original", "centered"]

# Tryby Nano Banana 3 na osobnych modelach Kie
LAYERS_MODEL = "nano-banana-3-layer-decomposition"
SEGMENT_MODEL = "nano-banana-3-segment"
UPSCALE_MODEL = "nano-banana-3-upscale"

# Progi Kie są liczone z powierzchni obrazu, nie z boku
TIER_PIXELS = {"1K": 1024 ** 2, "2K": 2048 ** 2, "4K": 4096 ** 2, "8K": 8192 ** 2}

VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm")
VIDEO_MAX_MB = 100
LONG_POLL_ATTEMPTS = 360  # 30 min: wideo, 8K, warstwy

MAGIC_TO_EXTENSION = {
    "png": ".png",
    "jpeg": ".jpg",
    "webp": ".webp",
}

GPT_RATIOS = {"auto", "1:1", "5:4", "9:16", "21:9", "16:9", "4:3", "3:2", "4:5", "3:4", "2:3"}


def upload_to_imgbb(local_path: str) -> str:
    """Upload pliku do ImgBB, zwróć publiczny URL (TTL 1h). Retry 3x na 5xx/network errors."""
    if not IMGBB_API_KEY:
        raise Exception("IMGBB_API_KEY not configured in .env")

    size_mb = os.path.getsize(local_path) / (1024 * 1024)
    if size_mb > IMGBB_MAX_SIZE_MB:
        raise Exception(f"File too large: {size_mb:.1f} MB (ImgBB limit: {IMGBB_MAX_SIZE_MB} MB)")

    filename = os.path.basename(local_path)
    print(f"  Uploading {filename} to ImgBB ({size_mb:.1f} MB)...")

    last_error = None
    for attempt in range(3):
        try:
            with open(local_path, "rb") as f:
                res = requests.post(
                    "https://api.imgbb.com/1/upload",
                    data={"key": IMGBB_API_KEY, "expiration": IMGBB_EXPIRATION},
                    files={"image": f},
                    timeout=60
                )
            if res.status_code == 200:
                url = res.json()["data"]["url"]
                print(f"  Uploaded: {url}")
                return url
            if res.status_code < 500:
                raise Exception(f"ImgBB upload failed {res.status_code}: {res.text}")
            last_error = f"{res.status_code}: {res.text}"
        except requests.RequestException as e:
            last_error = str(e)

        if attempt < 2:
            backoff = 2 ** attempt
            print(f"  Upload attempt {attempt + 1} failed ({last_error}), retrying in {backoff}s...")
            time.sleep(backoff)

    raise Exception(f"ImgBB upload failed after 3 attempts: {last_error}")


def resolve_model_id(model: str, has_images: bool) -> str:
    """User-facing 'gpt-image-2.5' (= Sunburst, jakość) / 'gpt-image-2.5-flare' (szybszy)
    rozgałęzia się na wewnętrzne ID Kie w zależności od trybu."""
    variant = GPT_MODELS.get(model)
    if variant:
        mode = "image-to-image" if has_images else "text-to-image"
        return f"gpt-image-2-5-{variant}-{mode}"
    return model


def read_image_size(path: str) -> tuple:
    """Szerokość i wysokość PNG/JPEG tak, jak obraz się wyświetla (z obrotem EXIF)."""
    data = Path(path).read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return struct.unpack(">II", data[16:24])
    if not data.startswith(b"\xff\xd8"):
        raise Exception(f"{path}: potrzebny PNG albo JPEG")

    rotated = False
    pos = 2
    while pos + 9 < len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            pos += 2
            continue
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        segment = data[pos + 4:pos + 2 + length]
        if marker == 0xE1 and segment.startswith(b"Exif\x00\x00"):
            rotated = _exif_orientation(segment[6:]) in (5, 6, 7, 8)
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", segment[1:5])
            return (height, width) if rotated else (width, height)
        pos += 2 + length
    raise Exception(f"{path}: nie udało się odczytać wymiarów JPEG")


def _exif_orientation(tiff: bytes) -> int:
    try:
        order = "<" if tiff[:2] == b"II" else ">"
        offset = struct.unpack(order + "I", tiff[4:8])[0]
        count = struct.unpack(order + "H", tiff[offset:offset + 2])[0]
        for i in range(count):
            entry = tiff[offset + 2 + i * 12:offset + 14 + i * 12]
            if struct.unpack(order + "H", entry[:2])[0] == 0x0112:
                return struct.unpack(order + "H", entry[8:10])[0]
    except (struct.error, IndexError):
        pass
    return 1


def matching_resolution(size: tuple, maximum: str = "4K") -> str:
    """Najmniejszy próg, który nie zmniejsza obrazu źródłowego (z 10% tolerancją)."""
    area = size[0] * size[1]
    for tier in RESOLUTIONS:
        if tier == maximum or TIER_PIXELS[tier] >= area * 0.9:
            return tier
    return maximum


def matching_ratio(size: tuple) -> str:
    """Proporcja z listy Kie zgodna z obrazem (do 2% różnicy), inaczej auto."""
    actual = size[0] / size[1]

    def error(ratio):
        w, h = ratio.split(":")
        return abs(int(w) / int(h) / actual - 1)

    best = min((r for r in ASPECT_RATIOS if r != "auto"), key=error)
    return best if error(best) <= 0.02 else "auto"


def parse_mask_box(text: str, size: tuple) -> tuple:
    """x1,y1,x2,y2 w pikselach albo jako ułamki 0-1 (gdy wszystkie wartości <= 1)."""
    try:
        values = [float(v) for v in text.split(",")]
    except ValueError:
        values = []
    if len(values) != 4:
        raise Exception(f"--mask-box '{text}': podaj x1,y1,x2,y2")
    if all(0 <= v <= 1 for v in values):
        values = [values[0] * size[0], values[1] * size[1], values[2] * size[0], values[3] * size[1]]
    x1, y1, x2, y2 = (int(round(v)) for v in values)
    if not (0 <= x1 < x2 <= size[0] and 0 <= y1 < y2 <= size[1]):
        raise Exception(f"--mask-box '{text}' nie mieści się w obrazie {size[0]}x{size[1]}")
    return x1, y1, x2, y2


def write_mask_png(path: str, size: tuple, boxes: list):
    """Maska dla Kie: białe = do zmiany, czarne = zostaje. Czysty Python, bez Pillow."""
    width, height = size
    rows = []
    for y in range(height):
        row = bytearray(width)
        for x1, y1, x2, y2 in boxes:
            if y1 <= y < y2:
                row[x1:x2] = b"\xff" * (x2 - x1)
        rows.append(b"\x00" + bytes(row))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")
    )


def resolve_format(requested: str, output: str, model: str, background: str = "auto") -> str:
    """Bez --format decyduje rozszerzenie pliku wyjściowego."""
    suffix = Path(output).suffix.lower()
    fmt = requested or {".png": "png", ".jpg": "jpg", ".jpeg": "jpg", ".webp": "webp"}.get(suffix)
    if fmt == "webp" and model != "nano-banana-3":
        if requested:
            raise Exception("--format webp działa tylko z nano-banana-3")
        fmt = "png"
    if background == "transparent" and fmt == "jpg":
        raise Exception("Przezroczyste tło wymaga PNG albo WebP, nie JPG")
    return fmt or "png"


def check_video(video: str):
    """Link http(s) przepuszczamy, plik lokalny musi spełniać limity Kie."""
    if video.startswith(("http://", "https://")):
        return
    if not os.path.exists(video):
        raise Exception(f"Video not found: {video}")
    if Path(video).suffix.lower() not in VIDEO_EXTENSIONS:
        raise Exception("Wideo musi być w formacie MP4, MOV albo WebM")
    size_mb = os.path.getsize(video) / (1024 * 1024)
    if size_mb > VIDEO_MAX_MB:
        raise Exception(f"Wideo ma {size_mb:.0f} MB, limit Kie to {VIDEO_MAX_MB} MB i 10 minut")


def validate_options(model: str, ratio: str, resolution: str, background: str,
                     video: str, has_mask: bool, image_count: int):
    """Zatrzymaj złą kombinację przed uploadem i płatnym taskiem."""
    if model != "nano-banana-3":
        used = [name for name, on in (
            ("--resolution 8K", resolution == "8K"), ("--background", background != "auto"),
            ("--video", bool(video)), ("--mask / --mask-box", has_mask),
        ) if on]
        if used:
            raise Exception(f"{', '.join(used)} działa tylko z nano-banana-3 (wybrany model: {model})")
        return
    if has_mask:
        if ratio != "auto":
            raise Exception("Z maską proporcje muszą być auto (usuń --ratio)")
        if background != "auto":
            raise Exception("Maski nie można łączyć z --background")
        if video:
            raise Exception("Maski nie można łączyć z --video")
    limit = 13 if has_mask else 14
    if image_count > limit:
        raise Exception(f"Za dużo obrazów: {image_count}, limit {limit}")


def build_task_payload(prompt: str, image_urls: list, ratio: str, resolution: str, output_format: str,
                       model: str, extra: dict = None) -> dict:
    """Zbuduj payload — GPT Image 2.5 i Nano Banana 3 mają inny schema niż starsze Nano Banana.
    extra: dodatkowe pola Nano Banana 3 (background, video_url, mask_url)."""
    if model in GPT_MODELS:
        if ratio not in GPT_RATIOS:
            raise Exception(f"GPT Image 2.5 nie wspiera proporcji '{ratio}'. Dozwolone: {sorted(GPT_RATIOS)}")
        actual_model = resolve_model_id(model, bool(image_urls))
        input_payload = {"prompt": prompt, "aspect_ratio": ratio, "resolution": resolution}
        if image_urls:
            input_payload["input_urls"] = image_urls
        return {"model": actual_model, "input": input_payload}

    if model == "nano-banana-3":
        return {
            "model": model,
            "input": {
                "prompt": prompt,
                "image_input": image_urls,
                "aspect_ratio": ratio,
                "resolution": resolution,
                "output_format": output_format,
                **(extra or {}),
            }
        }

    return {
        "model": model,
        "input": {
            "prompt": prompt,
            "image_input": image_urls,
            "aspect_ratio": ratio,
            "resolution": resolution,
            "output_format": output_format
        }
    }


def write_task_file(path: str, payload: dict):
    """Zapisz stan odzysku atomowo i prywatnie (o ile system wspiera chmod)."""
    if not path:
        return
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent), text=True)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_task_file(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not data.get("task_id") or not data.get("output"):
        raise Exception(f"Task file bez task_id/output: {path}")
    return data


def create_task(prompt: str, image_urls: list, ratio: str, resolution: str, output_format: str,
                model: str = DEFAULT_MODEL, extra: dict = None) -> str:
    """Utwórz task generacji, zwróć taskId."""
    return submit_task(build_task_payload(prompt, image_urls, ratio, resolution, output_format, model, extra))


def submit_task(payload: dict) -> str:
    """Wyślij gotowy payload do Kie (jeden raz, bez ponawiania), zwróć taskId."""
    response = requests.post(
        f"{BASE_URL}/jobs/createTask",
        headers={"Authorization": f"Bearer {KIE_API_KEY}"},
        json=payload,
        timeout=60,
    )

    if response.status_code != 200:
        raise Exception(f"API error {response.status_code}: {response.text}")

    data = response.json()
    if not data.get("data"):
        raise Exception(f"API error {data.get('code')}: {data.get('msg')}")
    if "taskId" not in data["data"]:
        raise Exception(f"Unexpected response: {data}")

    return data["data"]["taskId"]


def poll_task(task_id: str, max_attempts: int = 120) -> dict:
    """Polluj status aż zakończony, zwróć wynik."""
    for attempt in range(max_attempts):
        time.sleep(5)

        response = requests.get(
            f"{BASE_URL}/jobs/recordInfo",
            headers={"Authorization": f"Bearer {KIE_API_KEY}"},
            params={"taskId": task_id},
            timeout=60,
        )

        if response.status_code != 200:
            raise Exception(f"Poll error {response.status_code}: {response.text}")

        data = response.json()["data"]
        state = data.get("state", "unknown")

        if state == "success":
            result_json = data.get("resultJson", "{}")
            return json.loads(result_json)
        elif state == "fail":
            raise Exception(f"Generation failed: {data.get('failMsg', 'Unknown error')}")

        print(f"[{attempt + 1}/{max_attempts}] Generating... (status: {state})")

    raise Exception(f"Timeout after {max_attempts * 5} seconds")


def detect_image_format(content: bytes) -> str:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if content.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return "unknown"


def download_image(url: str, output_path: str, strict_format: bool = False) -> str:
    """Pobierz atomowo; rozszerzenie zawsze ma zgadzać się z magic bytes."""
    response = requests.get(url, timeout=300)

    if response.status_code != 200:
        raise Exception(f"Download error {response.status_code}")

    actual_format = detect_image_format(response.content)
    if actual_format == "unknown":
        raise Exception("Downloaded file is not PNG, JPEG or WebP")
    requested = Path(output_path).suffix.lower()
    requested_format = "jpeg" if requested in (".jpg", ".jpeg") else requested.lstrip(".")
    actual_path = Path(output_path)
    if requested_format != actual_format:
        if strict_format:
            raise Exception(
                f"Format mismatch: requested {requested_format or 'no extension'}, got {actual_format}. "
                "No file was saved."
            )
        actual_path = actual_path.with_suffix(MAGIC_TO_EXTENSION[actual_format])
        print(f"  Format mismatch: requested {requested_format or 'none'}, got {actual_format}; saving as {actual_path}")

    actual_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{actual_path.name}.", dir=str(actual_path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(response.content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, actual_path)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return str(actual_path)


def create_remove_bg_task(image_url: str) -> str:
    """Utwórz task usuwania tła, zwróć taskId."""
    response = requests.post(
        f"{BASE_URL}/jobs/createTask",
        headers={"Authorization": f"Bearer {KIE_API_KEY}"},
        json={
            "model": "recraft/remove-background",
            "input": {
                "image": image_url
            }
        }
    )

    if response.status_code != 200:
        raise Exception(f"API error {response.status_code}: {response.text}")

    data = response.json()
    if "data" not in data or "taskId" not in data["data"]:
        raise Exception(f"Unexpected response: {data}")

    return data["data"]["taskId"]


def run_generation(prompt: str, output: str, image_urls: list, ratio: str, resolution: str,
                   fmt: str, model: str = DEFAULT_MODEL, task_file: str = None,
                   strict_format: bool = False, extra: dict = None):
    """Wspólna logika dla wszystkich trybów."""
    print(f"Creating task...")
    print(f"  Model: {resolve_model_id(model, bool(image_urls))}")
    print(f"  Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}")
    print(f"  Ratio: {ratio}, Resolution: {resolution}, Format: {fmt}")
    if image_urls:
        print(f"  Reference images: {len(image_urls)}")
    if extra:
        print(f"  Extra: {extra}")

    if extra:
        task_id = create_task(prompt, image_urls, ratio, resolution, fmt, model, extra)
    else:
        task_id = create_task(prompt, image_urls, ratio, resolution, fmt, model)
    print(f"  Task ID: {task_id}")
    task_state = {
        "schema": 1,
        "kind": "image",
        "task_id": task_id,
        "output": str(Path(output).resolve()),
        "model": resolve_model_id(model, bool(image_urls)),
        "ratio": ratio,
        "requested_format": fmt,
        "strict_format": strict_format,
        "state": "created",
        "created_at": int(time.time()),
    }
    write_task_file(task_file, task_state)
    if task_file:
        print(f"  Recovery state: {task_file}")

    print(f"Polling for result...")
    if resolution == "8K" or "video_url" in (extra or {}):
        result = poll_task(task_id, LONG_POLL_ATTEMPTS)
    else:
        result = poll_task(task_id)

    if "resultUrls" not in result or not result["resultUrls"]:
        raise Exception(f"No result URLs in response: {result}")

    image_url = result["resultUrls"][0]
    print(f"Downloading image...")
    actual_output = download_image(image_url, output, strict_format)
    task_state.update({"state": "downloaded", "actual_output": str(Path(actual_output).resolve())})
    write_task_file(task_file, task_state)

    print(f"Image saved to: {actual_output}")


def download_many(urls: list, output_dir: str, names: list) -> list:
    """Zapisz wszystkie wyniki do folderu jako 00-nazwa.png, 01-nazwa.png..."""
    saved = []
    for i, url in enumerate(urls):
        name = names[i] if i < len(names) else f"element-{i}"
        saved.append(download_image(url, str(Path(output_dir) / f"{i:02d}-{name}.png")))
    return saved


def run_tool(payload: dict, output: str, mode: str, names: list = None, task_file: str = None,
             strict_format: bool = False):
    """Wspólny przebieg dla layers, segment (folder plików) i upscale (jeden plik)."""
    print(f"Creating task...")
    print(f"  Model: {payload['model']}")
    print(f"  Input: {json.dumps(payload['input'], ensure_ascii=False)}")
    task_id = submit_task(payload)
    print(f"  Task ID: {task_id}")
    task_state = {
        "schema": 1, "kind": "image", "mode": mode, "task_id": task_id,
        "output": str(Path(output).resolve()), "model": payload["model"],
        "names": names or [], "strict_format": strict_format, "state": "created",
        "created_at": int(time.time()),
    }
    write_task_file(task_file, task_state)
    if task_file:
        print(f"  Recovery state: {task_file}")

    print(f"Polling for result...")
    result = poll_task(task_id, LONG_POLL_ATTEMPTS)
    urls = result.get("resultUrls")
    if not urls:
        raise Exception(f"No result URLs in response: {result}")
    save_results(urls, output, task_state, task_file, strict_format)


def save_results(urls: list, output: str, state: dict, task_file: str, strict_format: bool):
    if state.get("mode") in ("layers", "segment"):
        saved = download_many(urls, output, state.get("names", []))
    else:
        saved = [download_image(urls[0], output, strict_format)]
    state.update({"state": "downloaded", "actual_output": str(Path(saved[0]).resolve()),
                  "actual_outputs": [str(Path(p).resolve()) for p in saved]})
    write_task_file(task_file, state)
    for path in saved:
        print(f"Image saved to: {path}")


def build_layers_payload(image_url: str, ratio: str, resolution: str, num_layers: str = "auto",
                         layer_prompts: list = None, prompt: str = None) -> dict:
    data = {"image_url": image_url, "resolution": resolution, "aspect_ratio": ratio}
    data["num_layers"] = num_layers if num_layers == "auto" else int(num_layers)
    if layer_prompts:
        if not 3 <= len(layer_prompts) <= 6:
            raise Exception("--layer: podaj od 3 do 6 opisów, pierwszy to tło")
        if data["num_layers"] not in ("auto", len(layer_prompts)):
            raise Exception("--num-layers musi być równe liczbie opisów --layer")
        data["layer_prompts"] = layer_prompts
    if prompt:
        data["prompt"] = prompt
    return {"model": LAYERS_MODEL, "input": data}


def build_segment_payload(image_url: str, resolution: str, objects: list = None, marked_url: str = None,
                          placement: str = "original", prompt: str = None) -> dict:
    data = {"image_url": image_url, "placement": placement, "resolution": resolution}
    if objects:
        data["objects"] = objects
    if marked_url:
        data["marked_image_url"] = marked_url
    if prompt:
        data["prompt"] = prompt
    return {"model": SEGMENT_MODEL, "input": data}


def slug(text: str) -> str:
    """Krótka nazwa pliku z opisu obiektu."""
    table = str.maketrans("ąćęłńóśźż", "acelnoszz")
    clean = "".join(c if c.isascii() and c.isalnum() else "-" for c in text.lower().translate(table))
    return "-".join(part for part in clean.split("-") if part)[:40].strip("-") or "element"


def check_source(path: str) -> tuple:
    """Plik istnieje i jest PNG/JPEG (tego wymagają layers, segment, upscale i maska). Zwraca wymiary."""
    if not os.path.exists(path):
        raise Exception(f"Image not found: {path}")
    return read_image_size(path)


def run_special_mode(args):
    """Tryby layers, segment i upscale."""
    size = check_source(args.input)

    if args.mode == "upscale":
        fmt = resolve_format(args.format, args.output, "nano-banana-3")
        url = upload_to_imgbb(args.input)
        payload = {"model": UPSCALE_MODEL, "input": {
            "image_url": url, "resolution": args.resolution, "output_format": "jpeg" if fmt == "jpg" else fmt,
        }}
        run_tool(payload, args.output, "upscale", None, args.task_file, args.strict_format)
        return

    if Path(args.output).exists() and not Path(args.output).is_dir():
        raise Exception(f"{args.output}: ten tryb zapisuje kilka plików, podaj folder")
    resolution = args.resolution or matching_resolution(size)

    if args.mode == "layers":
        ratio = args.ratio or matching_ratio(size)
        # Pierwsze wywołanie sprawdza opisy warstw przed uploadem
        build_layers_payload("", ratio, resolution, args.num_layers, args.layers, args.prompt)
        url = upload_to_imgbb(args.input)
        payload = build_layers_payload(url, ratio, resolution, args.num_layers, args.layers, args.prompt)
        names = ["tlo"] + [slug(text) for text in (args.layers or [])[1:]]
        run_tool(payload, args.output, "layers", names, args.task_file)
        return

    if not args.objects and not args.marked:
        raise Exception("segment wymaga --object albo --marked")
    if len(args.objects or []) > 6:
        raise Exception("segment: najwyżej 6 obiektów naraz")
    if args.marked and check_source(args.marked) != size:
        raise Exception("--marked musi mieć te same wymiary co obraz źródłowy")
    url = upload_to_imgbb(args.input)
    marked_url = upload_to_imgbb(args.marked) if args.marked else None
    payload = build_segment_payload(url, resolution, args.objects, marked_url, args.placement, args.prompt)
    names = [slug(text) for text in args.objects] if args.objects else ["zaznaczony"]
    run_tool(payload, args.output, "segment", names, args.task_file)


def recover_image(task_id: str, output: str, task_file: str = None, strict_format: bool = False):
    """Odzyskaj istniejący task; nigdy nie wywołuje createTask."""
    state = None
    if task_file:
        state = read_task_file(task_file)
        task_id = task_id or state["task_id"]
        output = output or state["output"]
        strict_format = strict_format or bool(state.get("strict_format"))
    if not task_id or not output:
        raise Exception("recover wymaga task_id i output albo kompletnego --task-file")
    print(f"Recovering image task {task_id}...")
    result = poll_task(task_id)
    urls = result.get("resultUrls")
    if not urls:
        raise Exception(f"No result URLs in response: {result}")
    if state and state.get("mode") in ("layers", "segment", "upscale"):
        save_results(urls, output, state, task_file, strict_format)
        return
    if len(urls) > 1:
        # layers / segment bez --task-file: output to folder
        for path in download_many(urls, output, []):
            print(f"Image saved to: {path}")
        return
    actual_output = download_image(urls[0], output, strict_format)
    if task_file:
        state.update({"state": "downloaded", "actual_output": str(Path(actual_output).resolve())})
        write_task_file(task_file, state)
    print(f"Image saved to: {actual_output}")


def main():
    if not KIE_API_KEY:
        print("Error: KIE_API_KEY environment variable not set")
        sys.exit(1)
    parser = argparse.ArgumentParser(description="Kie.ai Image Generator")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    # generate subcommand
    gen = subparsers.add_parser("generate", help="Generate image from text prompt")
    gen.add_argument("prompt", help="Text prompt for image generation")
    gen.add_argument("output", help="Output file path (e.g., output.png)")
    gen.add_argument("--model", default=DEFAULT_MODEL, choices=MODELS, help="Model (default: nano-banana-3; gpt-image-2.5 = Sunburst, gpt-image-2.5-flare = szybszy wariant)")
    gen.add_argument("--ratio", default="1:1", choices=ASPECT_RATIOS, help="Aspect ratio (default: 1:1)")
    gen.add_argument("--resolution", choices=RESOLUTIONS, help="Resolution (default: 1K; with a mask: matches the source). 8K only nano-banana-3")
    gen.add_argument("--format", choices=FORMATS, help="Output format (default: from the output file extension). webp only nano-banana-3")
    gen.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")
    gen.add_argument("--strict-format", action="store_true", help="Fail instead of changing extension on magic-byte mismatch")

    # edit subcommand
    edit = subparsers.add_parser("edit", help="Edit image with instruction")
    edit.add_argument("instruction", help="Edit instruction (e.g., 'change background to sunset')")
    edit.add_argument("output", help="Output file path")
    edit.add_argument("--image", required=True, help="Input image to edit")
    edit.add_argument("--model", default=DEFAULT_MODEL, choices=MODELS, help="Model (default: nano-banana-3; gpt-image-2.5 = Sunburst, gpt-image-2.5-flare = szybszy wariant)")
    edit.add_argument("--ratio", default="auto", choices=ASPECT_RATIOS, help="Aspect ratio (default: auto)")
    edit.add_argument("--resolution", choices=RESOLUTIONS, help="Resolution (default: 1K; with a mask: matches the source). 8K only nano-banana-3")
    edit.add_argument("--format", choices=FORMATS, help="Output format (default: from the output file extension). webp only nano-banana-3")
    edit.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")
    edit.add_argument("--strict-format", action="store_true", help="Fail instead of changing extension on magic-byte mismatch")

    # compose subcommand
    comp = subparsers.add_parser("compose", help="Compose multiple images")
    comp.add_argument("instruction", help="Composition instruction")
    comp.add_argument("output", help="Output file path")
    comp.add_argument("--image", action="append", required=True, dest="images", help="Input images (use multiple times)")
    comp.add_argument("--model", default=DEFAULT_MODEL, choices=MODELS, help="Model (default: nano-banana-3; gpt-image-2.5 = Sunburst, gpt-image-2.5-flare = szybszy wariant)")
    comp.add_argument("--ratio", choices=ASPECT_RATIOS, help="Aspect ratio (default: 1:1; with a mask: auto)")
    comp.add_argument("--resolution", choices=RESOLUTIONS, help="Resolution (default: 1K; with a mask: matches the source). 8K only nano-banana-3")
    comp.add_argument("--format", choices=FORMATS, help="Output format (default: from the output file extension). webp only nano-banana-3")
    comp.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")
    comp.add_argument("--strict-format", action="store_true", help="Fail instead of changing extension on magic-byte mismatch")

    for sub in (gen, edit, comp):
        sub.add_argument("--background", default="auto", choices=BACKGROUNDS, help="Background, only nano-banana-3 (transparent = PNG/WebP with alpha)")
        sub.add_argument("--video", help="Reference video, only nano-banana-3: public YouTube link, file URL or local MP4/MOV/WebM (max 100 MB, 10 min)")
    for sub in (edit, comp):
        group = sub.add_mutually_exclusive_group()
        group.add_argument("--mask", help="PNG mask, only nano-banana-3: white = change, black = keep; same size as the first image")
        group.add_argument("--mask-box", action="append", dest="mask_boxes", metavar="X1,Y1,X2,Y2", help="Area to change, pixels or 0-1 fractions; repeatable. The script builds the mask")

    # layers subcommand
    lay = subparsers.add_parser("layers", help="Split image into background + transparent layers (Nano Banana 3)")
    lay.add_argument("input", help="Input image (PNG/JPEG)")
    lay.add_argument("output", help="Output directory")
    lay.add_argument("--num-layers", default="auto", choices=["auto", "3", "4", "5", "6"], help="Total layers including background (default: auto). Billed per layer")
    lay.add_argument("--layer", action="append", dest="layers", help="Layer description, 3-6 times; the first one is the background")
    lay.add_argument("--prompt", help="Which elements to separate")
    lay.add_argument("--ratio", choices=ASPECT_RATIOS, help="Aspect ratio (default: matches the source)")
    lay.add_argument("--resolution", choices=RESOLUTIONS, help="Resolution (default: matches the source, up to 4K)")
    lay.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")

    # segment subcommand
    seg = subparsers.add_parser("segment", help="Cut out objects as transparent PNGs (Nano Banana 3)")
    seg.add_argument("input", help="Input image (PNG/JPEG)")
    seg.add_argument("output", help="Output directory")
    seg.add_argument("--object", action="append", dest="objects", help="Object to cut out, 1-6 times. Billed per object")
    seg.add_argument("--marked", help="Copy of the image with the object marked by a red box or circle")
    seg.add_argument("--placement", default="original", choices=PLACEMENTS, help="original = faithful, same position; centered = cropped and redrawn")
    seg.add_argument("--prompt", help="Additional cutout instructions")
    seg.add_argument("--resolution", choices=RESOLUTIONS, help="Resolution (default: matches the source, up to 4K)")
    seg.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")

    # upscale subcommand
    ups = subparsers.add_parser("upscale", help="Upscale image to 2K/4K/8K (Nano Banana 3)")
    ups.add_argument("input", help="Input image (PNG/JPEG)")
    ups.add_argument("output", help="Output file path")
    ups.add_argument("--resolution", default="2K", choices=["2K", "4K", "8K"], help="Target resolution (default: 2K)")
    ups.add_argument("--format", choices=FORMATS, help="Output format (default: from the output file extension)")
    ups.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")
    ups.add_argument("--strict-format", action="store_true", help="Fail instead of changing extension on magic-byte mismatch")

    # remove-bg subcommand
    rmbg = subparsers.add_parser("remove-bg", help="Remove background from image")
    rmbg.add_argument("input", help="Input image path")
    rmbg.add_argument("output", help="Output file path (PNG with transparent background)")
    rmbg.add_argument("--task-file", help="Atomic recovery-state JSON written before polling")
    rmbg.add_argument("--strict-format", action="store_true", help="Fail on non-PNG response")

    # recover existing task — no createTask and therefore no second charge
    rec = subparsers.add_parser("recover", help="Recover image result after interrupted polling")
    rec.add_argument("task_id", nargs="?", help="Task ID (optional with --task-file)")
    rec.add_argument("output", nargs="?", help="Output path (optional with --task-file)")
    rec.add_argument("--task-file", help="Recovery-state JSON from generate/edit/compose/remove-bg")
    rec.add_argument("--strict-format", action="store_true", help="Fail on magic-byte/extension mismatch")

    args = parser.parse_args()

    if args.mode == "recover":
        recover_image(args.task_id, args.output, args.task_file, args.strict_format)
        return

    if args.mode != "generate" and not IMGBB_API_KEY:
        raise Exception("IMGBB_API_KEY not configured in .env (required for every mode with an input image)")

    if args.mode in ("layers", "segment", "upscale"):
        run_special_mode(args)
        return

    if args.mode == "remove-bg":
        if not os.path.exists(args.input):
            raise Exception(f"Image not found: {args.input}")

        print(f"Removing background from: {args.input}")
        image_url = upload_to_imgbb(args.input)

        print(f"Creating remove-bg task...")
        task_id = create_remove_bg_task(image_url)
        print(f"  Task ID: {task_id}")
        task_state = {
            "schema": 1, "kind": "image", "mode": "remove-bg",
            "task_id": task_id, "output": str(Path(args.output).resolve()),
            "strict_format": args.strict_format, "state": "created",
            "created_at": int(time.time()),
        }
        write_task_file(args.task_file, task_state)

        print(f"Polling for result...")
        result = poll_task(task_id)

        if "resultUrls" not in result or not result["resultUrls"]:
            raise Exception(f"No result URLs in response: {result}")

        print(f"Downloading image...")
        actual_output = download_image(result["resultUrls"][0], args.output, args.strict_format)
        task_state.update({"state": "downloaded", "actual_output": str(Path(actual_output).resolve())})
        write_task_file(args.task_file, task_state)
        print(f"Done! Saved to: {actual_output}")
        return

    # generate / edit / compose
    prompt = args.prompt if args.mode == "generate" else args.instruction
    images = {"generate": [], "edit": [getattr(args, "image", None)], "compose": getattr(args, "images", None)}[args.mode]
    for path in images:
        if not os.path.exists(path):
            raise Exception(f"Image not found: {path}")

    mask = getattr(args, "mask", None)
    mask_boxes = getattr(args, "mask_boxes", None)
    has_mask = bool(mask or mask_boxes)
    ratio = args.ratio or ("auto" if has_mask else "1:1")
    resolution = args.resolution or "1K"
    validate_options(args.model, ratio, resolution, args.background, args.video, has_mask, len(images))
    fmt = resolve_format(args.format, args.output, args.model, args.background)
    if args.video:
        check_video(args.video)

    boxes = []
    if has_mask:
        size = check_source(images[0])
        resolution = args.resolution or matching_resolution(size, "8K")
        if mask:
            if not os.path.exists(mask) or detect_image_format(Path(mask).read_bytes()[:12]) != "png":
                raise Exception(f"--mask musi być istniejącym plikiem PNG: {mask}")
            if read_image_size(mask) != size:
                raise Exception(f"Maska musi mieć wymiary pierwszego obrazu: {size[0]}x{size[1]}")
        boxes = [parse_mask_box(text, size) for text in mask_boxes or []]

    image_urls = [upload_to_imgbb(path) for path in images]
    extra = {}
    if args.background != "auto":
        extra["background"] = args.background
    if args.video:
        if args.video.startswith(("http://", "https://")):
            extra["video_url"] = args.video
        else:
            from kie_video import upload_to_kie
            extra["video_url"] = upload_to_kie(args.video)
    if mask:
        extra["mask_url"] = upload_to_imgbb(mask)
    elif boxes:
        with tempfile.TemporaryDirectory() as tmp:
            mask_path = str(Path(tmp) / "mask.png")
            write_mask_png(mask_path, size, boxes)
            extra["mask_url"] = upload_to_imgbb(mask_path)

    run_generation(
        prompt, args.output, image_urls, ratio, resolution,
        fmt, args.model, args.task_file, args.strict_format, extra
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
