# app/core/utils/caption_search.py
from __future__ import annotations

from datetime import datetime
from typing import Optional


def build_caption_search_text(caption: str, captured_at: Optional[datetime]) -> str:
    """
    English:
    Build a search-only text for caption lexical match + caption embeddings.

    Design goals:
    - DO NOT pollute UI caption.
    - Include captured_at in multiple formats so both:
        (1) lexical match (digits/date patterns)
        (2) embedding match (semantics)
      can benefit from it.

    Output example:
      <caption>
      [CAPTURED_AT] 2004-01-02 03:04:05
      [CAPTURED_DATE] 2004-01-02
      [YEAR] 2004
      [YEAR_CN] 2004年
      [YM] 2004-01
      [YMD_CN] 2004年01月02日
    """
    cap = (caption or "").strip()
    lines = []
    if cap:
        lines.append(cap)

    if captured_at is None:
        return "\n".join(lines).strip()

    # Use local/naive datetime as stored (no tz).
    dt = captured_at

    y = dt.year
    m = dt.month
    d = dt.day

    ymd = f"{y:04d}-{m:02d}-{d:02d}"
    ymd_cn = f"{y:04d}年{m:02d}月{d:02d}日"
    ym = f"{y:04d}-{m:02d}"

    # Include time if it exists (most EXIF provides HH:MM:SS)
    # If dt has no time meaningfully, it will still format, but that's OK.
    full = dt.strftime("%Y-%m-%d %H:%M:%S")

    lines.append(f"[CAPTURED_AT] {full}")
    lines.append(f"[CAPTURED_DATE] {ymd}")
    lines.append(f"[YEAR] {y:04d}")
    lines.append(f"[YEAR_CN] {y:04d}年")
    lines.append(f"[YM] {ym}")
    lines.append(f"[YMD_CN] {ymd_cn}")

    return "\n".join(lines).strip()
