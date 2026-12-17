"""Only public GETs to the verified Chutes origin. No credential inputs."""
import json
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

from .storage import now

BASE = "https://api.chutes.ai"
LIMIT = 64 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def delay(value):
    if not value:
        return 2
    try:
        return max(1, int(value))
    except ValueError:
        try:
            return max(1, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return 2


def fetch(path):
    req = Request(BASE + path, headers={"Accept": "application/json",
                                        "User-Agent": "ChutesObservatory/0.2"})
    opener = build_opener(NoRedirect)
    for attempt in range(3):
        try:
            with opener.open(req, timeout=30) as reply:
                raw = reply.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise ValueError("Response exceeds 64 MiB")
                return raw
        except HTTPError as exc:
            wait = max(2 ** attempt, delay(exc.headers.get("Retry-After")))
            if attempt == 2 or exc.code not in (429, 502, 503, 504) or wait > 60:
                raise
            time.sleep(wait)


def collect(get=fetch, audit=True, miner=None):
    entries = {}

    def read(path, kind, fields):
        if entries and get is fetch:
            time.sleep(1)
        raw = get(path)
        data = json.loads(raw)
        if not isinstance(data, kind):
            raise ValueError("Unexpected type at " + path)
        for record in data if kind is list else [data]:
            if not isinstance(record, dict) or not fields <= record.keys():
                raise ValueError("Missing required fields at " + path)
        entries[path] = (now(), raw)
        return data

    read("/chutes/utilization", list, {"chute_id", "target_count", "active_instance_count"})
    read("/miner/scores", dict, {"raw_values", "final_scores"})
    read("/miner/metagraph", list, {"hotkey", "node_id", "netuid"})
    read("/bounties/", list, {"chute_id", "bounty_amount"})
    read("/miner/stats?per_chute=true", dict, {"past_hour", "past_day", "all"})
    ids = set()
    total = None
    for page in range(1, 101):
        data = read(f"/chutes/?limit=100&page={page}", dict, {"total", "items", "page"})
        if total is None:
            total = data["total"]
        if data["page"] != page or total != data["total"] or not isinstance(data["items"], list):
            raise ValueError("Catalog changed during pagination")
        for item in data["items"]:
            if item["chute_id"] in ids:
                raise ValueError("Duplicate chute across pages")
            ids.add(item["chute_id"])
        if len(ids) == total:
            break
        if not data["items"] or len(ids) > total:
            raise ValueError("Incomplete catalog")
    else:
        raise ValueError("Pagination safety limit reached")

    if audit:
        index = read("/audit/", list, {"path", "block", "start_time", "end_time", "hotkey"})
        validators = [x for x in index if x["path"].startswith("audit/validator/")
                      and x["path"].endswith(".json")]
        if not validators:
            raise ValueError("No validator report in index")
        latest = max(validators, key=lambda x: (x["end_time"], int(x["block"])))

        def download(row, fields):
            return read("/audit/download?" + urlencode({"path": row["path"]}), dict, fields)

        download(latest, {"instance_audit", "compute_history"})
        if miner:
            matches = [x for x in index if x["path"].startswith("audit/miner/")
                       and x["hotkey"] == miner and x["end_time"] == latest["end_time"]
                       and x["start_time"] == latest["start_time"] and x["path"].endswith(".json")]
            if not matches:
                raise ValueError("No same-window miner report")
            report = download(max(matches, key=lambda x: int(x["block"])),
                              {"deployment_audit", "miner_hotkey"})
            if report["miner_hotkey"] != miner:
                raise ValueError("Report identity mismatch")
    return entries
