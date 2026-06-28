#!/usr/bin/env python3
import base64
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def page_number(path: Path) -> int:
    stem = path.stem
    if stem == "手写英语词根词缀":
        return 1
    match = re.search(r"(\d+)$", stem)
    return int(match.group(1)) if match else 9999


def transcribe(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    prompt = (
        "请把这张手写英语词根词缀笔记逐行整理成 Markdown 文字版。"
        "要求：尽量忠实转写；保留英文词根/词缀、中文释义、例词和箭头关系；"
        "看不清的地方用 [?] 标记，不要编造；只输出本页内容，不要解释。"
    )
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": data}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))
    parts = result["candidates"][0]["content"]["parts"]
    return "\n".join(part.get("text", "") for part in parts).strip()


def main() -> int:
    if not API_KEY:
        print("GEMINI_API_KEY is not set", file=sys.stderr)
        return 2
    if len(sys.argv) < 3:
        print("Usage: gemini_transcribe.py <output-dir> <image>...", file=sys.stderr)
        return 2

    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    images = sorted((Path(p) for p in sys.argv[2:]), key=lambda p: (page_number(p), p.name))

    for image in images:
        page = page_number(image)
        out = out_dir / f"{page:03d}.md"
        if out.exists() and out.read_text(encoding="utf-8").strip():
            print(f"skip page {page}")
            continue
        for attempt in range(4):
            try:
                text = transcribe(image)
                out.write_text(
                    f"# 第 {page} 页\n\n来源图片：{image.name}\n\n{text}\n",
                    encoding="utf-8",
                )
                print(f"wrote page {page}")
                break
            except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError) as exc:
                if attempt == 3:
                    print(f"failed page {page}: {exc}", file=sys.stderr)
                    return 1
                if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                    time.sleep([60, 120, 240][attempt])
                else:
                    time.sleep(2 ** attempt)
        time.sleep(float(os.environ.get("GEMINI_PAGE_DELAY", "6")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
