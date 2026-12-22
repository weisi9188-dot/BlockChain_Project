"""B 组接口。一次生成一个区块，按主备分组推送，每台只收到自己的载荷。"""
import base64
import json

from . import coding
from .network import request
from .topology import holders, PEERS
from .verify import block_id, digest


def make_block(blobs=1, seed=7594):
    data = coding.encode(blobs, seed)
    manifest = {"codec": coding.CODEC, "blobs": blobs,
                "digests": [digest(i, payload) for i, payload in enumerate(data)]}
    manifest["block_id"] = block_id(manifest)
    return manifest, data


def publish(peers, blobs=1, seed=7594):
    manifest, data = make_block(blobs, seed)
    for peer in PEERS:
        columns = {str(i): base64.b64encode(payload).decode("ascii")
                   for i, payload in enumerate(data) if peer in holders(i)}
        packet = json.dumps({"manifest": manifest, "columns": columns}).encode()
        reply = json.loads(request(peers[peer] + "/block", data=packet, timeout=8))
        if reply != {"peer": peer, "block_id": manifest["block_id"], "count": len(columns)}:
            raise ValueError(f"{peer} did not confirm the expected block")
    return manifest
