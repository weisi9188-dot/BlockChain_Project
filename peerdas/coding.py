"""C 组接口。当前仅提供固定长度测试载荷，不能用它验证纠删码恢复。"""
from random import Random

from .topology import COLUMNS

CODEC = "synthetic-v1"
CELL_BYTES = 2048
REQUIRED = 64


def encode(blobs: int, seed: int) -> list[bytes]:
    if not 1 <= blobs <= 6:
        raise ValueError("blobs must be in 1..6")
    rng = Random(seed)
    return [rng.randbytes(CELL_BYTES * blobs) for _ in range(COLUMNS)]


def recover(columns: dict[int, bytes]) -> bytes:
    """替换编码器后实现实际恢复，不能直接从种子重新生成。"""
    raise NotImplementedError("synthetic-v1 does not support reconstruction")
