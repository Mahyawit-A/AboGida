from typing import Dict, List, Optional
class _TrieNode:
    def __init__(self) -> None:
        self.children: Dict[str, "_TrieNode"] = {}
        self.count = 0
class Trie:
    def __init__(self) -> None:
        self._root = _TrieNode()

    def insert_name(self, name: str) -> None:
        """Add one occurrence of name. O(L) for a name of length L."""
        if name == "":
            raise ValueError("a name cannot be empty")
        node = self._root
        for ch in name:
            nxt = node.children.get(ch)
            if nxt is None:
                nxt = _TrieNode()
                node.children[ch] = nxt
            node = nxt
        node.count += 1

    def remove_name(self, name: str) -> bool:
        """Remove one occurrence. Returns False (and changes nothing) if absent. O(L)."""
        if self.count_of(name) == 0:
            return False
        path = []                                   # (parent, char) pairs on the way down
        node = self._root
        for ch in name:
            path.append((node, ch))
            node = node.children[ch]
        node.count -= 1
        # Prune upward while a node is useless: ends no word and has no children.
        for parent, ch in reversed(path):
            child = parent.children[ch]
            if child.count == 0 and not child.children:
                del parent.children[ch]
            else:
                break
        return True

    def count_of(self, name: str) -> int:
        node = self._find(name)
        return node.count if node is not None else 0

    def complete(self, prefix: str) -> List[str]:
        """Every distinct name starting with prefix, alphabetical, once each.

        Cost O(L + size of the matching part of the trie), not O(all names).
        """
        start = self._find(prefix)
        if start is None:
            return []
        results: List[str] = []
        stack = [(start, prefix)]                   
        while stack:
            node, word = stack.pop()
            if node.count > 0:
                results.append(word)
            for ch in sorted(node.children, reverse=True):   
                stack.append((node.children[ch], word + ch))
        return results

    def clear(self) -> None:
        self._root = _TrieNode()

    def node_count(self) -> int:
        """Number of trie nodes excluding the root (used to test pruning)."""
        total, stack = 0, [self._root]
        while stack:
            node = stack.pop()
            total += len(node.children)
            stack.extend(node.children.values())
        return total

    def _find(self, text: str) -> Optional[_TrieNode]:
        node = self._root
        for ch in text:
            node = node.children.get(ch)
            if node is None:
                return None
        return node
