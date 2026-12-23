"""Download the final SalesAgent Hindi voice: Priyamvada (female, Piper).

The 61 MB voice file is gitignored, so a fresh clone has no voice.
Run this once (kisi bhi directory se chalega):

    python download_voice.py

It fetches the ready Piper model from rhasspy/piper-voices and saves it
as voices/hi_IN.onnx (+ .json), which is exactly where brain.py looks.
No training is involved.

Safety (audit fix):
  - Absolute paths (__file__ based) — CWD par nirbhar nahi.
  - Download pehle .part temp file me, size verify, phir atomic rename.
  - Aadhi/corrupt file "already present" nahi mani jati — dobara download.
  - Har network read par timeout, atka download hamesha latka nahi rahega.
"""
import json
import logging
import os
import urllib.request

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("download_voice")

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium"
)
# dest -> (url, minimum sahi size bytes). Asli onnx ~63.5 MB, json ~5 KB.
FILES = {
    os.path.join(_BASE_DIR, "voices", "hi_IN.onnx"): (BASE + ".onnx", 50_000_000),
    os.path.join(_BASE_DIR, "voices", "hi_IN.onnx.json"): (BASE + ".onnx.json", 1_000),
}
TIMEOUT_S = 60  # per-read timeout; badi file slow net par bhi aa sakti hai


def _is_valid(dest: str, min_size: int) -> bool:
    """File poori aur sahi hai? Aadhi download ready nahi mani jayegi."""
    try:
        if os.path.getsize(dest) < min_size:
            return False
    except OSError:
        return False
    if dest.endswith(".json"):
        try:
            with open(dest, "rb") as f:
                json.load(f)
        except (OSError, ValueError):
            return False
    return True


def _download(url: str, dest: str, min_size: int) -> None:
    """Temp file me download -> size verify -> atomic rename."""
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "salesagent-voice/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, \
                open(tmp, "wb") as out:
            expected = resp.headers.get("Content-Length")
            written = 0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                written += len(chunk)
            out.flush()
            os.fsync(out.fileno())
        if expected is not None and written != int(expected):
            raise IOError(
                f"aadhi download: {written} bytes aaye, {expected} chahiye the")
        if not _is_valid(tmp, min_size):
            raise IOError(f"download hui file sahi nahi lagi ({written} bytes)")
        os.replace(tmp, dest)  # atomic: aadhi file kabhi asli jagah nahi jayegi
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main() -> None:
    for dest, (url, min_size) in FILES.items():
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if _is_valid(dest, min_size):
            log.info("already present (verified): %s (%d bytes)",
                     dest, os.path.getsize(dest))
            continue
        if os.path.exists(dest):
            log.warning("purani file aadhi/corrupt hai, dobara download: %s", dest)
        log.info("downloading %s ...", dest)
        _download(url, dest, min_size)
        log.info("done: %s (%d bytes)", dest, os.path.getsize(dest))
    log.info("Priyamvada (female) voice ready. Start the agent normally.")


if __name__ == "__main__":
    main()
