#!/usr/bin/env python
"""Supplement v4: thin classes + male V + Chinese logos (monkeypatch queries only)."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_samples as C

LIVE_EXTRA = [
    "虚拟男V", "男团 虚拟主播", "女皮男V", "少年音 虚拟主播",
    "深夜电台 虚拟主播", "陪伴 虚拟主播", "治愈 虚拟主播", "哄睡 虚拟主播",
    "虚拟主播 唱歌 直播", "虚拟歌势 直播", "虚拟主播 游戏 直播",
    "虚拟主播 联机", "虚拟主播 杂谈 回", "虚拟主播 电台",
    "虚拟主播 歌回 直播", "虚拟男主播 唱歌", "虚拟主播 恐怖游戏",
]
CLIP_EXTRA = [
    "男V 切片", "虚拟男主播 切片", "虚拟主播 名场面 合集",
    "VUP 高能 合集", "虚拟主播 盘点", "虚拟主播 经典场面",
    "虚拟主播 合集 封面", "男团 虚拟主播 切片",
]
SONG_EXTRA = ["男V 翻唱", "虚拟男主播 唱歌", "虚拟男团 翻唱", "少年音 翻唱"]
LOGO_EXTRA = [
    "虚拟主播 中文 标准字 PNG", "VUP 名字 透明 PNG",
    "虚拟主播 国风 字标", "虚拟主播 电竞 字标",
    "中文 VTuber logo 透明", "B站 VUP 名字设计 PNG",
]

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", type=int, default=0)
    ap.add_argument("--clip", type=int, default=0)
    ap.add_argument("--song", type=int, default=0)
    ap.add_argument("--logo", type=int, default=0)
    a = ap.parse_args()
    C.LIVE_QUERIES = list(C.LIVE_QUERIES) + [q for q in LIVE_EXTRA if q not in C.LIVE_QUERIES]
    C.BILI_QUERIES["clip-cover"] = list(C.BILI_QUERIES["clip-cover"]) + [q for q in CLIP_EXTRA if q not in C.BILI_QUERIES["clip-cover"]]
    C.BILI_QUERIES["song-cover"] = list(C.BILI_QUERIES["song-cover"]) + [q for q in SONG_EXTRA if q not in C.BILI_QUERIES["song-cover"]]
    C.LOGO_QUERIES = list(C.LOGO_QUERIES) + [q for q in LOGO_EXTRA if q not in C.LOGO_QUERIES]
    items = C.load_manifest()
    s = C.session()
    C.bili_anon_cookies(s)
    if a.live and C.category_count(items, "live-cover") < a.live:
        C.collect_live(s, items, a.live)
    if a.clip and C.category_count(items, "clip-cover") < a.clip:
        C.collect_video_categories(s, items, a.clip, ("clip-cover",))
    if a.song and C.category_count(items, "song-cover") < a.song:
        C.collect_video_categories(s, items, a.song, ("song-cover",))
    if a.logo and C.category_count(items, "name-logo") < a.logo:
        C.collect_foriio_logos(s, items, a.logo)
        C.collect_moegirl_logos(s, items, a.logo)
        C.collect_bili_logos(s, items, a.logo)
        C.collect_logos(s, items, a.logo)
    print("final:", {k: C.category_count(items, k) for k in ("live-cover", "clip-cover", "song-cover", "weekly-schedule", "name-logo")})

if __name__ == "__main__":
    main()
