"""Two ways to hand out free blocks. Same interface:

    allocate() -> int      give out one free block (raises DiskFullError if none)
    release(block)         take a block back
    free_count() -> int    how many blocks are free

BitmapAllocator    : one bit per block, allocation scans for a 0 bit.
FreeListAllocator  : a linked list of free blocks, allocation takes the head.
"""
from abogida.core.errors import DiskFullError
from abogida.storage.block_device import NUM_BLOCKS
from abogida.structures.linked_list import SinglyLinkedList

class Bitmap:
    """A fixed-size array of bits packed 8 per byte (bit = 1 means 'in use')."""

    def __init__(self, size: int) -> None:
        self.size = size
        self.bits = bytearray((size + 7) // 8)       # 1024 bits -> 128 bytes

    def get(self, i: int) -> bool:
        return bool((self.bits[i // 8] >> (i % 8)) & 1)

    def set(self, i: int) -> None:
        self.bits[i // 8] |= 1 << (i % 8)

    def clear(self, i: int) -> None:
        self.bits[i // 8] &= ~(1 << (i % 8)) & 0xFF

    def find_first_zero(self) -> int:
        """Lowest index whose bit is 0, or -1. Skips full bytes (0xFF) quickly."""
        for byte_index, byte in enumerate(self.bits):
            if byte == 0xFF:
                continue
            for bit in range(8):
                i = byte_index * 8 + bit
                if i >= self.size:
                    return -1
                if not (byte >> bit) & 1:
                    return i
        return -1


class BitmapAllocator:
    def __init__(self, num_blocks: int = NUM_BLOCKS) -> None:
        self._bitmap = Bitmap(num_blocks)
        self._num_blocks = num_blocks
        self._free = num_blocks

    def allocate(self) -> int:                        # O(n) worst case (scan)
        block = self._bitmap.find_first_zero()
        if block == -1:
            raise DiskFullError("disk full")
        self._bitmap.set(block)
        self._free -= 1
        return block

    def release(self, block: int) -> None:            # O(1)
        if not 0 <= block < self._num_blocks:
            raise IndexError(f"block {block} is outside the disk")
        if not self._bitmap.get(block):
            raise ValueError(f"block {block} is already free")
        self._bitmap.clear(block)
        self._free += 1

    def free_count(self) -> int:
        return self._free

    def memory_bytes(self) -> int:
        """Bytes the bookkeeping needs: n/8."""
        return len(self._bitmap.bits)


class FreeListAllocator:
    def __init__(self, num_blocks: int = NUM_BLOCKS) -> None:
        self._num_blocks = num_blocks
        self._free_list = SinglyLinkedList()
        for block in range(num_blocks - 1, -1, -1):   # so block 0 ends up at the head
            self._free_list.push_front(block)

    def allocate(self) -> int:                        # O(1): take the head
        if self._free_list.is_empty():
            raise DiskFullError("disk full")
        return self._free_list.pop_front()

    def release(self, block: int) -> None:            # O(1): put back at the head
        # Callers (StorageManager) only release blocks of chains they track, once each.
        if not 0 <= block < self._num_blocks:
            raise IndexError(f"block {block} is outside the disk")
        self._free_list.push_front(block)

    def free_count(self) -> int:
        return len(self._free_list)

    def memory_nodes(self) -> int:
        """List nodes needed right now: one per free block."""
        return len(self._free_list)
