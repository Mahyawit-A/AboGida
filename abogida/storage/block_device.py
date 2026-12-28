"""The simulated disk.

One bytearray of 1,024 blocks x 64 bytes = 65,536 bytes, plus a separate
`next` table: next_table[b] is the block that follows block b in its file's
chain, or END_OF_CHAIN. Nothing here ever touches the real disk.
"""
from typing import List

NUM_BLOCKS = 1024
BLOCK_SIZE = 64
END_OF_CHAIN = -1

class BlockDevice:
    def __init__(self) -> None:
        self.data = bytearray(NUM_BLOCKS * BLOCK_SIZE)
        self.next_table: List[int] = [END_OF_CHAIN] * NUM_BLOCKS

    def _check(self, block: int) -> None:
        if not 0 <= block < NUM_BLOCKS:
            raise IndexError(f"block {block} is outside the disk")

    def write_block(self, block: int, chunk: bytes) -> None:
        """Write up to 64 bytes; the rest of the block is zero-filled."""
        self._check(block)
        if len(chunk) > BLOCK_SIZE:
            raise ValueError("chunk is larger than a block")
        start = block * BLOCK_SIZE
        self.data[start:start + BLOCK_SIZE] = chunk.ljust(BLOCK_SIZE, b"\x00")

    def read_block(self, block: int) -> bytes:
        self._check(block)
        start = block * BLOCK_SIZE
        return bytes(self.data[start:start + BLOCK_SIZE])

    def set_next(self, block: int, following: int) -> None:
        self._check(block)
        self.next_table[block] = following

    def get_next(self, block: int) -> int:
        self._check(block)
        return self.next_table[block]
