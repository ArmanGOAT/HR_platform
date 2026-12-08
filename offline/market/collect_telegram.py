"""Collect vacancy posts from public Telegram channels into JSONL, contacts stripped.

Run from the repo root:  python offline/market/collect_telegram.py
Never prints or logs post text or any contact value.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contacts import clean_text  # noqa: E402

COLLECTOR_VERSION = "1"
DEFAULT_CHANNELS = ["uzdev_jobs", "itmarket_uz"]
HASHTAG_RE = re.compile(r"#\w+")
PROGRESS_EVERY = 500
TME_PREFIXES = ("tg://", "https://t.me/", "http://t.me/", "t.me/", "telegram.me")


def load_env(path: str = ".env") -> None:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())


def extract_hashtags(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for tag in HASHTAG_RE.findall(text):
        seen.setdefault(tag.lower())
    return list(seen)


def last_saved_id(path: Path) -> int:
    if not path.exists():
        return 0
    best = 0
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                best = max(best, int(json.loads(line)["id"]))
            except (ValueError, KeyError, TypeError):
                continue  # half-written line after an interrupted run
    return best


def ensure_trailing_newline(path: Path) -> None:
    """Terminate a half-written last line so the next record starts on its own line."""
    if not path.exists() or path.stat().st_size == 0:
        return
    with path.open("rb") as f:
        f.seek(-1, os.SEEK_END)
        ends_with_newline = f.read(1) == b"\n"
    if not ends_with_newline:
        with path.open("a", encoding="utf-8") as f:
            f.write("\n")


def contact_spans(msg) -> list[tuple[int, int]]:
    """Entities that can hide a contact behind ordinary words, as (offset, length)."""
    from telethon.tl.types import (InputMessageEntityMentionName, MessageEntityMentionName,
                                   MessageEntityTextUrl)
    spans = []
    for ent in msg.entities or []:
        if isinstance(ent, (MessageEntityMentionName, InputMessageEntityMentionName)):
            spans.append((ent.offset, ent.length))
        elif isinstance(ent, MessageEntityTextUrl) and (ent.url or "").lower().startswith(TME_PREFIXES):
            spans.append((ent.offset, ent.length))
    return spans


def build_record(channel: str, msg, text: str) -> dict:
    return {
        "channel": channel,
        "id": msg.id,
        "date": msg.date.astimezone(timezone.utc).isoformat(),
        "text": text,
        "hashtags": extract_hashtags(text),
        "has_media": msg.media is not None,
        "forwarded": msg.fwd_from is not None,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "collector_version": COLLECTOR_VERSION,
    }


def collect_channel(client, channel: str, out_dir: Path, limit: int | None) -> dict:
    from telethon.tl.types import MessageService

    path = out_dir / f"{channel}.jsonl"
    stats = {"saved": 0, "skipped": 0, "replacements": Counter(), "first": None, "last": None,
             "interrupted": False}
    min_id = last_saved_id(path)
    print(f"[{channel}] continuing after post id {min_id}", flush=True)
    ensure_trailing_newline(path)
    try:
        with path.open("a", encoding="utf-8") as out:
            for msg in client.iter_messages(channel, min_id=min_id, reverse=True, wait_time=1):
                if isinstance(msg, MessageService) or not msg.message:
                    stats["skipped"] += 1
                    continue
                text, counts = clean_text(msg.message, contact_spans(msg))
                out.write(json.dumps(build_record(channel, msg, text), ensure_ascii=False) + "\n")
                out.flush()
                stats["saved"] += 1
                stats["replacements"].update(counts)
                day = msg.date.date().isoformat()
                stats["first"] = stats["first"] or day
                stats["last"] = day
                if stats["saved"] % PROGRESS_EVERY == 0:
                    print(f"[{channel}] saved {stats['saved']}", flush=True)
                if limit and stats["saved"] >= limit:
                    break
    except KeyboardInterrupt:
        stats["interrupted"] = True
    return stats


def print_summary(channel: str, stats: dict) -> None:
    rep = ", ".join(f"{k}={v}" for k, v in sorted(stats["replacements"].items())) or "none"
    note = " (interrupted)" if stats["interrupted"] else ""
    print(f"[{channel}] new posts saved: {stats['saved']}{note}\n"
          f"[{channel}] skipped without text: {stats['skipped']}\n"
          f"[{channel}] replacements: {rep}\n"
          f"[{channel}] date range: {stats['first'] or '-'} .. {stats['last'] or '-'}", flush=True)


def run(channels: list[str], out_dir: Path, limit: int | None) -> None:
    from telethon.sync import TelegramClient

    load_env()
    api_id, api_hash = int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"]
    out_dir.mkdir(parents=True, exist_ok=True)
    # "session" reuses the existing session.session in the repo root.
    with TelegramClient("session", api_id, api_hash, flood_sleep_threshold=600) as client:
        for channel in channels:
            try:
                stats = collect_channel(client, channel, out_dir, limit)
            except Exception as e:  # report the type only, never message content
                print(f"[{channel}] failed: {type(e).__name__}", flush=True)
                continue
            print_summary(channel, stats)
            if stats["interrupted"]:
                break


def main() -> None:
    p = argparse.ArgumentParser(description="Collect IT vacancy posts from public Telegram channels.")
    p.add_argument("--channels", nargs="+", default=DEFAULT_CHANNELS, help="channel usernames")
    p.add_argument("--out", default="data/market/raw", help="output directory")
    p.add_argument("--limit", type=int, default=None, help="max new posts per channel (test runs)")
    args = p.parse_args()
    run(args.channels, Path(args.out), args.limit)


if __name__ == "__main__":
    main()
