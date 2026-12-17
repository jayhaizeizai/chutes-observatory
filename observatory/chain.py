"""Optional read-only Finney snapshot. Caller supplies a known finalized height."""
import json
from .storage import now


def snapshot(client, block):
    if block <= 0:
        raise ValueError("Expected a positive block number")
    before = client.get_block_hash(block)
    if not before:
        raise ValueError("Block not available")
    neurons = client.neurons_lite(netuid=64, block=block)
    price = client.get_subnet_price(netuid=64, block=block)
    burn = client.recycle(netuid=64, block=block)
    if not neurons or price is None or burn is None or before != client.get_block_hash(block):
        raise ValueError("Incomplete or inconsistent chain snapshot")
    data = {"block": block, "block_hash": str(before), "netuid": 64,
            "network": "finney", "price_rao_per_alpha": int(price.rao),
            "registration_rao": int(burn.rao),
            "neurons": [{"uid": int(n.uid), "hotkey": str(n.hotkey),
                         "incentive": float(n.incentive), "emission_sdk": float(n.emission)}
                        for n in neurons]}
    return {"chain:finney:64": (now(), json.dumps(data, allow_nan=False).encode())}


def finney(block):
    from bittensor import Subtensor
    client = Subtensor(network="finney")
    try:
        return snapshot(client, block)
    finally:
        client.close()
