import argparse
import json
import os
import sys
from pathlib import Path

from .collect import collect
from .chain import finney
from .report import summarize
from .storage import load, now, save


def main():
    parser = argparse.ArgumentParser(description="Read-only Chutes Observatory")
    parser.add_argument("--db", default=os.getenv("DATABASE_URL", "sqlite:///./observatory.db"))
    commands = parser.add_subparsers(dest="action", required=True)
    live = commands.add_parser("collect")
    mode = live.add_mutually_exclusive_group()
    mode.add_argument("--no-audit", action="store_true")
    mode.add_argument("--miner", help="public SS58 hotkey only")
    live.add_argument("--block", type=int, help="known finalized Finney height")
    commands.add_parser("report").add_argument("--batch")
    commands.add_parser("replay").add_argument("file", type=Path)
    args = parser.parse_args()
    if args.action == "report":
        batch, data = load(args.db, args.batch)
    else:
        if args.action == "replay":
            if not args.db.startswith("sqlite:///"):
                raise ValueError("Replay requires a separate SQLite database")
            fixture = json.loads(args.file.read_text(encoding="utf-8"))
            batch = "replay:" + fixture["id"]
            entries = {key: (fixture["date"], json.dumps(value, allow_nan=False).encode())
                       for key, value in fixture["responses"].items()}
        else:
            batch = now()
            entries = collect(audit=not args.no_audit, miner=args.miner)
            if args.block is not None:
                entries.update(finney(args.block))
        summarize({p: json.loads(raw) for p, (_, raw) in entries.items()})
        save(args.db, batch, entries)
        batch, data = load(args.db, batch)
    print(json.dumps({"batch": batch, **summarize(data)}, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Observation failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        sys.exit(1)
