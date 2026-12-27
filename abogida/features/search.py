from typing import Iterator, List, Tuple

from abogida.core.nodes import DirectoryNode, FileNode, Node
from abogida.structures.queue import Queue


def join_path(parent_path: str, name: str) -> str:
    return "/" + name if parent_path == "/" else parent_path + "/" + name


def find_bfs(start_node: Node, start_path: str, name: str) -> List[str]:
    matches: List[str] = []
    start_name = start_path.rsplit("/", 1)[1] if start_path != "/" else ""
    queue = Queue()
    queue.enqueue((start_path, start_name, start_node))
    while not queue.is_empty():
        path, node_name, node = queue.dequeue()
        if node_name == name and path != "/":
            matches.append(path)
        if isinstance(node, DirectoryNode):
            for child_name, child in node.children.iterate_sorted():
                queue.enqueue((join_path(path, child_name), child_name, child))
    return matches


def du_recursive(node: Node) -> int:
    """Total bytes of all files at or below node (depth-first, by recursion).
    Time O(N); extra memory O(depth) call frames (Python stops near depth 1000)."""
    if isinstance(node, FileNode):
        return node.size_bytes
    if isinstance(node, DirectoryNode):
        total = 0
        for _, child in node.children.iterate_sorted():
            total += du_recursive(child)
        return total
    return 0                                  

def du_iterative(node: Node) -> int:
    total = 0
    stack: List[Node] = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, FileNode):
            total += current.size_bytes
        elif isinstance(current, DirectoryNode):
            for _, child in current.children.iterate_sorted():
                stack.append(child)
    return total

def post_order(name: str, node: Node) -> Iterator[Tuple[str, Node]]:
    stack: List[Tuple[str, Node, bool]] = [(name, node, False)]
    while stack:
        item_name, item, expanded = stack.pop()
        if expanded or not isinstance(item, DirectoryNode):
            yield item_name, item
            continue
        stack.append((item_name, item, True))          
        # Push in reverse so the alphabetically first child is popped (released) first.
        for child_name, child in reversed(list(item.children.iterate_sorted())):
            stack.append((child_name, child, False))
