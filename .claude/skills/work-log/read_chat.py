"""Print this chat's messages for a range of days: every message the user typed, and Claude's final reply to each.

python read_chat.py [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--max-reply N] [--session ID]

Dates are local and inclusive. Default: today only. It reads the saved transcript, so it also covers messages
from before a long chat was summarised. Only reads, never writes.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--since", type=date.fromisoformat, default=date.today())
ap.add_argument("--until", type=date.fromisoformat, default=date.today())
ap.add_argument("--max-reply", type=int, default=2500, help="cut Claude's replies to this many characters")
ap.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID"))
args = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

if not args.session:
    sys.exit("No chat ID found (CLAUDE_CODE_SESSION_ID is not set). Pass --session.")
files = list((Path.home() / ".claude" / "projects").glob(f"*/{args.session}.jsonl"))
if len(files) != 1:
    sys.exit(f"Expected one transcript for {args.session}, found {len(files)}: {[str(f) for f in files]}")


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


turns = []      # [time, user message, last text Claude wrote before the next user message]
first = None
for line in open(files[0], encoding="utf-8"):
    try:
        d = json.loads(line)
    except json.JSONDecodeError:
        continue        # the last line can be half written while the chat is running
    if d.get("type") not in ("user", "assistant") or d.get("isSidechain") or d.get("isMeta") or d.get("isCompactSummary"):
        continue
    text = text_of(d["message"]["content"])
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
    if not text:
        continue
    when = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
    first = first or when
    if d["type"] == "user":
        turns.append([when, text, ""])
    elif turns:
        turns[-1][2] = text

shown = [t for t in turns if args.since <= t[0].date() <= args.until]
print(f"Chat {args.session}, started {first:%Y-%m-%d %H:%M}. {len(shown)} messages from {args.since} to {args.until}.")
day = None
for when, user, reply in shown:
    if when.date() != day:
        day = when.date()
        print(f"\n######## {day}")
    if len(reply) > args.max_reply:
        reply = reply[:args.max_reply] + " [...cut]"
    print(f"\n--- {when:%H:%M} USER\n{user}\n--- CLAUDE\n{reply or '(no reply yet)'}")
