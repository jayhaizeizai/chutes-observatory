"""Match only within one capture. Counts are not income estimates."""


def identity(uid, hotkey):
    value = str(uid)
    if not value.isascii() or not value.isdecimal() or not isinstance(hotkey, str) or not hotkey:
        return None
    return int(value), hotkey


def present(rows, key):
    return {x for row in rows if (x := identity(row.get(key), row.get("hotkey"))) is not None}


def summarize(data):
    mirror = [r for r in data["/miner/metagraph"] if r["netuid"] == 64]
    keys = present(mirror, "node_id")
    scores = data["/miner/scores"]["final_scores"]
    if not isinstance(scores, dict):
        raise ValueError("Unexpected score structure")
    models = {x["chute_id"]: x for p, d in data.items() if p.startswith("/chutes/?")
              for x in d["items"]}
    bounties = {r["chute_id"]: r["bounty_amount"] for r in data["/bounties/"]}
    capacities = []
    for r in data["/chutes/utilization"]:
        cid = r["chute_id"]
        model = models.get(cid, {})
        spec = model.get("node_selector") or {}
        target, active, total = r["target_count"], r["active_instance_count"], r.get("total_instance_count")
        def gap(count):
            if all(type(n) is int and n >= 0 for n in (target, count)):
                return max(0, target - count)
            return None
        capacities.append({"chute_id": cid, "name": r.get("name"), "timestamp": r.get("timestamp"),
                           "active": active, "total": total, "target": target,
                           "active_gap": gap(active), "total_gap": gap(total),
                           "scale_allowance": r.get("scale_allowance"),
                           "utilization_5m": r.get("utilization_5m"),
                           "gpu_count_required": spec.get("gpu_count"),
                           "supported_gpus": model.get("supported_gpus"),
                           "catalog_multiplier": model.get("effective_compute_multiplier"),
                           "bounty_amount": bounties.get(cid)})
    result = {"catalog_count": len(models), "mirror_rows": len(mirror),
              "score_keys": len(scores), "scores_in_mirror": len(set(scores) & {k for _, k in keys}),
              "capacity_rows": len(capacities),
              "top_by_total_gap": sorted((c for c in capacities if c["total_gap"]),
                                         key=lambda c: -c["total_gap"])[:10],
              "active_gap_without_total_gap": sum(bool(c["active_gap"]) and c["total_gap"] == 0
                                                  for c in capacities),
              "chain": None, "audit": None}
    chain = data.get("chain:finney:64")
    if chain:
        onchain = present(chain["neurons"], "uid")
        result["chain"] = {**{k: v for k, v in chain.items() if k != "neurons"},
                           "identities": len(onchain), "mirror_matches": len(onchain & keys)}
    reports = [v for p, v in data.items() if p.startswith("/audit/download?")]
    validator = next((x for x in reports if "instance_audit" in x), None)
    if validator is not None:
        rows = validator["instance_audit"]
        ids = [identity(x.get("miner_uid"), x.get("miner_hotkey")) for x in rows]
        audit = {"rows": len(rows), "mirror_matches": sum(i in keys for i in ids),
                 "missing_identity": ids.count(None),
                 "scored_rows": sum(x.get("miner_hotkey") in scores for x in rows),
                 "chain_matches": sum(i in onchain for i in ids) if chain else None}
        result["audit"] = audit
        known = {(x["instance_id"], x["chute_id"], x["miner_hotkey"]) for x in rows
                 if x.get("instance_id") and x.get("chute_id") and x.get("miner_hotkey")}
        for report in reports:
            if "deployment_audit" in report:
                deployments = report["deployment_audit"]
                audit["miner_rows"] = len(deployments)
                audit["missing_instance_id"] = sum(not x.get("instance_id") for x in deployments)
                audit["deployment_matches"] = sum(
                    (x.get("instance_id"), x.get("chute_id"), report["miner_hotkey"]) in known
                    for x in deployments)
    return result
