"""四机实验拓扑。保管分配是教学简化，采样目标按 Fulu 的节点 ID 映射生成。"""
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

COLUMNS = 128
PEERS = ("P0", "P1", "P2")


def holders(column: int) -> tuple[str, str]:
    if not 0 <= column < COLUMNS:
        raise ValueError("column must be in 0..127")
    return PEERS[column % 3], PEERS[(column + 1) % 3]


def targets(node_id=7594, count=8):
    if not 1 <= count <= COLUMNS or not 0 <= node_id < 2**256:
        raise ValueError("invalid node_id or count")
    result = []
    while len(result) < count:
        digest = sha256(node_id.to_bytes(32, "little")).digest()
        col = int.from_bytes(digest[:8], "little") % COLUMNS
        if col not in result:
            result.append(col)
        node_id = (node_id + 1) % 2**256
    return result


def load_peers(filename):
    peers = json.loads(Path(filename).read_text(encoding="utf-8-sig"))
    if set(peers) != set(PEERS) or len(set(peers.values())) != 3:
        raise ValueError("need three distinct HTTP addresses for P0/P1/P2")
    for addr in peers.values():
        url = urlsplit(addr)
        if (url.scheme != "http" or not url.hostname or not url.port
                or url.username is not None or url.path or url.query or url.fragment):
            raise ValueError("use http://host:port without a trailing slash")
    return peers
