"""A minimal singly linked list. Used by FreeListAllocator: the free blocks form a list, and
allocating a block means taking the head, which is O(1).
"""
from typing import Any, Iterator
class _ListNode:
    def __init__(self, value: Any, next_node: "_ListNode | None" = None) -> None:
        self.value = value
        self.next = next_node
class SinglyLinkedList:
    def __init__(self) -> None:
        self._head: "_ListNode | None" = None
        self._size = 0

    def push_front(self, value: Any) -> None:          # O(1)
        self._head = _ListNode(value, self._head)
        self._size += 1

    def pop_front(self) -> Any:                        # O(1)
        if self._head is None:
            raise IndexError("pop from empty list")
        node = self._head
        self._head = node.next
        self._size -= 1
        return node.value

    def peek_front(self) -> Any:
        if self._head is None:
            raise IndexError("peek at empty list")
        return self._head.value

    def is_empty(self) -> bool:
        return self._size == 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[Any]:               # head to tail
        node = self._head
        while node is not None:
            yield node.value
            node = node.next
