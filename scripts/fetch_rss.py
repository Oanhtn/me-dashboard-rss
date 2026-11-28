#!/usr/bin/env python3
"""Tải tin RSS theo config/rss.json rồi ghi tin.json.

Chỉ tải lại khi đã đủ `interval_minutes` kể từ lần trước, trừ khi đặt FORCE=1.
Nguồn lỗi thì giữ lại tiêu đề cũ của nguồn đó và ghi thông báo lỗi.
Chỉ dùng thư viện chuẩn Python.
"""
import datetime as dt
import email.utils
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "rss.json"
OUT = ROOT / "tin.json"
UA = "Mozilla/5.0 (compatible; ME-Dashboard-RSS/1.0)"


def fetch_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _local(tag):
    return tag.split("}")[-1]


def _text(el, names):
    for child in el:
        if _local(child.tag) in names and child.text and child.text.strip():
            return child.text.strip()
    return ""


def _link(el):
    for child in el:
        if _local(child.tag) == "link":
            if child.get("href"):
                return child.get("href").strip()
            if child.text and child.text.strip():
                return child.text.strip()
    return ""


def _when(el):
    raw = _text(el, ("pubDate", "published", "updated"))
    if not raw:
        return ""
    try:
        return email.utils.parsedate_to_datetime(raw).astimezone(dt.timezone.utc).isoformat(timespec="minutes")
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(dt.timezone.utc).isoformat(timespec="minutes")
    except ValueError:
        return raw


def parse_feed(xml_bytes, limit):
    """Trả về tối đa `limit` tiêu đề (RSS 2.0 và Atom), bỏ trùng và bỏ mục không có tiêu đề."""
    root = ET.fromstring(xml_bytes)
    items, seen = [], set()
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        title = " ".join(_text(el, ("title",)).split())
        if not title or title in seen:
            continue
        seen.add(title)
        items.append({"title": title, "link": _link(el), "published": _when(el)})
        if len(items) >= limit:
            break
    return items


def is_due(prev, interval_min, now):
    if not prev:
        return True
    try:
        last = dt.datetime.fromisoformat(prev["generated_at"])
    except (KeyError, TypeError, ValueError):
        return True
    return now - last >= dt.timedelta(minutes=interval_min)


def build(cfg, prev, fetch, now):
    limit = max(int(cfg.get("items_domestic", 5)), int(cfg.get("items_intl", 3)))
    old = {s["id"]: s for s in (prev or {}).get("sources", []) if "id" in s}
    sources = []
    for s in cfg.get("sources", []):
        if not s.get("enabled", True):
            continue
        base = {"id": s["id"], "name": s["name"], "scope": s["scope"]}
        try:
            items = parse_feed(fetch(s["url"]), limit)
            if not items:
                raise ValueError("feed không có tiêu đề")
            sources.append({**base, "items": items, "error": None})
        except Exception as exc:  # giữ tin cũ, ghi lỗi để app hiển thị
            sources.append({**base, "items": old.get(s["id"], {}).get("items", []), "error": str(exc)[:200]})
    return {"generated_at": now.isoformat(timespec="seconds"), "sources": sources}


def main(fetch=fetch_bytes, now=None, config_path=None, out_path=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    config_path = Path(config_path or CONFIG)
    out_path = Path(out_path or OUT)
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    prev = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else None
    if os.environ.get("FORCE") != "1" and not is_due(prev, int(cfg.get("interval_minutes", 30)), now):
        print("Chưa đến lịch cập nhật, bỏ qua.")
        return 0
    data = build(cfg, prev, fetch, now)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = sum(1 for s in data["sources"] if not s["error"])
    print(f"Đã ghi {out_path.name}: {ok}/{len(data['sources'])} nguồn tải thành công.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
