"""StorageManager: the real ContentStore, backed by the simulated disk.

A file's content is a CHAIN of blocks: the file node keeps only the first block;
the device's next table gives each following block. The manager remembers the
first block of every live chain (`_heads`) so it can free chains safely and
sweep unreferenced ones (Task 9).
"""
from typing import Iterable, List, Optional, Set, Tuple
from abogida.core.errors import DiskFullError
from abogida.storage.allocators import BitmapAllocator, FreeListAllocator
from abogida.storage.block_device import (BLOCK_SIZE, END_OF_CHAIN, NUM_BLOCKS,
                                          BlockDevice)
from abogida.storage.content_store import ContentStore


class StorageManager(ContentStore):
    def __init__(self, allocator: str = "bitmap") -> None:
        self.device = BlockDevice()
        if allocator == "bitmap":
            self.allocator = BitmapAllocator(NUM_BLOCKS)
        elif allocator == "freelist":
            self.allocator = FreeListAllocator(NUM_BLOCKS)
        else:
            raise ValueError("allocator must be 'bitmap' or 'freelist'")
        self.allocator_name = allocator
        self._heads: Set[int] = set()        # first block of every live chain

    # ---------------------------------------------------------- ContentStore
    def store(self, data: bytes) -> Optional[int]:
        """Write data into a NEW chain and return its first block.

        All-or-nothing: we count the blocks needed and check the free count
        BEFORE allocating anything, so a failed write allocates nothing.
        An empty file uses no blocks (returns None).
        """
        if len(data) == 0:
            return None
        needed = (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE
        if self.allocator.free_count() < needed:
            raise DiskFullError("disk full")
        blocks: List[int] = []
        try:
            for _ in range(needed):
                blocks.append(self.allocator.allocate())
            for i, block in enumerate(blocks):
                self.device.write_block(block, data[i * BLOCK_SIZE:(i + 1) * BLOCK_SIZE])
                following = blocks[i + 1] if i + 1 < needed else END_OF_CHAIN
                self.device.set_next(block, following)
        except Exception:                      # defensive: never leak on an unexpected error
            for block in blocks:
                self.allocator.release(block)
            raise
        self._heads.add(blocks[0])
        return blocks[0]

    def load(self, first_block: Optional[int], size: int) -> bytes:
        if first_block is None:
            return b""
        result = bytearray()
        block = first_block
        while len(result) < size:
            if block == END_OF_CHAIN:
                raise ValueError("corrupt chain: ended before the file size")
            chunk = self.device.read_block(block)
            result += chunk[:min(BLOCK_SIZE, size - len(result))]
            block = self.device.get_next(block)
        return bytes(result)

    def free_chain(self, first_block: Optional[int]) -> None:
        if first_block is None:
            return
        if first_block not in self._heads:
            raise ValueError(f"block {first_block} is not the start of a live chain")
        for block in self.chain_blocks(first_block):
            self.device.set_next(block, END_OF_CHAIN)
            self.allocator.release(block)
        self._heads.discard(first_block)

    def used_blocks(self) -> int:
        return NUM_BLOCKS - self.allocator.free_count()

    # ---------------------------------------------------------- extras
    def df(self) -> Tuple[int, int]:
        """(used blocks, free blocks)."""
        free = self.allocator.free_count()
        return NUM_BLOCKS - free, free

    def chain_blocks(self, first_block: Optional[int]) -> List[int]:
        """The block numbers of a chain, in order."""
        blocks: List[int] = []
        block = first_block if first_block is not None else END_OF_CHAIN
        while block != END_OF_CHAIN:
            blocks.append(block)
            block = self.device.get_next(block)
        return blocks

    def live_heads(self) -> Set[int]:
        return set(self._heads)

    def sweep(self, live_first_blocks: Iterable[Optional[int]]) -> int:
        """Storage half of mark-and-sweep : free every chain whose first
        block is not in live_first_blocks. Returns how many chains were freed.
        The TREE half (collecting live first blocks from the current root, the
        undo/redo stacks and the snapshots) lives in history.py."""
        live = {b for b in live_first_blocks if b is not None}
        dead = [head for head in self._heads if head not in live]
        for head in dead:
            self.free_chain(head)
        return len(dead)

    def audit(self) -> None:
        """Raise AssertionError on a leak or a shared block. For tests."""
        seen: Set[int] = set()
        for head in self._heads:
            for block in self.chain_blocks(head):
                if block in seen:
                    raise AssertionError(f"block {block} belongs to two chains")
                seen.add(block)
        if len(seen) != self.used_blocks():
            raise AssertionError(
                f"{len(seen)} blocks are in chains but {self.used_blocks()} are marked used")
