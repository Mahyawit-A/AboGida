"""A FIFO queue built from linked nodes (used by BFS in find)."""
from typing import Any, Optional
class _QNode:
    def __init__(self, value: Any) -> None:
        self.value = value
        self.next: Optional["_QNode"] = None

class Queue:
    """enqueue at the tail, dequeue from the head, both O(1)."""
    def __init__(self) -> None:
        self._head: Optional[_QNode] = None
        self._tail: Optional[_QNode] = None
        self._size = 0

    def enqueue(self, value: Any) -> None:
        node = _QNode(value)
        if self._tail is None:
            self._head = self._tail = node
        else:
            self._tail.next = node
            self._tail = node
        self._size += 1

    def dequeue(self) -> Any:
        if self._head is None:
            raise IndexError("dequeue from empty queue")
        node = self._head
        self._head = node.next
        if self._head is None:
            self._tail = None
        self._size -= 1
        return node.value

    def is_empty(self) -> bool:
        return self._size == 0

    def __len__(self) -> int:
        return self._size

