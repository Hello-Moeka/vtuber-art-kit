"""Select visual references and recall delivered designs for a character."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


INDEX = Path(__file__).resolve().parents[1] / "references" / "design-cards.jsonl"
MODES = ("live-cover", "clip-cover", "song-cover", "weekly-schedule", "name-logo")
VISUAL = ("layout", "palette", "type", "background", "technique", "mood")


def character_folder(character):
    stable = unicodedata.normalize("NFKC", character).strip().casefold()
    if not stable:
        raise ValueError("Character ID is empty")
    configured = os.getenv("VTUBER_ART_HISTORY_DIR")
    root = Path(configured) if configured else Path.home() / ".codex" / "vtuber-art-history"
    return root / hashlib.sha256(stable.encode()).hexdigest()[:24]


def recent(args):
    folder = character_folder(args.character) / args.mode
    records = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")]
    if records:
        return sorted(records, key=lambda r: r["recorded_at"], reverse=True)[:3]
    path = args.legacy_history or Path("history.json")
    if not path.is_file():
        return []
    legacy = json.loads(path.read_text(encoding="utf-8-sig"))
    if legacy.get("character") != args.character:
        return []
    field = {"live-cover": "last_layout", "weekly-schedule": "last_weekday", "name-logo": "last_logo"}.get(args.mode)
    if not field or not legacy.get(field):
        return []
    return [dict(character=args.character, layout=legacy[field], sample_ids=[], legacy=True)]


def select(rows, args, history):
    candidates = [r for r in rows if r["mode"] == args.mode and r["usage"] == "design"
                  and (not args.pool or r["pool"] == args.pool)
                  and (not args.subclass or r["subclass"] == args.subclass)]
    seen_ids = {key for h in history for key in h["sample_ids"]}
    terms = [t.casefold() for t in args.terms]

    def score(card):
        description = " ".join(card[k] for k in VISUAL).casefold()
        return sum(3 if t in description else int(t in card["search_title"].casefold()) for t in terms)

    seed = "|".join([args.character, args.mode, *terms])
    def priority(card):
        relevance = score(card)
        tie = hashlib.sha256(f"{seed}|{card['id']}".encode()).digest()
        return (relevance > 0, card["id"] not in seen_ids, relevance, card["layout"] not in layouts, tie)

    selected = []
    layouts = set()
    while candidates and len(selected) < args.limit:
        best = max(candidates, key=priority)
        candidates.remove(best)
        layouts.add(best["layout"])
        item = {k: best[k] for k in ("id", "pool", "subclass", *VISUAL, "caution")}
        searchable = " ".join(best[k] for k in (*VISUAL, "search_title")).casefold()
        item["matched_terms"] = [t for t in terms if t in searchable]
        selected.append(item)
    return selected


def record(args, rows):
    if args.mode in ("clip-cover", "song-cover"):
        from inspect_output import verify_cover_master
        verify_cover_master(args.api_dir or args.delivery.parent, args.delivery, args.request_size, allow_generation=args.allow_generation)
    chosen = {r["id"]: r for r in rows if r["mode"] == args.mode and r["usage"] == "design"}
    if any(i not in chosen for i in args.ids):
        raise ValueError("Sample ID does not belong to this mode's usable cards")
    signature = hashlib.sha256(args.delivery.read_bytes()).hexdigest()
    folder = character_folder(args.character) / args.mode
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (signature[:32] + ".json")
    event = dict(character=args.character, mode=args.mode, layout=args.layout, title_position=args.title_position,
                 palette=args.palette, sample_ids=list(dict.fromkeys(args.ids)),
                 pools=sorted({chosen[i]["pool"] for i in args.ids}),
                 recorded_at=datetime.now(timezone.utc).isoformat())
    if target.is_file():
        return json.loads(target.read_text(encoding="utf-8"))
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as tmp:
        json.dump(event, tmp, ensure_ascii=False, indent=2)
    try:
        # Publish a complete file once, even if two deliveries finish concurrently.
        try:
            if os.name == "nt":
                os.rename(tmp.name, target)  # Windows refuses to replace an existing target.
            else:
                os.link(tmp.name, target)
        except FileExistsError:
            return json.loads(target.read_text(encoding="utf-8"))
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pick = commands.add_parser("pick")
    saved = commands.add_parser("record")
    for sub in (pick, saved):
        sub.add_argument("--character", required=True)
        sub.add_argument("--mode", choices=MODES, required=True)
    pick.add_argument("--pool")
    pick.add_argument("--subclass")
    pick.add_argument("--terms", "--query", nargs="*", default=[], dest="terms")
    pick.add_argument("--limit", type=int, choices=range(1, 21), default=6)
    pick.add_argument("--legacy-history", type=Path)
    saved.add_argument("--delivery", type=Path, required=True)
    saved.add_argument("--api-dir", type=Path, help="Original API directory when the master was copied for delivery")
    saved.add_argument("--request-size", default="1440x1080", help="Explicitly requested master size")
    saved.add_argument("--allow-generation", action="store_true", help="Allow text-to-image masters generated without an input reference")
    saved.add_argument("--layout", required=True)
    saved.add_argument("--title-position", required=True)
    saved.add_argument("--palette", required=True)
    saved.add_argument("--ids", nargs="*", default=[])
    args = parser.parse_args()
    try:
        rows = [json.loads(s) for s in INDEX.read_text(encoding="utf-8").splitlines() if s]
        if args.command == "pick":
            history = recent(args)
            result = dict(recent=history, candidates=select(rows, args, history))
        else:
            result = record(args, rows)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
