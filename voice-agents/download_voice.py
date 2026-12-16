"""Download the final SalesAgent Hindi voice: Priyamvada (female, Piper).

The 61 MB voice file is gitignored, so a fresh clone has no voice.
Run this once from the voice-agents/ folder:

    python download_voice.py

It fetches the ready Piper model from rhasspy/piper-voices and saves it
as voices/hi_IN.onnx (+ .json), which is exactly where brain.py looks.
No training is involved.
"""
import os
import urllib.request

BASE = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium"
)
FILES = {
    "voices/hi_IN.onnx": BASE + ".onnx",
    "voices/hi_IN.onnx.json": BASE + ".onnx.json",
}


def main() -> None:
    os.makedirs("voices", exist_ok=True)
    for dest, url in FILES.items():
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            print(f"already present: {dest} ({os.path.getsize(dest)} bytes)")
            continue
        print(f"downloading {dest} ...")
        urllib.request.urlretrieve(url, dest)
        print(f"done: {dest} ({os.path.getsize(dest)} bytes)")
    print("Priyamvada (female) voice ready. Start the agent normally.")


if __name__ == "__main__":
    main()
