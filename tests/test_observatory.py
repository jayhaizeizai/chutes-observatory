"""Trimmed real responses for replay. Other values are synthetic test cases only."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from observatory.chain import snapshot
from observatory.collect import collect, fetch
from observatory.report import summarize
from observatory.storage import load, save


class Tests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).resolve().parents[1] / "examples/partial.json"
        self.data = json.loads(fixture.read_text(encoding="utf-8"))["responses"]
        self.audit = next(v for p,v in self.data.items() if p.startswith("/audit/download"))
        self.row = self.audit["instance_audit"][0]

    def test_string_uid(self):
        r = summarize(self.data)
        self.assertEqual(r["audit"]["mirror_matches"], 1)
        self.assertIsNone(r["audit"]["chain_matches"])

    def test_active_is_not_total(self):
        r = summarize(self.data)
        self.assertEqual(r["active_gap_without_total_gap"], 1)
        self.assertEqual(r["top_by_total_gap"], [])

    def test_missing_capacity_is_unknown(self):
        self.data["/chutes/utilization"][0].pop("total_instance_count")
        r = summarize(self.data)
        self.assertEqual(r["active_gap_without_total_gap"], 0)
        self.assertFalse(r["top_by_total_gap"])

    def test_no_uid_only_match(self):
        self.row["miner_hotkey"] = "other"
        self.assertEqual(summarize(self.data)["audit"]["mirror_matches"], 0)

    def test_missing_instance_id(self):
        self.data["/audit/download?test"] = {
            "miner_hotkey": self.row["miner_hotkey"],
            "deployment_audit": [self.row, {"instance_id": None}]}
        a = summarize(self.data)["audit"]
        self.assertEqual((a["miner_rows"], a["deployment_matches"], a["missing_instance_id"]), (2,1,1))

    def test_storage_replay_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "test.db"
            url = "sqlite:///" + db.as_posix()
            entry = {"a": ("t", b"[]")}
            save(url, "1", entry)
            save(url, "1", entry)
            save(url, "2", entry)
            with self.assertRaises(ValueError):
                save(url, "1", {"b": ("t", b"[1]"), "a": ("t", b"[2]")})
            self.assertEqual(load(url,"1")[1], {"a":[]})
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM payloads").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM observations").fetchone()[0], 2)
            con.execute("UPDATE payloads SET body='{}'")
            con.commit()
            con.close()
            with self.assertRaises(ValueError):
                load(url, "2")

    def test_pagination(self):
        self.data["/miner/scores"]["raw_values"] = {}
        self.data["/miner/stats?per_chute=true"] = dict(past_hour={}, past_day={}, all={})
        first = "/chutes/?limit=1000&page=0"
        second = "/chutes/?limit=1&page=1"
        for page, path in enumerate((first, second)):
            self.data[path] = {
                "items":[{"chute_id":str(page)}], "total":2, "page":page, "limit":1}
        def get(path):
            return json.dumps(self.data[path]).encode()
        self.assertEqual(len(collect(get, audit=False)), 7)
        self.data[second]["items"][0]["chute_id"] = "0"
        with self.assertRaisesRegex(ValueError, "after 2 attempts"):
            collect(get, audit=False)

    def test_duplicate_restarts_without_stale_pages(self):
        self.data["/miner/scores"]["raw_values"] = {}
        self.data["/miner/stats?per_chute=true"] = dict(past_hour={}, past_day={}, all={})
        first = "/chutes/?limit=1000&page=0"
        calls = []
        def get(path):
            if not path.startswith("/chutes/?"):
                return json.dumps(self.data[path]).encode()
            calls.append(path)
            page = int(path.split("=")[-1])
            ids = ["old"] if len(calls) < 3 else ["new", "other"]
            return json.dumps(dict(total=2, page=page, items=[{"chute_id": i} for i in ids])).encode()
        entries = collect(get, audit=False)
        self.assertEqual(calls, [first, "/chutes/?limit=1000&page=1", first])
        self.assertNotIn(calls[1], entries)
        self.assertEqual(json.loads(entries[first][1])["items"][0]["chute_id"], "new")

    def test_schema_change(self):
        with self.assertRaises(ValueError):
            collect(lambda path: b'[{}]')

    def test_audit_window(self):
        from urllib.parse import urlencode
        self.data["/miner/scores"]["raw_values"] = {}
        self.data["/miner/stats?per_chute=true"] = dict(past_hour={}, past_day={}, all={})
        self.data["/chutes/?limit=1000&page=0"] = {"items": [], "page":0, "total":0}
        common = {"block": 1, "start_time": "01", "end_time": "02"}
        addr = self.row["miner_hotkey"]
        a = dict(common, hotkey="v", path="audit/validator/v/1.json")
        b = dict(common, hotkey=addr, path="audit/miner/m/1.json")
        self.data["/audit/"] = [a,b,dict(b, block=2, end_time="03", path="audit/miner/m/2.json")]
        self.data["/audit/download?" + urlencode({"path": a["path"]})] = dict(self.audit, compute_history=[])
        self.data["/audit/download?" + urlencode({"path": b["path"]})] = dict(miner_hotkey=addr, deployment_audit=[self.row])
        entries = collect(lambda p: json.dumps(self.data[p]).encode(), miner=addr)
        report = summarize({p: json.loads(raw) for p, (_, raw) in entries.items()})
        self.assertEqual(report["audit"]["deployment_matches"], 1)

    @patch("observatory.collect.time.sleep")
    @patch("observatory.collect.build_opener")
    def test_retry(self, opener, sleep):
        err = HTTPError("test",429,"slow",{"Retry-After":"9"},None)
        response = opener.return_value.open
        response.side_effect = [err, err, err]
        with self.assertRaises(HTTPError):
            fetch("/miner/scores")
        self.assertEqual(response.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        sleep.assert_called_with(9)

    def test_chain_same_block(self):
        client = Mock()
        client.get_block_hash.return_value = "hash"
        client.neurons_lite.return_value = [NS(uid=194,hotkey=self.row["miner_hotkey"],
                                                incentive=0, emission=0)]
        client.get_subnet_price.return_value = NS(rao=2)
        client.recycle.return_value = NS(rao=3)
        self.data["chain:finney:64"] = json.loads(snapshot(client, 1)["chain:finney:64"][1])
        self.assertEqual(summarize(self.data)["audit"]["chain_matches"], 1)
        for call in (client.neurons_lite, client.recycle, client.get_subnet_price):
            call.assert_called_once_with(netuid=64, block=1)
        client.get_block_hash.side_effect = ["a","b"]
        with self.assertRaises(ValueError):
            snapshot(client,1)
