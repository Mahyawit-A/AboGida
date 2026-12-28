"""LRU cache: a hash map + our own doubly linked list.
The list keeps entries in order: front = most recently used, back = least
recently used. The dict maps a key straight to its list entry, so every
operation is O(1). The list is DOUBLY linked so any entry can be unlinked in
O(1) (we need its `prev` neighbour); a singly linked list would have to walk
from the head to find it.
"""
from typing import Dict, Iterator, List, Optional, Tuple
class _Entry:
    def __init__(self, key=None, value=None) -> None:
        self.key = key
        self.value = value
        self.prev: Optional["_Entry"] = None
        self.next: Optional["_Entry"] = None

class DoublyLinkedList:
    """Uses two dummy end nodes (sentinels) so there are no special cases for empty/ends."""

    def __init__(self) -> None:
        self.head = _Entry()          # dummy before the first real entry
        self.tail = _Entry()          # dummy after the last real entry
        self.head.next = self.tail
        self.tail.prev = self.head
        self._size = 0

    def push_front(self, entry: _Entry) -> None:
        entry.prev = self.head
        entry.next = self.head.next
        self.head.next.prev = entry
        self.head.next = entry
        self._size += 1

    def unlink(self, entry: _Entry) -> None:
        entry.prev.next = entry.next
        entry.next.prev = entry.prev
        entry.prev = None
        entry.next = None
        self._size -= 1

    def move_to_front(self, entry: _Entry) -> None:
        self.unlink(entry)
        self.push_front(entry)

    def pop_back(self) -> _Entry:
        if self._size == 0:
            raise IndexError("pop from empty list")
        entry = self.tail.prev
        self.unlink(entry)
        return entry

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[_Entry]:           # front to back
        entry = self.head.next
        while entry is not self.tail:
            yield entry
            entry = entry.next


class LRUCache:
    DEFAULT_CAPACITY = 8

    def __init__(self, capacity: int = DEFAULT_CAPACITY) -> None:
        if capacity < 1:
            raise ValueError("cache capacity must be at least 1")
        self.capacity = capacity
        self._map: Dict[int, _Entry] = {}
        self._list = DoublyLinkedList()
        self.hits = 0
        self.misses = 0

    def get(self, key: int) -> Optional[str]:
        """Return the cached content (counts a hit and marks it most recent),
        or None (counts a miss). NOTE: an empty file's content is "", so callers
        must test `is None`, never `if not value`."""
        entry = self._map.get(key)
        if entry is None:
            self.misses += 1
            return None
        self.hits += 1
        self._list.move_to_front(entry)
        return entry.value

    def put(self, key: int, value: str) -> None:
        """Insert or refresh. Evicts the least recently used entry when full."""
        entry = self._map.get(key)
        if entry is not None:
            entry.value = value
            self._list.move_to_front(entry)
            return
        if len(self._map) >= self.capacity:
            evicted = self._list.pop_back()
            del self._map[evicted.key]
        entry = _Entry(key, value)
        self._map[key] = entry
        self._list.push_front(entry)

    def update_if_present(self, key: int, value: str) -> bool:
        """Used by write: refresh a cached copy. Does not change order or statistics."""
        entry = self._map.get(key)
        if entry is None:
            return False
        entry.value = value
        return True

    def remove(self, key: int) -> bool:
        """Used by rm (and rm -r)."""
        entry = self._map.pop(key, None)
        if entry is None:
            return False
        self._list.unlink(entry)
        return True

    def clear(self) -> None:
        """Empty the cache (after undo/redo/restore). Hit/miss counters are kept."""
        self._map.clear()
        self._list = DoublyLinkedList()

    def stats(self) -> Tuple[int, int]:
        return self.hits, self.misses

    def keys_mru_to_lru(self) -> List[int]:
        return [entry.key for entry in self._list]

    def __len__(self) -> int:
        return len(self._map)
