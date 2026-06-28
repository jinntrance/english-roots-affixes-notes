#!/usr/bin/env python3
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REFINED = ROOT / "refined_pages"
OCR = ROOT / "pages"
OUT = ROOT / "book"
OUT_PAGES = OUT / "pages"


def page_num(path: Path) -> int:
    return int(path.stem)


def clean_cell(text: str) -> str:
    text = text.strip()
    text = text.replace("<-", "←")
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_table(md: str) -> str:
    lines = md.strip().splitlines()
    out = []
    table_width = None
    for line in lines:
        if not line.strip().startswith("|"):
            table_width = None
            out.append(line.rstrip())
            continue
        cells = [clean_cell(cell) for cell in line.strip().strip("|").split("|")]
        if set(line.replace("|", "").replace("-", "").replace(" ", "")) == set():
            width = table_width or max(len(cells), 1)
            out.append("| " + " | ".join(["---"] * width) + " |")
            continue
        if cells[:5] == ["词根/词缀", "含义", "来源/说明", "例词", "备注"]:
            cells = ["词根/词缀", "含义", "来源/说明", "例词", "备注"]
        table_width = len(cells)
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out).strip() + "\n"


def refined_status(page_files: list[Path]) -> tuple[str, str]:
    refined_nums = []
    pending_nums = []
    for page in page_files:
        n = page_num(page)
        refined = REFINED / page.name
        if refined.exists() and refined.read_text(encoding="utf-8").strip():
            refined_nums.append(n)
        else:
            pending_nums.append(n)
    return summarize_nums(refined_nums), summarize_nums(pending_nums)


def summarize_nums(nums: list[int]) -> str:
    if not nums:
        return "无"
    ranges = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
            continue
        ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
        start = prev = n
    ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
    return "、".join(ranges)


def format_ocr_page(path: Path) -> str:
    n = page_num(path)
    raw = path.read_text(encoding="utf-8")
    body = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("# ") or s.startswith("来源图片") or s.lower() in {"date.", "date", "page.", "page"}:
            continue
        s = s.replace("&", " ← ")
        s = s.replace("=", " = ")
        s = re.sub(r"\s+", " ", s)
        body.append(f"- {s}")
    return (
        f"## 第 {n} 页\n\n"
        "> 状态：待进一步人工校对。当前内容根据本地 OCR 清理排版，建议对照原图复核。\n\n"
        + "\n".join(body)
        + "\n"
    )


def main() -> None:
    OUT_PAGES.mkdir(parents=True, exist_ok=True)
    page_files = sorted(OCR.glob("*.md"), key=page_num)
    refined_summary, pending_summary = refined_status(page_files)
    combined = [
        "# 手写英语词根词缀：精修整理版",
        "",
        f"这份文本由手写图片二次整理而来。已完成精修和表格化页面：{refined_summary}。",
        "",
        "## 校对状态",
        "",
        f"- 已精修：{refined_summary}",
        f"- 待校对：{pending_summary}",
        "",
    ]
    for page in page_files:
        n = page_num(page)
        refined = REFINED / page.name
        if refined.exists() and refined.read_text(encoding="utf-8").strip():
            text = normalize_table(refined.read_text(encoding="utf-8"))
        else:
            text = format_ocr_page(page)
        image_matches = sorted((ROOT / "images").glob(f"page-{n:03d}.*"))
        if image_matches:
            image_rel = Path("..") / "images" / image_matches[0].name
            text = text.rstrip() + f"\n\n来源图片：[{image_matches[0].name}]({image_rel})\n"
        (OUT_PAGES / page.name).write_text(text, encoding="utf-8")
        combined.append(text.rstrip())
        combined.append("")
    (OUT / "手写英语词根词缀-精修整理版.md").write_text("\n".join(combined).rstrip() + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "# 手写英语词根词缀：精修整理版\n\n"
        "本目录用于导入 IMA copilot。\n\n"
        "- `手写英语词根词缀-精修整理版.md`：合并后的主文件。\n"
        "- `pages/`：逐页版本。\n"
        "- `../images/`：原始图片，可用于校对。\n\n"
        f"校对状态：已精修 {refined_summary}；待校对 {pending_summary}。\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
