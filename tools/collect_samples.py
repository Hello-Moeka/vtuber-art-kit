#!/usr/bin/env python
"""Collect and catalog public VTuber visual references.

The collector uses public search surfaces only. It rate-limits requests,
preserves source URLs, deduplicates results, and verifies transparent alpha
channels for logo samples.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import math
import random
import re
import shutil
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import parse_qs, quote, unquote, urlparse

import requests
from PIL import Image, ImageChops, ImageOps


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
RAW = SAMPLES / "raw"
PREVIEWS = SAMPLES / "previews"
MANIFEST = SAMPLES / "manifest.json"
CATALOG = SAMPLES / "筛选页.html"
SEARCH_PROGRESS = SAMPLES / "search_progress.json"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

CATEGORY_META = {
    "live-cover": {
        "label": "直播封面",
        "target": "4:3",
        "min_width": 480,
        "min_height": 360,
    },
    "clip-cover": {
        "label": "切片封面",
        "target": "4:3",
        "min_width": 480,
        "min_height": 360,
    },
    "song-cover": {
        "label": "歌切封面",
        "target": "4:3",
        "min_width": 480,
        "min_height": 360,
    },
    "weekly-schedule": {
        "label": "周表日程表",
        "target": "4:3 / 16:9",
        "min_width": 480,
        "min_height": 360,
    },
    "name-logo": {
        "label": "名字 LOGO",
        "target": "透明 PNG",
        "min_width": 120,
        "min_height": 40,
    },
}

BILI_QUERIES = {
    "clip-cover": [
        "虚拟主播 切片",
        "VUP 切片",
        "虚拟主播 烤肉",
        "虚拟主播 名场面",
        "VUP 爆笑 切片",
        "虚拟主播 高能 切片",
        "虚拟主播 录播 切片",
        "虚拟主播 杂谈 切片",
        "虚拟主播 游戏 切片",
        "虚拟主播 联动 切片",
        "Vtuber 切片",
        "虚拟主播 直播回",
        "虚拟主播 搞笑",
        "VUP 整活",
        "虚拟主播 翻车",
        "虚拟主播 破防",
        "虚拟主播 切片 封面",
        "VUP 切片 封面",
        "虚拟主播 切片 标题",
        "虚拟主播 名场面 封面",
        "VUP 名场面 封面",
        "虚拟主播 梗 切片",
        "虚拟主播 直播事故 切片",
        "虚拟主播 反差 切片",
    ],
    "song-cover": [
        "虚拟主播 歌切",
        "VUP 歌切",
        "虚拟主播 翻唱",
        "虚拟主播 歌回",
        "VUP 翻唱",
        "虚拟主播 纯享 歌",
        "虚拟主播 唱歌",
        "Vtuber 翻唱",
        "虚拟主播 Cover",
        "虚拟主播 日语歌",
        "虚拟主播 中文歌",
        "虚拟主播 国风翻唱",
        "虚拟主播 粤语歌",
        "虚拟主播 英文歌",
        "虚拟主播 古风翻唱",
        "虚拟主播 歌回 切片",
        "虚拟主播 歌切 封面",
        "VUP 歌切 封面",
        "虚拟主播 翻唱 标题",
        "虚拟主播 音乐 封面",
        "虚拟主播 播客 歌切",
        "虚拟主播 日文歌 翻唱",
        "虚拟主播 英文歌 翻唱",
        "虚拟主播 国风歌 翻唱",
    ],
    "weekly-schedule": [
        "虚拟主播 周表",
        "VUP 周表",
        "虚拟主播 日程表",
        "VUP 日程表",
        "虚拟主播 直播预告",
        "虚拟主播 每周日程",
        "直播周表",
        "直播日程表",
        "VTuber 周表",
        "VTuber 日程表",
        "虚拟主播 排期",
        "VUP 排期",
        "虚拟主播 一周安排",
        "虚拟主播 周表 模板",
        "直播排期 模板",
        "虚拟主播 Schedule",
        "主播周表",
        "主播日程表",
        "VUP周表",
        "VUP日程",
        "虚拟主播本周日程",
        "虚拟主播下周日程",
        "虚拟主播直播安排",
        "本周直播日程",
        "下周直播日程",
        "直播排班表",
        "周表排版",
        "周表设计",
        "日程表设计",
        "九宫格 周表",
        "九宫格 日程",
        "虚拟主播 歌回 周表",
        "虚拟主播 杂谈 周表",
        "虚拟主播 联动 周表",
        "歌势 周表",
        "歌势 日程表",
        "VUP 本周安排",
        "VTuber 本周安排",
        "虚拟主播 直播日程 模板",
        "直播周表 模板",
        "虚拟主播 一周直播",
        "VUP 动态 周表",
    ],
}

LIVE_QUERIES = [
    "虚拟主播",
    "虚拟UP主",
    "VUP",
    "VTuber",
    "虚拟歌势",
    "虚拟游戏",
    "虚拟杂谈",
    "虚拟男主播",
    "虚拟女主播",
    "虚拟偶像",
    "虚拟国风",
    "虚拟赛博",
    "虚拟联动",
    "虚拟歌回",
    "直播封面 虚拟",
    "二次元直播",
    "虚拟主播 歌回",
    "虚拟主播 杂谈",
    "虚拟主播 游戏",
    "虚拟主播 新衣回",
    "虚拟主播 生日",
    "虚拟主播 纪念",
    "VUP 歌回",
    "VUP 游戏",
]

MHS_QUERIES = {
    "live-cover": [
        "虚拟主播封面",
        "虚拟主播直播封面",
        "VUP直播封面",
        "虚拟主播海报",
        "虚拟主播直播图",
        "虚拟主播封面定制",
        "虚拟主播活动海报",
        "虚拟主播歌回封面",
        "虚拟主播杂谈封面",
        "虚拟主播游戏封面",
        "虚拟主播新衣回封面",
        "虚拟主播生日封面",
        "虚拟主播联动封面",
        "虚拟主播国风封面",
        "Vup直播图",
        "虚拟主播视觉图",
    ],
    "clip-cover": [
        "虚拟主播切片封面",
        "VUP切片封面",
        "直播切片封面",
        "虚拟主播剪辑封面",
        "切片视频封面",
        "切片美工",
        "虚拟主播切片",
        "VUP切片",
        "烤肉封面",
        "虚拟主播名场面封面",
    ],
    "song-cover": [
        "虚拟主播歌切封面",
        "VUP歌切",
        "歌切视频封面",
        "翻唱封面 虚拟主播",
        "歌回封面",
        "虚拟主播音乐视频封面",
        "虚拟主播音乐封面",
        "Vup翻唱封面",
        "歌切美工",
        "虚拟主播单曲封面",
    ],
    "weekly-schedule": [
        "虚拟主播周表",
        "VUP周表",
        "主播周表",
        "虚拟主播日程表",
        "直播日程表",
        "周表模板",
        "直播排期",
        "虚拟主播一周日程",
        "Vup日程表",
        "主播日程表",
    ],
    "name-logo": [
        "虚拟主播logo",
        "虚拟主播 logo",
        "VUP logo",
        "VTuber logo",
        "虚拟主播字标",
        "虚拟主播标志",
        "虚拟主播标题logo",
        "名字logo 虚拟主播",
        "虚拟UP主logo",
        "虚拟主播个人标志",
        "Vup字标",
        "VTuber title logo",
    ],
}

LOGO_QUERIES = [
    "\"VUP\" logo png transparent",
    "虚拟主播 logo png 透明",
    "虚拟UP主 名字 logo png",
    "VTuber logo transparent png",
    "VTuber wordmark png",
    "Bilibili VUP logo",
    "虚拟主播 字标 logo",
    "二次元 主播 logo png",
    "anime streamer logo png",
    "VTuber name logo",
    "虚拟歌势 logo png",
    "虚拟男V logo png",
    "虚拟女V logo png",
    "Vtuber ロゴ png",
    "버튜버 로고 png",
    "VTuber logo design transparent",
    "VTuber title logo png",
    "VUP 字标 透明",
    "VTuber 标志 png",
    "虚拟主播 标题 logo",
    "VUP wordmark",
    "vtuber name typography png",
    "虚拟偶像 logo png",
    "VTuber mark png",
    "site:pixiv.net VTuber logo",
    "site:pixiv.net 虚拟主播 logo",
    "site:foriio.com VTuber logo",
    "site:foriio.com VUP logo",
    "site:mzh.moegirl.org.cn 虚拟UP主 Logo",
    "site:booth.pm VTuber logo png",
    "site:inthuang.tw VTuber logo",
    "B站 虚拟主播 字标 PNG",
    "VUP 名字 设计 透明",
]

WEB_WEEKLY_QUERIES = [
    'site:bilibili.com 虚拟主播 "周表"',
    'site:bilibili.com VUP "周表"',
    'site:bilibili.com "虚拟主播" "日程表"',
    'site:bilibili.com "虚拟主播" "直播预告"',
    'site:bilibili.com/opus "虚拟主播" "周表"',
    'site:bilibili.com/read "虚拟主播" "周表"',
    'site:space.bilibili.com "周表" "虚拟主播"',
    'site:mihuashi.com "虚拟主播" "周表"',
    'site:foriio.com VTuber "スケジュール"',
    'site:foriio.com Vtuber "週間スケジュール"',
    'site:booth.pm Vtuber "週間スケジュール"',
    'site:booth.pm VTuber "Weekly Schedule"',
    '"VTuber" "Weekly Schedule" Template',
    '"Vtuber" "stream schedule" template',
    '虚拟主播 "周表" "立绘"',
    '虚拟主播 "一周日程" 图片',
    'VUP "直播日程" 周表',
    '"VTuber" "配信スケジュール"',
    '"Vtuber" "週間スケジュール"',
]

BILI_LOGO_QUERIES = [
    "虚拟主播 logo",
    "VUP logo",
    "VTuber logo",
    "虚拟主播 字标",
    "虚拟主播 标志",
    "虚拟主播 个人标志",
    "B站 虚拟主播 logo 设计",
    "虚拟主播 标题设计",
    "Vup 字标",
    "虚拟主播 名字设计",
    "虚拟主播 LOGO 排版",
    "虚拟主播 文字logo",
    "虚拟主播 标准字",
    "VTuber 字标设计",
    "虚拟UP主 标题logo",
    "二次元 名字logo",
    "虚拟主播 名字logo 设计",
    "虚拟主播 动态logo",
    "Vup 动态logo",
    "VTuber logo 设计",
    "虚拟主播 个人logo",
    "虚拟主播 文字标志",
    "虚拟主播 英文logo",
    "虚拟主播 中文logo",
]

FORIIO_PROFILES = [
    ("ｺﾏﾁｬﾝ!", "komacham"),
    ("あやの紫苑", "ayanosion"),
    ("あずまうど", "azrnad"),
    ("カジデザイン", "kajidesign"),
    ("Miketones", "Miketones"),
    ("まお（MAO）", "mao0346"),
    ("夜月ちゃま", "YatukiChama"),
    ("ぽんた", "manuraage-ponta"),
]

FORIIO_COVER_PROFILES = [
    ("Ori", "ori-creator666"),
    ("メニモア", "kasuemege"),
    ("4kiLABO", "kizuki4ki"),
    ("宵月凛", "YoitsukiRin"),
    ("さっくぅ", "sakku-u-u"),
    ("あいは", "Sakakuri-a"),
    ("雪吹琥珀", "KohakuDesign"),
    ("なの", "11nan0-works"),
    ("HEART KAEDE", "HeartKaede"),
    ("ミナトデザイン", "minato-design-s"),
]

VIDEO_CONTEXT_RULES = [
    ("国风/幻想", r"国风|古风|汉服|仙|江湖|水墨|山海|春节|中秋|端午|花朝"),
    ("赛博/游戏", r"游戏|电竞|赛博|霓虹|像素|恐怖|MC|Minecraft|原神|星穹|崩坏|APEX|Valorant|英雄联盟|LOL"),
    ("梗/反应", r"切片|烤肉|名场面|爆笑|搞笑|高能|离谱|翻车|破防|整活|哈哈哈|笑死"),
    ("多人/联动", r"联动|合作|双人|多人|组合|女团|男团|对谈|连线"),
    ("纪念/活动", r"生日|周年|纪念|新衣|百日|万粉|出道|毕业|活动|比赛|节日"),
    ("音乐/歌回", r"歌切|翻唱|歌回|唱歌|纯享|Cover|cover|Music|音乐|歌势|弹唱"),
]

STYLE_HINT_RULES = [
    ("角色主视觉", r"封面|直播|主播|VUP|VTuber|虚拟|新衣|生日|歌回"),
    ("歌曲主视觉", r"歌切|翻唱|歌回|Cover|cover|纯享|歌势|弹唱"),
    ("切片钩子", r"切片|烤肉|名场面|爆笑|搞笑|高能|离谱|翻车|破防"),
    ("周表信息", r"周表|日程|排期|预告|安排|Schedule"),
]

SENSITIVE_TITLE_PATTERN = re.compile(
    r"擦边|下海|调教|阉|小玩具|胖次|震动|巨O|漏出|肉棒|R18|成人|簧|淫|骚|"
    r"鸡惩罚|喷泉|溢出来|第三视角|牛肉棒|发情|高潮|射精|舔|乳头|裸|脱衣|"
    r"性暗示|性骚扰|迷药|下药|骑乘|娇喘|音声老手|啊啊啊|训狗|玩弄|"
    r"果冻挑战|女室友|脚趾抽筋|顶住|忘关摄像头|看光|镜面反光|下面|"
    r"憋不住|穿那么少|牛乳|纸尿裤|本音.{0,4}扫|口技|全.{0,3}脸上|"
    r"身体近况|超美丽3D|NN露出|内裤|死库水|奶子|胸部|腿根",
    flags=re.I,
)

TUTORIAL_TITLE_PATTERN = re.compile(
    r"教程|教学|保姆级|零基础|怎么做|如何|方法|技巧|经验分享|"
    r"工具|软件|全流程|一键|自动|老师|课堂|课程|运营课|"
    r"剪辑教学|切片助手|全能模板|都能学会",
    flags=re.I,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ensure_dirs() -> None:
    for folder in [SAMPLES, RAW, PREVIEWS]:
        folder.mkdir(parents=True, exist_ok=True)
    for category in CATEGORY_META:
        (RAW / category).mkdir(parents=True, exist_ok=True)
        (PREVIEWS / category).mkdir(parents=True, exist_ok=True)


def clean_html(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(value))).strip()


def safe_name(value: str, limit: int = 84) -> str:
    value = re.sub(r"[\\/:*?\"<>|\r\n]+", "_", value)
    value = re.sub(r"\s+", "_", value).strip(" ._")
    return value[:limit] or "sample"


def stable_id(category: str, key: str) -> str:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    return f"{category}-{digest}"


def load_manifest() -> list[dict[str, Any]]:
    if not MANIFEST.exists():
        return []
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save_manifest(items: list[dict[str, Any]]) -> None:
    MANIFEST.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_progress() -> set[str]:
    if not SEARCH_PROGRESS.exists():
        return set()
    return set(json.loads(SEARCH_PROGRESS.read_text(encoding="utf-8")))


def save_progress(progress: set[str]) -> None:
    SEARCH_PROGRESS.write_text(
        json.dumps(sorted(progress), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept": "application/json,text/html,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Referer": "https://search.bilibili.com/",
        }
    )
    return s


def request_json(
    s: requests.Session,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    referer: str | None = None,
    timeout: int = 30,
    attempts: int = 4,
) -> dict[str, Any]:
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            headers = {"Referer": referer} if referer else None
            response = s.get(url, params=params, headers=headers, timeout=timeout)
            if response.status_code == 412:
                raise RuntimeError("HTTP 412 risk-control response")
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last = exc
            if attempt + 1 < attempts:
                time.sleep(2.0 * (attempt + 1) + random.random())
    raise RuntimeError(f"request failed after {attempts} attempts: {last}") from last


def fetch_bytes(
    s: requests.Session,
    url: str,
    *,
    referer: str | None = None,
    timeout: int = 30,
    attempts: int = 3,
) -> bytes:
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            response = s.get(url, headers={"Referer": referer} if referer else None, timeout=timeout)
            if response.status_code == 412:
                raise RuntimeError("HTTP 412 risk-control response")
            response.raise_for_status()
            if len(response.content) < 1024:
                raise RuntimeError("image response too small")
            return response.content
        except Exception as exc:
            last = exc
            if attempt + 1 < attempts:
                time.sleep(1.2 * (attempt + 1) + random.random())
    raise RuntimeError(f"image failed after {attempts} attempts: {last}") from last


def mihuashi_headers(signature: str, timestamp: str, referer: str) -> dict[str, str]:
    return {
        "Accept": "application/json, text/plain, */*",
        "M-S": signature,
        "M-T": timestamp,
        "Referer": referer,
        "User-Agent": UA,
        "Web-Version": "frontend",
    }


def search_mihuashi_stalls(
    s: requests.Session,
    keyword: str,
    page: int,
    signature: str,
    timestamp: str,
) -> list[dict[str, Any]]:
    last: Exception | None = None
    for attempt in range(4):
        try:
            response = s.get(
                "https://www.mihuashi.com/api/v1/stalls/search",
                params={"page": page, "q": keyword},
                headers=mihuashi_headers(
                    signature,
                    timestamp,
                    "https://www.mihuashi.com/search?q=" + quote(keyword) + "&tab=stall",
                ),
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                raise RuntimeError(payload["error"])
            return payload.get("stalls") or []
        except Exception as exc:
            last = exc
            if attempt + 1 < 4:
                time.sleep(1.5 * (attempt + 1) + random.random())
    raise RuntimeError(f"Mihuashi search failed after retries: {last}") from last


def bili_anon_cookies(s: requests.Session) -> None:
    try:
        payload = request_json(
            s,
            "https://api.bilibili.com/x/frontend/finger/spi",
            referer="https://www.bilibili.com/",
        )
        data = payload.get("data") or {}
        if data.get("b_3"):
            s.cookies.set("buvid3", data["b_3"], domain=".bilibili.com")
        if data.get("b_4"):
            s.cookies.set("buvid4", data["b_4"], domain=".bilibili.com")
        s.cookies.set("b_nut", str(int(time.time())), domain=".bilibili.com")
    except Exception as exc:
        print(f"[warn] anonymous Bilibili cookies failed: {exc}", file=sys.stderr)


def wbi_keys(s: requests.Session) -> tuple[str, str]:
    payload = request_json(
        s,
        "https://api.bilibili.com/x/web-interface/nav",
        referer="https://www.bilibili.com/",
    )
    wbi = ((payload.get("data") or {}).get("wbi_img") or {})
    image_url = wbi.get("img_url") or ""
    sub_url = wbi.get("sub_url") or ""
    if not image_url or not sub_url:
        raise RuntimeError("Bilibili nav did not return WBI keys")
    image_key = image_url.rsplit("/", 1)[-1].split(".", 1)[0]
    sub_key = sub_url.rsplit("/", 1)[-1].split(".", 1)[0]
    return image_key, sub_key


def sign_wbi(params: dict[str, Any], image_key: str, sub_key: str) -> dict[str, Any]:
    mixin = "".join((image_key + sub_key)[index] for index in MIXIN_KEY_ENC_TAB)[:32]
    signed = {key: re.sub(r"[!'()*]", "", str(value)) for key, value in params.items()}
    signed["wts"] = int(time.time())
    query = "&".join(
        f"{quote(str(key), safe='')}={quote(str(value), safe='')}"
        for key, value in sorted(signed.items())
    )
    signed["w_rid"] = hashlib.md5((query + mixin).encode("utf-8")).hexdigest()
    return signed


def search_all_videos(s: requests.Session, keyword: str) -> list[dict[str, Any]]:
    payload = request_json(
        s,
        "https://api.bilibili.com/x/web-interface/search/all/v2",
        params={"keyword": keyword},
        referer="https://search.bilibili.com/",
    )
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili search code {payload.get('code')}: {payload.get('message')}")
    output: list[dict[str, Any]] = []
    for group in ((payload.get("data") or {}).get("result") or []):
        if group.get("result_type") != "video":
            continue
        for item in group.get("data") or []:
            if item.get("bvid"):
                output.append(item)
    return output


def search_live(
    s: requests.Session,
    keyword: str,
    image_key: str,
    sub_key: str,
    page: int,
) -> list[dict[str, Any]]:
    params = {
        "search_type": "live",
        "keyword": keyword,
        "page": page,
        "page_size": 20,
        "order": "online",
    }
    signed = sign_wbi(params, image_key, sub_key)
    payload = request_json(
        s,
        "https://api.bilibili.com/x/web-interface/wbi/search/type",
        params=signed,
        referer="https://search.bilibili.com/",
    )
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili live search code {payload.get('code')}: {payload.get('message')}")
    result = ((payload.get("data") or {}).get("result") or {})
    rooms: list[dict[str, Any]] = []
    if isinstance(result, dict):
        for key in ("live_room", "live_user"):
            for item in result.get(key) or []:
                if item.get("roomid") or item.get("room_id"):
                    rooms.append(item)
    elif isinstance(result, list):
        rooms.extend(item for item in result if item.get("roomid") or item.get("room_id"))
    return rooms


def search_bili_videos_wbi(
    s: requests.Session,
    keyword: str,
    image_key: str,
    sub_key: str,
    page: int,
) -> list[dict[str, Any]]:
    params = {
        "search_type": "video",
        "keyword": keyword,
        "page": page,
        "page_size": 20,
        "order": "totalrank",
    }
    signed = sign_wbi(params, image_key, sub_key)
    payload = request_json(
        s,
        "https://api.bilibili.com/x/web-interface/wbi/search/type",
        params=signed,
        referer="https://search.bilibili.com/",
    )
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili video search code {payload.get('code')}: {payload.get('message')}")
    results = (payload.get("data") or {}).get("result") or []
    return [item for item in results if item.get("bvid")]


def normalize_image_url(value: str | None) -> str:
    if not value:
        return ""
    if value.startswith("//"):
        return "https:" + value
    if value.startswith("http://"):
        return "https://" + value[len("http://"):]
    return value


def image_from_bytes(content: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(content))
    image.load()
    return image


def dhash(image: Image.Image, size: int = 8) -> int:
    grayscale = ImageOps.grayscale(image)
    resized = grayscale.resize((size + 1, size), Image.Resampling.LANCZOS)
    bits = 0
    for row in range(size):
        for col in range(size):
            left = resized.getpixel((col, row))
            right = resized.getpixel((col + 1, row))
            bits = (bits << 1) | int(left > right)
    return bits


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def color_tags(image: Image.Image) -> list[str]:
    rgb = image.convert("RGB")
    small = rgb.resize((96, 96))
    pixels = list(small.getdata())
    brightness = sum(sum(pixel) / 3 for pixel in pixels) / len(pixels)
    saturation = sum(max(pixel) - min(pixel) for pixel in pixels) / len(pixels)
    red = sum(pixel[0] for pixel in pixels) / len(pixels)
    blue = sum(pixel[2] for pixel in pixels) / len(pixels)
    tags = []
    if brightness < 85:
        tags.append("暗色")
    elif brightness > 190:
        tags.append("明亮")
    if saturation > 95:
        tags.append("高饱和")
    elif saturation < 35:
        tags.append("低饱和")
    if red > blue * 1.16:
        tags.append("暖色")
    elif blue > red * 1.16:
        tags.append("冷色")
    return tags


def title_tags(title: str, category: str) -> list[str]:
    tags = []
    if category == "live-cover":
        tags.append("直播")
    for label, pattern in VIDEO_CONTEXT_RULES:
        if re.search(pattern, title, flags=re.I):
            tags.append(label)
    for label, pattern in STYLE_HINT_RULES:
        if re.search(pattern, title, flags=re.I):
            tags.append(label)
    return list(dict.fromkeys(tags))


def make_cover_preview(
    image: Image.Image,
    output: Path,
    ratio: tuple[int, int],
    target: tuple[int, int],
) -> None:
    canvas = ImageOps.fit(
        image.convert("RGB"),
        target,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    canvas.save(output, "JPEG", quality=88, optimize=True)


def checkerboard(width: int, height: int, cell: int = 24) -> Image.Image:
    board = Image.new("RGB", (width, height), "#f2f5f7")
    pixels = board.load()
    for y in range(height):
        for x in range(width):
            if ((x // cell) + (y // cell)) % 2:
                pixels[x, y] = (222, 228, 233)
    return board


def make_logo_preview(image: Image.Image, output: Path) -> None:
    rgba = image.convert("RGBA")
    rgba.thumbnail((760, 360), Image.Resampling.LANCZOS)
    board = checkerboard(800, 400, 20)
    x = (board.width - rgba.width) // 2
    y = (board.height - rgba.height) // 2
    board.paste(rgba, (x, y), rgba)
    board.save(output, "JPEG", quality=90, optimize=True)


def logo_has_transparency(image: Image.Image) -> tuple[bool, float]:
    if image.mode not in ("RGBA", "LA"):
        rgba = image.convert("RGBA")
    else:
        rgba = image
    alpha = rgba.getchannel("A")
    low, high = alpha.getextrema()
    if low >= 250:
        return False, 0.0
    histogram = alpha.histogram()
    transparent = sum(histogram[:245])
    ratio = transparent / max(1, rgba.width * rgba.height)
    return ratio >= 0.03, ratio


def extract_flat_background_logo(image: Image.Image) -> Image.Image | None:
    rgb = image.convert("RGB")
    width, height = rgb.size
    border = []
    step = max(1, min(width, height) // 80)
    for x in range(0, width, step):
        border.append(rgb.getpixel((x, 0)))
        border.append(rgb.getpixel((x, height - 1)))
    for y in range(0, height, step):
        border.append(rgb.getpixel((0, y)))
        border.append(rgb.getpixel((width - 1, y)))
    if not border:
        return None
    med = tuple(sorted(pixel[channel] for pixel in border)[len(border) // 2] for channel in range(3))
    border_delta = sum(sum(abs(pixel[channel] - med[channel]) for channel in range(3)) for pixel in border)
    border_delta /= len(border) * 3
    if border_delta > 28:
        return None

    solid = Image.new("RGB", rgb.size, med)
    difference = ImageOps.grayscale(ImageChops.difference(rgb, solid))
    # A single border-color threshold is intentionally conservative. Enclosed
    # white counters may become transparent, but the asset remains useful as a
    # style reference and is explicitly marked as a secondary extraction.
    alpha_mask = difference.point(lambda value: 0 if value <= 24 else 255)
    bbox = alpha_mask.getbbox()
    if not bbox:
        return None
    if bbox[2] - bbox[0] < 80 or bbox[3] - bbox[1] < 30:
        return None
    rgba = rgb.convert("RGBA")
    rgba.putalpha(alpha_mask)
    rgba = rgba.crop(bbox)
    transparent_ratio = sum(rgba.getchannel("A").histogram()[:245]) / (rgba.width * rgba.height)
    if transparent_ratio < 0.04 or transparent_ratio > 0.97:
        return None
    return rgba


def parse_bing_images(page: str) -> list[dict[str, str]]:
    matches = re.findall(r'm="(\{[^"]+\})"', page)
    output = []
    for encoded in matches:
        try:
            data = json.loads(html.unescape(encoded))
        except json.JSONDecodeError:
            continue
        image_url = data.get("murl") or ""
        if not image_url:
            continue
        output.append(
            {
                "image_url": image_url,
                "page_url": data.get("purl") or data.get("turl") or "",
                "title": clean_html(data.get("t") or ""),
                "source": data.get("s") or "Bing Images",
            }
        )
    return output


def bing_images(s: requests.Session, keyword: str, first: int = 1) -> list[dict[str, str]]:
    payload = request_json(
        s,
        "https://www.bing.com/images/async",
        params={
            "q": keyword,
            "first": first,
            "count": 35,
            "cw": 1177,
            "ch": 744,
            "relp": 35,
            "tsc": "ImageBasicHover",
            "datsrc": "N_I",
            "mmasync": 1,
        },
        referer="https://www.bing.com/images/search?q=" + quote(keyword),
    )
    # Bing may answer HTML; request_json is handled by bing_images_html instead.
    return []


def bing_images_html(s: requests.Session, keyword: str, first: int = 1) -> list[dict[str, str]]:
    last: Exception | None = None
    for attempt in range(4):
        try:
            response = s.get(
                "https://www.bing.com/images/async",
                params={
                    "q": keyword,
                    "first": first,
                    "count": 35,
                    "cw": 1177,
                    "ch": 744,
                    "relp": 35,
                    "tsc": "ImageBasicHover",
                    "datsrc": "N_I",
                    "mmasync": 1,
                },
                headers={"Referer": "https://www.bing.com/images/search?q=" + quote(keyword)},
                timeout=30,
            )
            response.raise_for_status()
            return parse_bing_images(response.text)
        except Exception as exc:
            last = exc
            time.sleep(1.5 * (attempt + 1) + random.random())
    print(f"[warn] Bing query failed '{keyword}': {last}", file=sys.stderr)
    return []


def existing_keys(items: list[dict[str, Any]]) -> tuple[set[str], set[str], list[int]]:
    ids = {item["id"] for item in items}
    urls = {item.get("image_url", "") for item in items}
    hashes = []
    for item in items:
        value = item.get("dhash")
        if value:
            hashes.append(int(value, 16) if isinstance(value, str) else int(value))
    return ids, urls, hashes


def near_duplicate(candidate: int, hashes: list[int], threshold: int = 4) -> bool:
    return any(hamming(candidate, existing) <= threshold for existing in hashes)


def next_index(items: list[dict[str, Any]], category: str) -> int:
    indices = [int(item.get("index", 0)) for item in items if item.get("category") == category]
    return (max(indices) if indices else 0) + 1


def store_cover_candidate(
    *,
    s: requests.Session,
    items: list[dict[str, Any]],
    category: str,
    source: dict[str, Any],
    image_url: str,
    title: str,
    author: str,
    source_page: str,
    keyword: str,
    source_platform: str,
) -> bool:
    title = clean_html(title)
    if category != "name-logo" and SENSITIVE_TITLE_PATTERN.search(title):
        return False
    ids, urls, hashes = existing_keys(items)
    if image_url in urls:
        return False
    try:
        content = fetch_bytes(s, image_url, referer=source_page)
        image = image_from_bytes(content)
    except Exception as exc:
        print(f"[skip image] {title[:40]} :: {exc}", file=sys.stderr)
        return False

    min_width = CATEGORY_META[category]["min_width"]
    min_height = CATEGORY_META[category]["min_height"]
    if image.width < min_width or image.height < min_height:
        return False
    fingerprint = dhash(image)
    if near_duplicate(fingerprint, hashes):
        return False

    key = source.get("bvid") or source.get("roomid") or image_url
    sample_id = stable_id(category, str(key))
    if sample_id in ids:
        return False

    index = next_index(items, category)
    raw_ext = ".png" if image.format == "PNG" else ".jpg"
    raw_path = RAW / category / f"{index:03d}_{sample_id}{raw_ext}"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if image.format == "PNG":
        image.save(raw_path, "PNG", optimize=True)
    else:
        image.convert("RGB").save(raw_path, "JPEG", quality=92, optimize=True)

    preview_path = PREVIEWS / category / f"{index:03d}_{sample_id}_4x3.jpg"
    make_cover_preview(image, preview_path, (4, 3), (960, 720))
    previews = [preview_path]
    if category == "weekly-schedule":
        preview_16x9 = PREVIEWS / category / f"{index:03d}_{sample_id}_16x9.jpg"
        make_cover_preview(image, preview_16x9, (16, 9), (960, 540))
        previews.append(preview_16x9)

    tags = title_tags(title, category)
    tags.extend(color_tags(image))
    tags.append(f"来源:{keyword}")
    record = {
        "id": sample_id,
        "index": index,
        "category": category,
        "category_label": CATEGORY_META[category]["label"],
        "target": CATEGORY_META[category]["target"],
        "title": title,
        "author": clean_html(author),
        "source_platform": source_platform,
        "source_page": source_page,
        "image_url": image_url,
        "raw_path": str(raw_path.relative_to(ROOT)).replace("\\", "/"),
        "preview_paths": [str(path.relative_to(ROOT)).replace("\\", "/") for path in previews],
        "original_width": image.width,
        "original_height": image.height,
        "original_ratio": round(image.width / image.height, 4),
        "dhash": f"{fingerprint:016x}",
        "tags": list(dict.fromkeys(tags)),
        "query": keyword,
        "collected_at": now_iso(),
    }
    items.append(record)
    save_manifest(items)
    print(f"[{category} {index:03d}] {title[:56]}")
    return True


def store_logo_candidate(
    *,
    s: requests.Session,
    items: list[dict[str, Any]],
    image_url: str,
    title: str,
    author: str,
    source_page: str,
    keyword: str,
    source_platform: str,
    allow_flat_background: bool = False,
    trusted_context: bool = False,
    extra_tags: list[str] | None = None,
) -> bool:
    context = f"{title} {author} {source_page}"
    if not trusted_context and not re.search(
        r"vtuber|v-up|vup|虚拟主播|虚拟UP主|虚拟up主|虚拟偶像|v-liver|バーチャル|버튜버",
        context,
        flags=re.I,
    ):
        return False
    if re.search(
        r"\bVIP\b|vip logo|company|corporate|freebie|vector logo|brand logo|"
        r"youtube|twitter|instagram|facebook|tiktok|wikimedia|wikipedia",
        title,
        flags=re.I,
    ):
        return False
    ids, urls, hashes = existing_keys(items)
    if image_url in urls:
        return False
    try:
        content = fetch_bytes(s, image_url, referer=source_page)
        image = image_from_bytes(content)
    except Exception as exc:
        return False
    if image.width < 120 or image.height < 40:
        return False
    alpha_ok, alpha_ratio = logo_has_transparency(image)
    derivation = "original_transparent"
    if alpha_ok:
        rgba = image.convert("RGBA")
    elif allow_flat_background:
        extracted = extract_flat_background_logo(image)
        if extracted is None:
            return False
        rgba = extracted
        alpha_ratio = sum(rgba.getchannel("A").histogram()[:245]) / (rgba.width * rgba.height)
        derivation = "flat_background_removed"
    else:
        return False
    fingerprint = dhash(rgba)
    if near_duplicate(fingerprint, hashes):
        return False
    sample_id = stable_id("name-logo", image_url)
    if sample_id in ids:
        return False

    index = next_index(items, "name-logo")
    original_ext = ".png" if image.format == "PNG" else ".jpg"
    original_path = RAW / "name-logo" / "originals" / f"{index:03d}_{sample_id}{original_ext}"
    original_path.parent.mkdir(parents=True, exist_ok=True)
    if image.format == "PNG":
        image.save(original_path, "PNG", optimize=True)
    else:
        image.convert("RGB").save(original_path, "JPEG", quality=92, optimize=True)
    raw_path = RAW / "name-logo" / f"{index:03d}_{sample_id}.png"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(raw_path, "PNG", optimize=True)
    preview_path = PREVIEWS / "name-logo" / f"{index:03d}_{sample_id}_transparent.jpg"
    make_logo_preview(rgba, preview_path)

    title = clean_html(title) or Path(unquote(urlparse(image_url).path)).stem
    tags = ["字标", "透明PNG", f"来源:{keyword}"]
    if extra_tags:
        tags.extend(extra_tags)
    tags.extend(color_tags(rgba))
    record = {
        "id": sample_id,
        "index": index,
        "category": "name-logo",
        "category_label": CATEGORY_META["name-logo"]["label"],
        "target": "透明 PNG",
        "title": title,
        "author": clean_html(author),
        "source_platform": source_platform,
        "source_page": source_page,
        "image_url": image_url,
        "raw_path": str(raw_path.relative_to(ROOT)).replace("\\", "/"),
        "original_path": str(original_path.relative_to(ROOT)).replace("\\", "/"),
        "preview_paths": [str(preview_path.relative_to(ROOT)).replace("\\", "/")],
        "original_width": rgba.width,
        "original_height": rgba.height,
        "original_ratio": round(rgba.width / rgba.height, 4),
        "alpha_ratio": round(alpha_ratio, 4),
        "derivation": derivation,
        "dhash": f"{fingerprint:016x}",
        "tags": list(dict.fromkeys(tags)),
        "query": keyword,
        "collected_at": now_iso(),
    }
    items.append(record)
    save_manifest(items)
    print(f"[name-logo {index:03d}] {title[:56]}")
    return True


def category_count(items: list[dict[str, Any]], category: str) -> int:
    return sum(1 for item in items if item.get("category") == category)


def mihuashi_item_matches(category: str, title: str) -> bool:
    if category == "weekly-schedule":
        return bool(re.search(r"周表|日程|排期|预告|安排|排班|周历|九宫格|Schedule", title, flags=re.I))
    if category == "song-cover":
        return bool(re.search(r"歌切|翻唱|歌回|唱歌|纯享|Cover|cover|音乐|单曲", title, flags=re.I))
    if category == "clip-cover":
        return bool(
            re.search(r"切片|烤肉|剪辑|名场面|爆笑|高能|录播", title, flags=re.I)
            and not re.search(r"歌切|翻唱|歌回|纯享|Cover|cover", title, flags=re.I)
        )
    if category == "live-cover":
        has_cover_signal = bool(re.search(r"封面|海报|视觉图|直播图|主视觉|\bKV\b", title, flags=re.I))
        is_other_material = bool(
            re.search(r"周表|日程|排期|歌切|翻唱|切片|烤肉|剪辑|模型|皮套|立绘|UI|滚动条|舰长礼|表情|收藏集", title, flags=re.I)
        )
        return has_cover_signal and not is_other_material
    return False


def normalize_author(value: str | None) -> str:
    return re.sub(r"\s+", "", clean_html(value or "")).casefold()


def weekly_title_matches(
    title: str,
    query: str,
    author: str = "",
    known_virtual_authors: set[str] | None = None,
) -> bool:
    schedule_signal = bool(
        re.search(r"周表|日程|排期|预告|安排|排班|周历|九宫格|Schedule", title, flags=re.I)
    )
    if not schedule_signal:
        return False
    virtual_signal = bool(
        re.search(
            r"虚拟|VUP|VTuber|V圈|歌势|皮套|直播间|直播周|直播日程|"
            r"直播安排|直播排班|主播|本周直播|下周直播|Schedule",
            title,
            flags=re.I,
        )
    )
    known_author = normalize_author(author) in (known_virtual_authors or set())
    generic_non_virtual = bool(
        re.search(
            r"考研|高三|Excel|WPS|Project|算法|会议|员工|门店|值班|比赛|办公|课程|"
            r"学习|日程本|手帐|时间管理|待办|Todo|软件|测评|系统|应用|日历|"
            r"缺氧|崩坏|星穹|明日方舟|第五人格|游戏攻略",
            title,
            flags=re.I,
        )
    )
    if generic_non_virtual and not virtual_signal and not known_author:
        return False
    if re.search(r"虚拟|VUP|VTuber|V圈|歌势|皮套", query, flags=re.I):
        return virtual_signal or known_author
    return virtual_signal or (known_author and bool(re.search(r"直播|主播|歌|杂谈|联动", title, flags=re.I)))


def collect_mihuashi(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
    signature: str,
    timestamp: str,
) -> None:
    if not signature or not timestamp:
        print("[warn] Mihuashi signature not provided; skipping stall collection", file=sys.stderr)
        return
    progress = load_progress()
    for category, queries in MHS_QUERIES.items():
        if category_count(items, category) >= target_per_category:
            continue
        for keyword in queries:
            if category_count(items, category) >= target_per_category:
                break
            for page in (1, 2, 3):
                if category_count(items, category) >= target_per_category:
                    break
                progress_key = f"mihuashi:{category}:{keyword}:{page}"
                if progress_key in progress:
                    continue
                print(f"[mihuashi] {category} :: {keyword} :: page {page}")
                try:
                    stalls = search_mihuashi_stalls(s, keyword, page, signature, timestamp)
                except Exception as exc:
                    print(f"[warn] Mihuashi search failed '{keyword}' page {page}: {exc}", file=sys.stderr)
                    time.sleep(3)
                    if "403" in str(exc):
                        raise RuntimeError("Mihuashi signature expired; refresh M-S/M-T and resume") from exc
                    break
                for item in stalls:
                    if category_count(items, category) >= target_per_category:
                        break
                    title = clean_html(item.get("name"))
                    if not mihuashi_item_matches(category, title):
                        continue
                    image_url = normalize_image_url(
                        ((item.get("cover_media") or {}).get("url") or item.get("cover_url"))
                    )
                    owner = item.get("owner") or {}
                    source_page = f"https://www.mihuashi.com/stalls/{item.get('id')}"
                    store_cover_candidate(
                        s=s,
                        items=items,
                        category=category,
                        source=item,
                        image_url=image_url,
                        title=title,
                        author=owner.get("name") or "",
                        source_page=source_page,
                        keyword=keyword,
                        source_platform="米画师橱窗",
                    )
                    time.sleep(0.45 + random.random() * 0.35)
                progress.add(progress_key)
                save_progress(progress)
                time.sleep(0.8 + random.random() * 0.5)


def collect_mihuashi_logos(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
    signature: str,
    timestamp: str,
) -> None:
    if not signature or not timestamp or category_count(items, "name-logo") >= target_per_category:
        return
    progress = load_progress()
    for keyword in MHS_QUERIES["name-logo"]:
        if category_count(items, "name-logo") >= target_per_category:
            break
        for page in (1, 2, 3):
            if category_count(items, "name-logo") >= target_per_category:
                break
            progress_key = f"mihuashi-logo:{keyword}:{page}"
            if progress_key in progress:
                continue
            print(f"[mihuashi-logo] {keyword} :: page {page}")
            try:
                stalls = search_mihuashi_stalls(s, keyword, page, signature, timestamp)
            except Exception as exc:
                print(f"[warn] Mihuashi logo search failed: {exc}", file=sys.stderr)
                if "403" in str(exc):
                    raise RuntimeError("Mihuashi signature expired; refresh M-S/M-T and resume") from exc
                break
            for item in stalls:
                if category_count(items, "name-logo") >= target_per_category:
                    break
                title = clean_html(item.get("name"))
                if not re.search(r"logo|LOGO|字标|标志|标题|名字", title, flags=re.I):
                    continue
                image_url = normalize_image_url(
                    ((item.get("cover_media") or {}).get("url") or item.get("cover_url"))
                )
                owner = item.get("owner") or {}
                store_logo_candidate(
                    s=s,
                    items=items,
                    image_url=image_url,
                    title=title,
                    author=owner.get("name") or "",
                    source_page=f"https://www.mihuashi.com/stalls/{item.get('id')}",
                    keyword=keyword,
                    source_platform="米画师橱窗",
                    allow_flat_background=True,
                )
                time.sleep(0.4 + random.random() * 0.3)
            progress.add(progress_key)
            save_progress(progress)
            time.sleep(1.0 + random.random() * 0.6)


def foriio_logo_score(work: dict[str, Any]) -> int:
    title = clean_html(work.get("title"))
    categories = " ".join(work.get("category_list") or [])
    context = f"{title} {categories}"
    if not re.search(r"logo|ロゴ|标志|字标|标准字|标题字|文字", context, flags=re.I):
        return -1
    if work.get("is_nsfw") or work.get("type") != "image" or not work.get("thumbnail"):
        return -1
    if re.search(
        r"配信画面|オーバーレイ|overlay|サムネイル|thumbnail|装丁|表紙|同人誌|"
        r"グッズ|商品|料金|メニュー|問い合わせ|採用|求人|"
        r"company|corporate|brand|freebie|vector",
        title,
        flags=re.I,
    ) and not re.search(r"vtuber|v-up|virtual|バーチャル|虚拟|vup", title, flags=re.I):
        return -1
    score = 0
    if re.search(r"vtuber|v-up|virtual|バーチャル|虚拟|vup", title, flags=re.I):
        score += 6
    if re.search(r"ネーム|名前|名字|name|wordmark", title, flags=re.I):
        score += 4
    if re.search(r"様|さん", title):
        score += 3
    if re.search(r"ロゴ|logo|字标|标志|标准字", title, flags=re.I):
        score += 2
    if re.search(r"事務所|企画|イベント|大会|コラボ|カフェ|ツアー|楽曲|シングル", title, flags=re.I):
        score -= 3
    return score


def collect_foriio_logos(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "name-logo") >= target_per_category:
        return
    candidates: list[tuple[int, str, str, dict[str, Any]]] = []
    seen_urls: set[str] = set()
    for display_name, screen_name in FORIIO_PROFILES:
        if category_count(items, "name-logo") >= target_per_category:
            break
        print(f"[foriio-logo] {display_name} ({screen_name})")
        try:
            payload = request_json(
                s,
                f"https://www.foriio.com/_ssr/{quote(screen_name)}/works",
                params={"page": 1, "per_page": 100},
                referer=f"https://www.foriio.com/{screen_name}",
            )
        except Exception as exc:
            print(f"[warn] Foriio profile failed '{screen_name}': {exc}", file=sys.stderr)
            continue
        for work in payload.get("works") or []:
            thumbnail = normalize_image_url(work.get("thumbnail"))
            if not thumbnail or thumbnail in seen_urls:
                continue
            score = foriio_logo_score(work)
            if score < 1:
                continue
            seen_urls.add(thumbnail)
            candidates.append((score, display_name, screen_name, work))
        time.sleep(0.5 + random.random() * 0.35)

    candidates.sort(key=lambda row: (-row[0], row[3].get("published_at") or ""), reverse=False)
    for score, display_name, screen_name, work in candidates:
        if category_count(items, "name-logo") >= target_per_category:
            break
        title = clean_html(work.get("title"))
        signed_ref = work.get("signed_ref") or ""
        source_page = f"https://www.foriio.com/{screen_name}/{signed_ref}"
        thumbnail = normalize_image_url(work.get("thumbnail"))
        tags = ["VTuber字标", "作品集展示图二次去背"]
        if re.search(r"ネーム|名前|名字|name|wordmark|様", title, flags=re.I):
            tags.append("角色名/主播名字标")
        if re.search(r"事務所|企画|イベント|大会|コラボ|カフェ|ツアー|楽曲", title, flags=re.I):
            tags.append("企划/团体字标")
        stored = store_logo_candidate(
            s=s,
            items=items,
            image_url=thumbnail,
            title=title,
            author=display_name,
            source_page=source_page,
            keyword=f"Foriio:{screen_name}",
            source_platform="Foriio",
            allow_flat_background=True,
            trusted_context=True,
            extra_tags=tags,
        )
        time.sleep(0.35 + random.random() * 0.25)


def collect_foriio_covers(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    profile_cache: list[tuple[str, str, dict[str, Any]]] = []
    for display_name, screen_name in FORIIO_COVER_PROFILES:
        if all(category_count(items, category) >= target_per_category for category in ("clip-cover", "song-cover")):
            break
        print(f"[foriio-cover] loading {display_name} ({screen_name})")
        try:
            payload = request_json(
                s,
                f"https://www.foriio.com/_ssr/{quote(screen_name)}/works",
                params={"page": 1, "per_page": 100},
                referer=f"https://www.foriio.com/{screen_name}",
            )
        except Exception as exc:
            print(f"[warn] Foriio cover profile failed '{screen_name}': {exc}", file=sys.stderr)
            continue
        for work in payload.get("works") or []:
            profile_cache.append((display_name, screen_name, work))
        time.sleep(0.45 + random.random() * 0.3)

    for category in ("clip-cover", "song-cover"):
        if category_count(items, category) >= target_per_category:
            continue
        candidates: list[tuple[int, str, str, dict[str, Any]]] = []
        for display_name, screen_name, work in profile_cache:
            title = clean_html(work.get("title"))
            categories = " ".join(str(value) for value in work.get("category_list") or [])
            context = f"{title} {categories}"
            if work.get("is_nsfw") or work.get("type") != "image" or not work.get("thumbnail"):
                continue
            if SENSITIVE_TITLE_PATTERN.search(title) or TUTORIAL_TITLE_PATTERN.search(title):
                continue
            if not re.search(r"thumbnail|サムネ|動画|配信|歌枠|歌ってみた|cover|singing|clip", context, flags=re.I):
                continue
            if category == "clip-cover":
                # clip must be kirinuki, exclude pure live thumbnails
                if not re.search(r"切り抜き|clip|切片|名场面|名場面|集锦|合集|repo|reaction", context, flags=re.I):
                    continue
                if re.search(r"歌枠|雑談|朝活|作業|生誕祭|初配信|カウントダウン|サムネイル素材", title, flags=re.I) and not re.search(r"切り抜き|clip|切片", title, flags=re.I):
                    continue
            if category == "song-cover" and not re.search(
                r"歌枠|歌ってみた|cover|singing|music|music video|\bMV\b",
                title,
                flags=re.I,
            ):
                continue
            score = 5
            if re.search(r"vtuber|バーチャル|virtual", context, flags=re.I):
                score += 4
            if category == "song-cover":
                score += 3
            if re.search(r"配信画面|overlay|logo|グッズ|装丁|banner|header", title, flags=re.I):
                score -= 3
            candidates.append((score, display_name, screen_name, work))
        candidates.sort(
            key=lambda row: (row[0], str(row[3].get("published_at") or "")),
            reverse=True,
        )
        for _, display_name, screen_name, work in candidates:
            if category_count(items, category) >= target_per_category:
                break
            title = clean_html(work.get("title"))
            image_url = normalize_image_url(work.get("thumbnail"))
            signed_ref = work.get("signed_ref") or ""
            source_page = f"https://www.foriio.com/{screen_name}/{signed_ref}"
            store_cover_candidate(
                s=s,
                items=items,
                category=category,
                source={"id": work.get("id")},
                image_url=image_url,
                title=title,
                author=display_name,
                source_page=source_page,
                keyword=f"Foriio:{screen_name}",
                source_platform="Foriio",
            )
            time.sleep(0.4 + random.random() * 0.3)


def collect_video_categories(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
    categories: tuple[str, ...] = ("song-cover", "clip-cover", "weekly-schedule"),
) -> None:
    image_key = sub_key = ""
    known_virtual_authors = {
        normalize_author(item.get("author"))
        for item in items
        if item.get("category") in {"live-cover", "clip-cover", "song-cover"}
        and normalize_author(item.get("author"))
    }
    if any(category_count(items, category) < target_per_category for category in categories):
        try:
            image_key, sub_key = wbi_keys(s)
        except Exception as exc:
            print(f"[warn] WBI keys unavailable for weekly search: {exc}", file=sys.stderr)
    for category in categories:
        if category_count(items, category) >= target_per_category:
            continue
        for keyword in BILI_QUERIES[category]:
            if category_count(items, category) >= target_per_category:
                break
            pages = range(1, 6) if category == "weekly-schedule" and image_key else range(1, 4) if image_key else (1,)
            for page in pages:
                if category_count(items, category) >= target_per_category:
                    break
                print(f"[search] {category} :: {keyword} :: page {page}")
                try:
                    results = (
                        search_bili_videos_wbi(s, keyword, image_key, sub_key, page)
                        if image_key and sub_key
                        else search_all_videos(s, keyword)
                    )
                except Exception as exc:
                    print(f"[warn] search failed '{keyword}': {exc}", file=sys.stderr)
                    time.sleep(3)
                    continue
                for item in results:
                    if category_count(items, category) >= target_per_category:
                        break
                    title = clean_html(item.get("title"))
                    if category in {"clip-cover", "song-cover"} and TUTORIAL_TITLE_PATTERN.search(title):
                        continue
                    if category == "weekly-schedule" and not re.search(
                        r"周表|日程|排期|预告|安排|排班|周历|九宫格|Schedule", title, flags=re.I
                    ):
                        continue
                    if category == "weekly-schedule" and not weekly_title_matches(
                        title,
                        keyword,
                        item.get("author") or "",
                        known_virtual_authors,
                    ):
                        continue
                    if category == "song-cover" and not re.search(
                        r"歌切|翻唱|歌回|唱歌|纯享|Cover|cover|音乐|歌势|弹唱",
                        title,
                        flags=re.I,
                    ):
                        continue
                    if category == "clip-cover" and re.search(
                        r"歌切|翻唱|歌回|纯享|Cover|cover", title, flags=re.I
                    ):
                        continue
                    image_url = normalize_image_url(item.get("pic"))
                    source_page = "https:" + item["arcurl"] if item.get("arcurl", "").startswith("//") else item.get("arcurl", "")
                    store_cover_candidate(
                        s=s,
                        items=items,
                        category=category,
                        source=item,
                        image_url=image_url,
                        title=title,
                        author=item.get("author") or "",
                        source_page=source_page,
                        keyword=keyword,
                        source_platform="Bilibili",
                    )
                    time.sleep(0.45 + random.random() * 0.35)
                time.sleep(0.9 + random.random() * 0.5)


def collect_live(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "live-cover") >= target_per_category:
        return
    try:
        image_key, sub_key = wbi_keys(s)
    except Exception as exc:
        print(f"[warn] WBI keys unavailable: {exc}", file=sys.stderr)
        return
    pages_per_query = 3
    for keyword in LIVE_QUERIES:
        if category_count(items, "live-cover") >= target_per_category:
            break
        for page in range(1, pages_per_query + 1):
            if category_count(items, "live-cover") >= target_per_category:
                break
            print(f"[live] {keyword} :: page {page}")
            try:
                results = search_live(s, keyword, image_key, sub_key, page)
            except Exception as exc:
                print(f"[warn] live search failed '{keyword}' page {page}: {exc}", file=sys.stderr)
                time.sleep(4)
                continue
            for item in results:
                if category_count(items, "live-cover") >= target_per_category:
                    break
                room_id = item.get("roomid") or item.get("room_id")
                if not room_id:
                    continue
                # skip known bad rooms/covers
                try:
                    _br=set(open("samples/live_blocklist_rooms.txt",encoding="utf-8").read().split())
                except: _br=set()
                if str(room_id) in _br:
                    continue
                # search cover is keyframe screenshot, fetch real user_cover
                try:
                    info = request_json(
                        s,
                        "https://api.live.bilibili.com/room/v1/Room/get_info",
                        params={"room_id": room_id},
                        referer=f"https://live.bilibili.com/{room_id}",
                    )
                    user_cover = normalize_image_url((info.get("data") or {}).get("user_cover") or "")
                except Exception:
                    time.sleep(1.0)
                    continue
                try:
                    _bu=set(open("samples/live_blocklist_urls.txt",encoding="utf-8").read().split())
                except: _bu=set()
                if not user_cover or "live-key-frame" in user_cover or user_cover in _bu:
                    time.sleep(0.4)
                    continue
                image_url = user_cover
                source_page = f"https://live.bilibili.com/{room_id}"
                store_cover_candidate(
                    s=s,
                    items=items,
                    category="live-cover",
                    source=item,
                    image_url=image_url,
                    title=clean_html(item.get("title") or item.get("uname") or "Bilibili Live"),
                    author=clean_html(item.get("uname") or item.get("author") or ""),
                    source_page=source_page,
                    keyword=keyword,
                    source_platform="Bilibili Live",
                )
                time.sleep(0.5 + random.random() * 0.5)
            time.sleep(1.2 + random.random() * 0.7)


def collect_web_weekly(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "weekly-schedule") >= target_per_category:
        return
    generic_pattern = re.compile(
        r"员工|值班|门店|排班表|办公|课程表|学习计划|考研|高三|Excel|WPS|"
        r"公司|企业|会议|项目管理|软件|模板商城",
        flags=re.I,
    )
    for keyword in WEB_WEEKLY_QUERIES:
        if category_count(items, "weekly-schedule") >= target_per_category:
            break
        for first in (1, 36, 71, 106):
            if category_count(items, "weekly-schedule") >= target_per_category:
                break
            print(f"[web-weekly] {keyword} :: first={first}")
            results = bing_images_html(s, keyword, first=first)
            for item in results:
                if category_count(items, "weekly-schedule") >= target_per_category:
                    break
                title = clean_html(item.get("title"))
                source_page = item.get("page_url") or ""
                if not title or not source_page:
                    continue
                if not re.search(
                    r"周表|日程|排期|安排|排班|周历|Schedule|スケジュール",
                    title,
                    flags=re.I,
                ):
                    continue
                context = f"{title} {keyword} {source_page}"
                if not re.search(
                    r"虚拟|VUP|VTuber|Vtuber|主播|歌势|バーチャル|버튜버",
                    context,
                    flags=re.I,
                ):
                    continue
                if generic_pattern.search(title):
                    continue
                store_cover_candidate(
                    s=s,
                    items=items,
                    category="weekly-schedule",
                    source={"image_url": item.get("image_url")},
                    image_url=normalize_image_url(item.get("image_url")),
                    title=title,
                    author=item.get("source") or "",
                    source_page=source_page,
                    keyword=keyword,
                    source_platform="Bing Images",
                )
                time.sleep(0.4 + random.random() * 0.35)
            time.sleep(0.9 + random.random() * 0.7)


def collect_logos(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "name-logo") >= target_per_category:
        return
    for keyword in LOGO_QUERIES:
        if category_count(items, "name-logo") >= target_per_category:
            break
        for first in (1, 36):
            if category_count(items, "name-logo") >= target_per_category:
                break
            print(f"[logos] {keyword} :: first={first}")
            results = bing_images_html(s, keyword, first=first)
            for item in results:
                if category_count(items, "name-logo") >= target_per_category:
                    break
                image_url = normalize_image_url(item.get("image_url"))
                if not image_url.lower().split("?", 1)[0].endswith(".png"):
                    continue
                store_logo_candidate(
                    s=s,
                    items=items,
                    image_url=image_url,
                    title=item.get("title") or "",
                    author=item.get("source") or "",
                    source_page=item.get("page_url") or image_url,
                    keyword=keyword,
                    source_platform="Bing Images",
                    allow_flat_background=True,
                )
                time.sleep(0.3 + random.random() * 0.6)
            time.sleep(1.1 + random.random() * 0.8)


def collect_bili_logos(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "name-logo") >= target_per_category:
        return
    image_key = sub_key = ""
    try:
        image_key, sub_key = wbi_keys(s)
    except Exception as exc:
        print(f"[warn] Bilibili WBI keys unavailable for logo search: {exc}", file=sys.stderr)
    for keyword in BILI_LOGO_QUERIES:
        if category_count(items, "name-logo") >= target_per_category:
            break
        for page in range(1, 6):
            print(f"[bili-logo] {keyword} :: page {page}")
            try:
                results = (
                    search_bili_videos_wbi(s, keyword, image_key, sub_key, page)
                    if image_key and sub_key
                    else search_all_videos(s, keyword)
                )
            except Exception as exc:
                print(f"[warn] Bilibili logo search failed '{keyword}': {exc}", file=sys.stderr)
                continue
            for item in results:
                if category_count(items, "name-logo") >= target_per_category:
                    break
                title = clean_html(item.get("title"))
                if not re.search(r"logo|LOGO|字标|标志|标题|标准字|名字|文字", title, flags=re.I):
                    continue
                image_url = normalize_image_url(item.get("pic"))
                source_page = (
                    "https:" + item["arcurl"]
                    if item.get("arcurl", "").startswith("//")
                    else item.get("arcurl", "")
                )
                store_logo_candidate(
                    s=s,
                    items=items,
                    image_url=image_url,
                    title=title,
                    author=item.get("author") or "",
                    source_page=source_page,
                    keyword=keyword,
                    source_platform="Bilibili",
                    allow_flat_background=True,
                )
                time.sleep(0.45 + random.random() * 0.3)
            if not image_key:
                break
            time.sleep(0.9 + random.random() * 0.5)


def collect_moegirl_logos(
    s: requests.Session,
    items: list[dict[str, Any]],
    target_per_category: int,
) -> None:
    if category_count(items, "name-logo") >= target_per_category:
        return
    names = list(
        dict.fromkeys(
            clean_html(item.get("author"))
            for item in items
            if item.get("category") == "live-cover" and clean_html(item.get("author"))
        )
    )
    file_pages: dict[str, str] = {}
    generic_pattern = re.compile(
        r"bilibili|youtube|twitter|instagram|facebook|tiktok|reddit|wikimedia|wikipedia|"
        r"hololive logo|nijisanji logo|萌娘|precure|princess|avex",
        flags=re.I,
    )
    for name in names:
        if category_count(items, "name-logo") >= target_per_category:
            break
        print(f"[moegirl-logo] {name}")
        try:
            payload = request_json(
                s,
                "https://mzh.moegirl.org.cn/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": name,
                    "gsrlimit": 3,
                    "prop": "images",
                    "imlimit": "max",
                    "format": "json",
                    "utf8": 1,
                },
                referer="https://mzh.moegirl.org.cn/",
            )
        except Exception:
            continue
        for page in ((payload.get("query") or {}).get("pages") or {}).values():
            page_title = clean_html(page.get("title"))
            for image in page.get("images") or []:
                file_title = image.get("title") or ""
                if not re.search(r"logo|LOGO|字标|标志", file_title, flags=re.I):
                    continue
                if generic_pattern.search(file_title):
                    continue
                file_pages.setdefault(file_title, page_title)
        time.sleep(0.35 + random.random() * 0.25)

    file_titles = list(file_pages)
    for offset in range(0, len(file_titles), 20):
        if category_count(items, "name-logo") >= target_per_category:
            break
        batch = file_titles[offset:offset + 20]
        try:
            payload = request_json(
                s,
                "https://mzh.moegirl.org.cn/api.php",
                params={
                    "action": "query",
                    "titles": "|".join(batch),
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "format": "json",
                    "utf8": 1,
                },
                referer="https://mzh.moegirl.org.cn/",
            )
        except Exception:
            continue
        for page in ((payload.get("query") or {}).get("pages") or {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            image_url = info.get("url") or ""
            file_title = clean_html(page.get("title"))
            page_title = file_pages.get(file_title, "")
            if not image_url or info.get("mime") != "image/png":
                continue
            store_logo_candidate(
                s=s,
                items=items,
                image_url=image_url,
                title=f"{page_title} {file_title}".strip(),
                author="萌娘百科",
                source_page="https://mzh.moegirl.org.cn/" + quote(page_title.replace(" ", "_")),
                keyword=page_title,
                source_platform="萌娘百科",
                allow_flat_background=False,
                trusted_context=True,
            )
            time.sleep(0.35 + random.random() * 0.25)


def collect(
    target_per_category: int,
    mhs_signature: str,
    mhs_time: str,
    include_bing_logos: bool,
    include_logo_search: bool,
) -> None:
    ensure_dirs()
    items = load_manifest()
    s = session()
    bili_anon_cookies(s)
    print(
        "starting:",
        ", ".join(f"{key}={category_count(items, key)}" for key in CATEGORY_META),
        file=sys.stderr,
    )
    collect_mihuashi(s, items, target_per_category, mhs_signature, mhs_time)
    if include_logo_search:
        collect_mihuashi_logos(s, items, target_per_category, mhs_signature, mhs_time)
    collect_live(s, items, target_per_category)
    collect_video_categories(s, items, target_per_category)
    collect_foriio_covers(s, items, target_per_category)
    if include_logo_search:
        collect_foriio_logos(s, items, target_per_category)
        collect_moegirl_logos(s, items, target_per_category)
        collect_bili_logos(s, items, target_per_category)
        if include_bing_logos:
            collect_logos(s, items, target_per_category)
    print("final:", Counter(item["category"] for item in items))


def normalize_manifest() -> None:
    items = load_manifest()
    if not items:
        raise RuntimeError("manifest is empty")
    category_order = {name: index for index, name in enumerate(CATEGORY_META)}
    items.sort(
        key=lambda item: (
            category_order.get(item.get("category", ""), 99),
            int(item.get("index", 0)),
            str(item.get("collected_at", "")),
            item.get("id", ""),
        )
    )

    old_paths: set[Path] = set()
    new_paths: set[Path] = set()
    staged: list[tuple[Path, Path]] = []
    next_indices: Counter[str] = Counter()
    for item in items:
        category = item["category"]
        next_indices[category] += 1
        new_index = next_indices[category]
        item["index"] = new_index
        for field in ("raw_path", "original_path"):
            value = item.get(field)
            if not value:
                continue
            old_path = ROOT / value
            if not old_path.exists():
                raise FileNotFoundError(f"missing {field}: {old_path}")
            suffix = old_path.name.split("_", 1)[1] if "_" in old_path.name else old_path.name
            new_path = old_path.with_name(f"{new_index:03d}_{suffix}")
            staged.append((old_path, new_path))
            item[field] = str(new_path.relative_to(ROOT)).replace("\\", "/")
            old_paths.add(old_path.resolve())
            new_paths.add(new_path.resolve())
        previews = []
        for value in item.get("preview_paths") or []:
            old_path = ROOT / value
            if not old_path.exists():
                raise FileNotFoundError(f"missing preview: {old_path}")
            suffix = old_path.name.split("_", 1)[1] if "_" in old_path.name else old_path.name
            new_path = old_path.with_name(f"{new_index:03d}_{suffix}")
            staged.append((old_path, new_path))
            previews.append(str(new_path.relative_to(ROOT)).replace("\\", "/"))
            old_paths.add(old_path.resolve())
            new_paths.add(new_path.resolve())
        item["preview_paths"] = previews

    for old_path, new_path in staged:
        if old_path.resolve() != new_path.resolve():
            new_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old_path, new_path)
    save_manifest(items)
    for old_path in old_paths - new_paths:
        if SAMPLES.resolve() not in old_path.parents:
            raise RuntimeError(f"refusing to remove path outside samples: {old_path}")
        if old_path.exists():
            old_path.unlink()
    export_csv(items)
    build_catalog()
    print("normalized:", dict(Counter(item["category"] for item in items)))


def remove_samples(sample_ids: set[str]) -> None:
    items = load_manifest()
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    for item in items:
        if item.get("id") in sample_ids:
            removed.append(item)
        else:
            kept.append(item)
    if not removed:
        raise RuntimeError("no matching samples found")
    for item in removed:
        paths = []
        for field in ("raw_path", "original_path"):
            if item.get(field):
                paths.append(ROOT / item[field])
        paths.extend(ROOT / value for value in item.get("preview_paths") or [])
        for path in paths:
            resolved = path.resolve()
            if SAMPLES.resolve() not in resolved.parents:
                raise RuntimeError(f"refusing to remove path outside samples: {resolved}")
            if resolved.exists():
                resolved.unlink()
    save_manifest(kept)
    print("removed:", len(removed))
    print("remaining:", dict(Counter(item["category"] for item in kept)))


def validate_manifest() -> None:
    items = load_manifest()
    errors: list[str] = []
    counts = Counter(item.get("category") for item in items)
    for category, meta in CATEGORY_META.items():
        if counts[category] < 100:
            errors.append(f"{category}: only {counts[category]} samples")
    id_counts = Counter(item.get("id") for item in items)
    errors.extend(f"duplicate id: {sample_id}" for sample_id, count in id_counts.items() if count != 1)
    for category in CATEGORY_META:
        indices = sorted(
            int(item.get("index", 0)) for item in items if item.get("category") == category
        )
        expected = list(range(1, len(indices) + 1))
        if indices != expected:
            errors.append(f"{category}: indices are not contiguous from 1")

    for item in items:
        sample_id = item.get("id", "<missing>")
        if not item.get("source_page") or not item.get("image_url"):
            errors.append(f"{sample_id}: missing source metadata")
        for field in ("raw_path", "original_path"):
            value = item.get(field)
            if not value:
                continue
            path = ROOT / value
            if not path.exists():
                errors.append(f"{sample_id}: missing {field} {value}")
                continue
            try:
                with Image.open(path) as image:
                    image.verify()
            except Exception as exc:
                errors.append(f"{sample_id}: invalid {field}: {exc}")
        for value in item.get("preview_paths") or []:
            path = ROOT / value
            if not path.exists():
                errors.append(f"{sample_id}: missing preview {value}")
                continue
            try:
                with Image.open(path) as image:
                    image.verify()
            except Exception as exc:
                errors.append(f"{sample_id}: invalid preview: {exc}")
        if item.get("category") == "name-logo":
            try:
                with Image.open(ROOT / item["raw_path"]) as image:
                    alpha_ok, alpha_ratio = logo_has_transparency(image)
                    if not alpha_ok:
                        errors.append(f"{sample_id}: logo has insufficient transparency")
                    if abs(float(item.get("alpha_ratio", 0)) - alpha_ratio) > 0.08:
                        errors.append(f"{sample_id}: stored alpha ratio is inconsistent")
            except Exception as exc:
                errors.append(f"{sample_id}: cannot validate logo alpha: {exc}")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(dict(counts), ensure_ascii=False, indent=2))
    print("validation: ok")


def export_csv(items: list[dict[str, Any]]) -> None:
    path = SAMPLES / "samples.csv"
    fields = [
        "id", "index", "category", "category_label", "target", "title", "author",
        "source_page", "image_url", "raw_path", "original_path", "preview_paths",
        "original_width", "original_height", "original_ratio", "alpha_ratio",
        "derivation", "tags", "query", "collected_at",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in items:
            row = {key: item.get(key, "") for key in fields}
            row["preview_paths"] = " | ".join(item.get("preview_paths") or [])
            row["tags"] = " | ".join(item.get("tags") or [])
            writer.writerow(row)


def build_catalog() -> None:
    ensure_dirs()
    items = load_manifest()
    export_csv(items)
    data_json = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    category_json = json.dumps(CATEGORY_META, ensure_ascii=False, separators=(",", ":"))
    catalog_html = CATALOG_TEMPLATE.replace("__CATEGORY_META__", category_json).replace("__DATA__", data_json)
    CATALOG.write_text(catalog_html, encoding="utf-8")
    print(CATALOG)


CATALOG_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>B站虚拟主播美工素材样本库</title>
  <style>
    :root {
      --ink: #10253f;
      --muted: #5d6b7a;
      --paper: #f7f9fb;
      --panel: #ffffff;
      --line: #ccd8e3;
      --accent: #0b7a75;
      --accent-2: #c94b3c;
      --focus: #efb43c;
      --shadow: 0 8px 24px rgba(24, 48, 73, .09);
      --radius: 8px;
      font-family: "Microsoft YaHei", "Noto Sans SC", system-ui, sans-serif;
    }
    * { box-sizing: border-box; }
    html { background: var(--paper); color: var(--ink); }
    body { margin: 0; line-height: 1.5; }
    button, input, select { font: inherit; }
    button { cursor: pointer; }
    :focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
    .skip { position: absolute; left: 12px; top: -60px; background: var(--ink); color: white; padding: 10px 14px; z-index: 20; }
    .skip:focus { top: 12px; }
    header {
      position: sticky; top: 0; z-index: 10;
      background: rgba(247, 249, 251, .96);
      border-bottom: 1px solid var(--line);
      backdrop-filter: blur(12px);
    }
    .header-inner, main { width: min(1480px, calc(100% - 32px)); margin: 0 auto; min-width: 0; }
    .header-inner { padding: 16px 0 12px; }
    .topline { display: flex; flex-wrap: wrap; gap: 16px; align-items: end; justify-content: space-between; }
    .topline > * { min-width: 0; max-width: 100%; }
    h1 { margin: 0; font: 700 clamp(22px, 2.5vw, 32px)/1.15 Georgia, "Songti SC", serif; letter-spacing: 0; }
    .subtitle { margin: 5px 0 0; color: var(--muted); font-size: 14px; }
    .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-width: 0; max-width: 100%; }
    .control {
      min-height: 44px; border: 1px solid var(--line); border-radius: 6px;
      background: var(--panel); color: var(--ink); padding: 9px 12px;
    }
    .control[aria-pressed="true"], .tab[aria-selected="true"] {
      background: var(--ink); color: white; border-color: var(--ink);
    }
    .button-primary { background: var(--accent); color: white; border-color: var(--accent); }
    .button-danger { color: var(--accent-2); }
    .tabs { display: flex; gap: 6px; max-width: 100%; overflow-x: auto; padding: 12px 0 2px; scrollbar-width: thin; }
    .tab { white-space: nowrap; min-height: 42px; padding: 8px 13px; }
    main { padding: 20px 0 70px; }
    .summary { display: grid; grid-template-columns: repeat(4, minmax(120px, 1fr)); gap: 1px; border: 1px solid var(--line); background: var(--line); border-radius: var(--radius); overflow: hidden; margin-bottom: 16px; }
    .stat { background: var(--panel); padding: 14px 16px; }
    .stat b { display: block; font: 700 22px/1.1 Georgia, serif; }
    .stat span { color: var(--muted); font-size: 13px; }
    .filters { display: grid; grid-template-columns: minmax(220px, 2fr) repeat(2, minmax(150px, 1fr)); gap: 10px; margin-bottom: 12px; }
    .filters label { display: grid; gap: 4px; min-width: 0; color: var(--muted); font-size: 12px; }
    .filters input, .filters select { width: 100%; min-width: 0; min-height: 44px; border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; background: white; color: var(--ink); }
    .statusline { display: flex; justify-content: space-between; gap: 12px; align-items: center; margin: 12px 0 16px; color: var(--muted); font-size: 14px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
    .card {
      background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius);
      overflow: hidden; box-shadow: var(--shadow); display: grid; grid-template-rows: auto 1fr;
    }
    .card.is-kept { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent), var(--shadow); }
    .media { position: relative; aspect-ratio: 4 / 3; background: #e8eef3; overflow: hidden; }
    .media.sixteen-nine { aspect-ratio: 16 / 9; }
    .media.square { aspect-ratio: 1 / 1; }
    .media img { width: 100%; height: 100%; object-fit: contain; display: block; background: #edf2f6; }
    .media.logo img { object-fit: contain; background: #edf2f6; }
    .card-body { padding: 12px; display: grid; align-content: start; gap: 8px; }
    .card-title { margin: 0; font-size: 15px; line-height: 1.35; overflow-wrap: anywhere; }
    .meta { color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }
    .tags { display: flex; flex-wrap: wrap; gap: 5px; }
    .tag { border: 1px solid var(--line); border-radius: 999px; padding: 2px 7px; font-size: 11px; color: #344a61; background: #f5f8fa; }
    .actions { display: flex; gap: 8px; align-items: center; margin-top: 4px; }
    .keep { min-height: 40px; flex: 1; border: 1px solid var(--accent); color: var(--accent); background: white; border-radius: 6px; font-weight: 700; }
    .keep[aria-pressed="true"] { background: var(--accent); color: white; }
    .source { display: inline-flex; min-height: 40px; align-items: center; justify-content: center; padding: 7px 10px; border: 1px solid var(--line); border-radius: 6px; color: var(--ink); text-decoration: none; font-size: 13px; }
    .empty { padding: 60px 20px; text-align: center; color: var(--muted); }
    @media (max-width: 760px) {
      .header-inner, main { width: min(100% - 20px, 1480px); }
      .summary { grid-template-columns: repeat(2, 1fr); }
      .filters { grid-template-columns: 1fr; }
      .toolbar { width: 100%; }
      .toolbar .control { flex: 1 1 calc(50% - 4px); min-width: 0; white-space: normal; }
      .statusline { flex-wrap: wrap; }
      .grid { grid-template-columns: minmax(0, 1fr); gap: 10px; }
      .card { min-width: 0; }
    }
    @media (prefers-reduced-motion: no-preference) {
      .card, .control, .tab, .keep { transition: background-color .18s ease, border-color .18s ease, box-shadow .18s ease, transform .18s ease; }
      .card:hover { transform: translateY(-2px); }
    }
  </style>
</head>
<body>
  <a class="skip" href="#content">跳到样本内容</a>
  <header>
    <div class="header-inner">
      <div class="topline">
        <div>
          <h1>B站虚拟主播美工素材样本库</h1>
          <p class="subtitle">逐类筛选保留样本。封面按 4:3 审阅，周表保留 4:3 与 16:9，LOGO 仅收录透明 PNG。</p>
        </div>
        <div class="toolbar">
          <button class="control" id="selectVisible" type="button">保留当前筛选</button>
          <button class="control" id="clearAll" type="button">清空选择</button>
          <button class="control button-primary" id="exportJson" type="button">导出 JSON</button>
          <button class="control" id="exportCsv" type="button">导出 CSV</button>
        </div>
      </div>
      <nav class="tabs" role="tablist" aria-label="样本类型"></nav>
    </div>
  </header>
  <main id="content">
    <section class="summary" aria-label="样本统计">
      <div class="stat"><b id="statTotal">0</b><span>总样本</span></div>
      <div class="stat"><b id="statCategory">0</b><span>当前类型</span></div>
      <div class="stat"><b id="statVisible">0</b><span>当前筛选</span></div>
      <div class="stat"><b id="statKept">0</b><span>已保留</span></div>
    </section>
    <section class="filters" aria-label="筛选条件">
      <label>搜索标题、作者、来源或标签
        <input id="search" type="search" placeholder="例如：歌回、联动、国风、横版">
      </label>
      <label>风格/内容标签
        <select id="tagFilter"><option value="">全部标签</option></select>
      </label>
      <label>周表预览比例
        <select id="ratioFilter">
          <option value="4x3">4:3</option>
          <option value="16x9">16:9</option>
        </select>
      </label>
    </section>
    <div class="statusline">
      <span id="statusText" aria-live="polite"></span>
      <span>选择记录保存在本机浏览器中。</span>
    </div>
    <section class="grid" id="grid" aria-label="样本列表"></section>
    <div class="empty" id="empty" hidden>当前筛选没有样本。</div>
  </main>
  <script>
    const CATEGORY_META = __CATEGORY_META__;
    const DATA = __DATA__;
    const localStorageKey = "vtuber-sample-selection-v1";
    const state = {
      category: "live-cover",
      search: "",
      tag: "",
      ratio: "4x3",
      kept: new Set(JSON.parse(localStorage.getItem(localStorageKey) || "[]")),
    };
    const tabs = document.querySelector(".tabs");
    const grid = document.getElementById("grid");
    const tagFilter = document.getElementById("tagFilter");
    const ratioFilter = document.getElementById("ratioFilter");
    const search = document.getElementById("search");
    const empty = document.getElementById("empty");

    function persist() {
      localStorage.setItem(localStorageKey, JSON.stringify([...state.kept]));
    }

    function filtered() {
      const q = state.search.trim().toLowerCase();
      return DATA.filter(item => item.category === state.category)
        .filter(item => !q || [item.title, item.author, item.source_page, ...(item.tags || [])].join(" ").toLowerCase().includes(q))
        .filter(item => !state.tag || (item.tags || []).includes(state.tag));
    }

    function updateTagOptions() {
      const counts = new Map();
      DATA.filter(item => item.category === state.category).forEach(item => {
        (item.tags || []).forEach(tag => counts.set(tag, (counts.get(tag) || 0) + 1));
      });
      const current = state.tag;
      tagFilter.innerHTML = '<option value="">全部标签</option>' +
        [...counts.entries()].sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0], "zh-CN"))
          .map(([tag, count]) => `<option value="${escapeAttr(tag)}">${escapeHtml(tag)} (${count})</option>`).join("");
      tagFilter.value = [...tagFilter.options].some(option => option.value === current) ? current : "";
      state.tag = tagFilter.value;
    }

    function escapeHtml(value) {
      return String(value ?? "").replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    }
    function escapeAttr(value) { return escapeHtml(value); }

    function previewFor(item) {
      if (item.category !== "weekly-schedule") return item.preview_paths?.[0] || "";
      return state.ratio === "16x9" ? (item.preview_paths?.[1] || item.preview_paths?.[0]) : (item.preview_paths?.[0] || "");
    }

    function renderTabs() {
      tabs.innerHTML = Object.entries(CATEGORY_META).map(([key, meta]) => {
        const count = DATA.filter(item => item.category === key).length;
        return `<button class="control tab" role="tab" data-category="${key}" aria-selected="${key === state.category}" type="button">${escapeHtml(meta.label)} <span>${count}</span></button>`;
      }).join("");
    }

    function render() {
      const items = filtered();
      grid.innerHTML = items.map(item => {
        const kept = state.kept.has(item.id);
        const preview = previewFor(item);
        const mediaClass = item.category === "name-logo" ? "logo" : (item.category === "weekly-schedule" && state.ratio === "16x9" ? "sixteen-nine" : "");
        return `<article class="card ${kept ? "is-kept" : ""}" data-id="${escapeAttr(item.id)}">
          <div class="media ${mediaClass}">
            <img src="../${escapeAttr(preview)}" alt="${escapeAttr(item.category_label + "样本：" + item.title)}" loading="lazy" width="960" height="${mediaClass === "sixteen-nine" ? 540 : 720}">
          </div>
          <div class="card-body">
            <p class="meta">${escapeHtml(item.category_label)} · ${escapeHtml(item.target)} · ${escapeHtml(item.original_width)}×${escapeHtml(item.original_height)}</p>
            <h2 class="card-title">${escapeHtml(item.title || "未命名样本")}</h2>
            <p class="meta">${escapeHtml(item.author || "未知作者")}</p>
            <div class="tags">${(item.tags || []).slice(0, 7).map(tag => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}</div>
            <div class="actions">
              <button class="keep" type="button" data-keep="${escapeAttr(item.id)}" aria-pressed="${kept}">${kept ? "已保留" : "保留"}</button>
              <a class="source" href="${escapeAttr(item.source_page)}" target="_blank" rel="noreferrer">来源</a>
            </div>
          </div>
        </article>`;
      }).join("");
      empty.hidden = items.length > 0;
      document.getElementById("statTotal").textContent = DATA.length;
      document.getElementById("statCategory").textContent = DATA.filter(item => item.category === state.category).length;
      document.getElementById("statVisible").textContent = items.length;
      document.getElementById("statKept").textContent = state.kept.size;
      const meta = CATEGORY_META[state.category];
      document.getElementById("statusText").textContent = `${meta.label} · 当前 ${items.length} 条 · 已保留 ${state.kept.size} 条`;
    }

    function renderAll() {
      renderTabs();
      updateTagOptions();
      ratioFilter.hidden = state.category !== "weekly-schedule";
      render();
    }

    tabs.addEventListener("click", event => {
      const tab = event.target.closest("[data-category]");
      if (!tab) return;
      state.category = tab.dataset.category;
      state.tag = "";
      renderAll();
    });
    search.addEventListener("input", () => { state.search = search.value; render(); });
    tagFilter.addEventListener("change", () => { state.tag = tagFilter.value; render(); });
    ratioFilter.addEventListener("change", () => { state.ratio = ratioFilter.value; render(); });
    grid.addEventListener("click", event => {
      const button = event.target.closest("[data-keep]");
      if (!button) return;
      const id = button.dataset.keep;
      state.kept.has(id) ? state.kept.delete(id) : state.kept.add(id);
      persist();
      render();
      document.querySelector(`[data-keep="${CSS.escape(id)}"]`)?.focus();
    });
    document.getElementById("selectVisible").addEventListener("click", () => {
      filtered().forEach(item => state.kept.add(item.id));
      persist(); render();
    });
    document.getElementById("clearAll").addEventListener("click", () => {
      if (!state.kept.size) return;
      if (confirm(`清空全部 ${state.kept.size} 条保留记录？`)) {
        state.kept.clear(); persist(); render();
      }
    });
    function download(name, content, type) {
      const blob = new Blob([content], {type});
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = name; anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 500);
    }
    function keptItems() { return DATA.filter(item => state.kept.has(item.id)); }
    document.getElementById("exportJson").addEventListener("click", () => {
      download("selected-samples.json", JSON.stringify(keptItems(), null, 2), "application/json;charset=utf-8");
    });
    document.getElementById("exportCsv").addEventListener("click", () => {
      const rows = [["id","category","title","author","source_page","image_url","raw_path","tags"]];
      keptItems().forEach(item => rows.push([item.id,item.category,item.title,item.author,item.source_page,item.image_url,item.raw_path,(item.tags||[]).join(" | ")]));
      const csv = "\uFEFF" + rows.map(row => row.map(value => `"${String(value ?? "").replaceAll('"','""')}"`).join(",")).join("\r\n");
      download("selected-samples.csv", csv, "text/csv;charset=utf-8");
    });
    renderAll();
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("--per-category", type=int, default=100)
    collect_parser.add_argument("--mhs-signature", default="")
    collect_parser.add_argument("--mhs-time", default="")
    collect_parser.add_argument("--with-bing-logos", action="store_true")
    collect_parser.add_argument("--skip-logo-search", action="store_true")
    foriio_parser = sub.add_parser("foriio-logos")
    foriio_parser.add_argument("--per-category", type=int, default=100)
    foriio_cover_parser = sub.add_parser("foriio-covers")
    foriio_cover_parser.add_argument("--per-category", type=int, default=100)
    web_weekly_parser = sub.add_parser("web-weekly")
    web_weekly_parser.add_argument("--per-category", type=int, default=100)
    video_parser = sub.add_parser("video-covers")
    video_parser.add_argument("--per-category", type=int, default=100)
    video_parser.add_argument(
        "--categories",
        nargs="+",
        choices=["song-cover", "clip-cover", "weekly-schedule"],
        default=["song-cover", "clip-cover"],
    )
    remove_parser = sub.add_parser("remove")
    remove_parser.add_argument("--ids", nargs="+", required=True)
    sub.add_parser("normalize")
    sub.add_parser("validate")
    sub.add_parser("catalog")
    sub.add_parser("stats")
    args = parser.parse_args()

    if args.command == "collect":
        collect(
            args.per_category,
            args.mhs_signature,
            args.mhs_time,
            args.with_bing_logos,
            not args.skip_logo_search,
        )
    elif args.command == "foriio-logos":
        ensure_dirs()
        items = load_manifest()
        s = session()
        collect_foriio_logos(s, items, args.per_category)
        print("final:", Counter(item["category"] for item in items))
    elif args.command == "foriio-covers":
        ensure_dirs()
        items = load_manifest()
        s = session()
        collect_foriio_covers(s, items, args.per_category)
        print("final:", Counter(item["category"] for item in items))
    elif args.command == "web-weekly":
        ensure_dirs()
        items = load_manifest()
        s = session()
        collect_web_weekly(s, items, args.per_category)
        print("final:", Counter(item["category"] for item in items))
    elif args.command == "video-covers":
        ensure_dirs()
        items = load_manifest()
        s = session()
        bili_anon_cookies(s)
        collect_video_categories(s, items, args.per_category, tuple(args.categories))
        print("final:", Counter(item["category"] for item in items))
    elif args.command == "remove":
        remove_samples(set(args.ids))
    elif args.command == "normalize":
        normalize_manifest()
    elif args.command == "validate":
        validate_manifest()
    elif args.command == "catalog":
        build_catalog()
    elif args.command == "stats":
        items = load_manifest()
        print(json.dumps(dict(Counter(item["category"] for item in items)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
