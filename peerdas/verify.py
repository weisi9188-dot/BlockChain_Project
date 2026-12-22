"""D 组接口。基于可信清单的完整性校验，不包含 KZG 或共识验证。"""
from hashlib import sha256
import json

from .coding import CELL_BYTES
from .topology import COLUMNS


def digest(column, payload):
    return sha256(column.to_bytes(2, "big") + payload).hexdigest()


def block_id(manifest):
    fields = {k: v for k, v in manifest.items() if k != "block_id"}
    return sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def valid_column(manifest, column, payload):
    return (0 <= column < COLUMNS
            and len(payload) == manifest["blobs"] * CELL_BYTES
            and digest(column, payload) == manifest["digests"][column])
