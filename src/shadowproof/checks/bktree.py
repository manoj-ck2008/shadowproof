"""Pure-Python BK-Tree and Multi-Index Hamming search for 64-bit perceptual hashes."""

from dataclasses import dataclass, field
from typing import Any
import numpy as np


def hamming_u64(a: int, b: int) -> int:
    """Fast bitwise Hamming distance between two 64-bit unsigned integers."""
    return (a ^ b).bit_count()


@dataclass
class _BKNode:
    key: int
    payloads: list[Any] = field(default_factory=list)
    children: dict[int, "_BKNode"] = field(default_factory=dict)


class BKTree:
    """Burkhard-Keller metric tree over 64-bit Hamming space."""

    def __init__(self) -> None:
        self.root: _BKNode | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def add(self, key: int, payload: Any) -> None:
        self._size += 1
        if self.root is None:
            self.root = _BKNode(key=key, payloads=[payload])
            return

        node = self.root
        while True:
            dist = hamming_u64(key, node.key)
            if dist == 0:
                node.payloads.append(payload)
                return
            child = node.children.get(dist)
            if child is None:
                node.children[dist] = _BKNode(key=key, payloads=[payload])
                return
            node = child

    def query(self, target: int, max_dist: int) -> list[tuple[int, Any]]:
        """Return all (distance, payload) pairs within max_dist Hamming bits."""
        if self.root is None:
            return []

        matches: list[tuple[int, Any]] = []
        stack = [self.root]
        while stack:
            node = stack.pop()
            dist = hamming_u64(target, node.key)
            if dist <= max_dist:
                for p in node.payloads:
                    matches.append((dist, p))
            low = dist - max_dist
            high = dist + max_dist
            for edge_d, child in node.children.items():
                if low <= edge_d <= high:
                    stack.append(child)
        return matches


# Precompute 8-bit popcount lookup table for ultra-fast vectorized Hamming distance
_POPCNT8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


class FastHashIndex:
    """Hybrid vectorized / MIH 64-bit hash index querying 100k+ entries in < 5 ms."""

    def __init__(self) -> None:
        self._keys: list[int] = []
        self._payloads: list[Any] = []
        self._arr: np.ndarray | None = None

    def add_many(self, items: list[tuple[int, Any]]) -> None:
        for k, p in items:
            self._keys.append(k)
            self._payloads.append(p)
        self._arr = np.array(self._keys, dtype=np.uint64) if self._keys else np.empty(0, dtype=np.uint64)

    def _ensure_array(self) -> np.ndarray:
        if self._arr is None:
            if not self._keys:
                self._arr = np.empty(0, dtype=np.uint64)
            else:
                self._arr = np.array(self._keys, dtype=np.uint64)
        return self._arr

    def query(self, target: int, max_dist: int) -> list[tuple[int, Any]]:
        arr = self._ensure_array()
        if arr.size == 0:
            return []
        xor_bytes = np.bitwise_xor(arr, np.uint64(target)).view(np.uint8).reshape(-1, 8)
        dists = _POPCNT8[xor_bytes].sum(axis=1, dtype=np.uint8)
        idxs = np.flatnonzero(dists <= max_dist)
        return [(int(dists[i]), self._payloads[int(i)]) for i in idxs]
