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
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
PAGE_DELAY = float(os.environ.get("GEMINI_PAGE_DELAY", "12"))


def page_number(path: Path) -> int:
    match = re.search(r"page-(\d+)", path.stem)
    return int(match.group(1)) if match else 9999


def call_gemini(image_path: Path, current_text: str) -> str:
    mime = mimetypes.guess_type(image_path.name)[0] or "image/png"
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = f"""
你正在精修一份「手写英语词根词缀」笔记。请仔细阅读图片，并参考已有 OCR 文本，输出本页的 Markdown 精修版。

要求：
1. 必须以图片为准，不要照抄错误 OCR。
2. 不确定的字母或中文用 `[?]` 标记，不要编造。
3. 尽量还原笔记中的词根/词缀、含义、来源词、例词、中文注释。
4. 格式统一为：

## 第 N 页

| 词根/词缀 | 含义 | 来源/说明 | 例词 | 备注 |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

5. 如果本页有零散补充内容，表格后用 `补充：` 列出。
6. 只输出本页 Markdown，不要输出解释。

已有 OCR 文本如下，仅供参考：
```text
{current_text[:6000]}
```
"""
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": image_b64}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.05},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))
    return "\n".join(part.get("text", "") for part in result["candidates"][0]["content"]["parts"]).strip()


def main() -> int:
    if not API_KEY:
        print("GEMINI_API_KEY is not set", file=sys.stderr)
        return 2
    if len(sys.argv) != 5:
        print("Usage: refine_transcribe.py <images-dir> <ocr-pages-dir> <output-dir> <start-end|all>", file=sys.stderr)
        return 2

    images_dir = Path(sys.argv[1])
    ocr_dir = Path(sys.argv[2])
    out_dir = Path(sys.argv[3])
    selector = sys.argv[4]
    out_dir.mkdir(parents=True, exist_ok=True)

    images = sorted(images_dir.glob("page-*.*"), key=page_number)
    if selector != "all":
        start, end = map(int, selector.split("-", 1))
        images = [p for p in images if start <= page_number(p) <= end]

    for image in images:
        page = page_number(image)
        out = out_dir / f"{page:03d}.md"
        if out.exists() and out.read_text(encoding="utf-8").strip():
            print(f"skip {page}", flush=True)
            continue

        current_file = ocr_dir / f"{page:03d}.md"
        current_text = current_file.read_text(encoding="utf-8") if current_file.exists() else ""
        for attempt in range(6):
            try:
                refined = call_gemini(image, current_text)
                if not refined.startswith("## 第"):
                    refined = f"## 第 {page} 页\n\n{refined}"
                out.write_text(refined.rstrip() + "\n", encoding="utf-8")
                print(f"wrote {page}", flush=True)
                break
            except urllib.error.HTTPError as exc:
                wait = [90, 180, 300, 600, 900, 1200][attempt] if exc.code == 429 else [5, 10, 20, 40, 80, 160][attempt]
                print(f"retry {page} after HTTP {exc.code}, wait {wait}s", file=sys.stderr, flush=True)
                if attempt == 5:
                    return 1
                time.sleep(wait)
            except Exception as exc:
                wait = [5, 10, 20, 40, 80, 160][attempt]
                print(f"retry {page} after {exc!r}, wait {wait}s", file=sys.stderr, flush=True)
                if attempt == 5:
                    return 1
                time.sleep(wait)
        time.sleep(PAGE_DELAY)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
