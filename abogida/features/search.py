from typing import Iterator, List, Tuple
from abogida.core.errors import AboGidaError
from abogida.core.nodes import DirectoryNode, FileNode, Node, SymlinkNode
from abogida.core.path_resolver import PathResolver, normalize
from abogida.structures.queue import Queue


def join_path(parent_path: str, name: str) -> str:
    return "/" + name if parent_path == "/" else parent_path + "/" + name


def find_bfs(start_node: Node, start_path: str, name: str) -> List[str]:
    """Every path whose last component equals `name`, shallowest first.

    Breadth-first: the queue holds one level at a time, so all depth-d nodes
    are visited before any depth-(d+1) node. Inside a level, names are visited
    in alphabetical order, which makes the output deterministic.
    The start node itself counts if its own name matches (the root has no name).
    Time O(N) for N nodes; extra memory O(widest level).
    """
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
    return 0                                   # symlink: not followed, counts as 0


def du_iterative(node: Node) -> int:
    """Same answer as du_recursive, using our own explicit stack (no recursion limit).
    Time O(N); extra memory O(depth x branching) in the worst case, because all
    children of a directory are pushed at once."""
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
    """Yield (name, node) for the whole subtree, every child BEFORE its directory.

    This is the order rm -r releases things in. Iterative: each stack entry is
    (name, node, children_already_pushed).
    """
    stack: List[Tuple[str, Node, bool]] = [(name, node, False)]
    while stack:
        item_name, item, expanded = stack.pop()
        if expanded or not isinstance(item, DirectoryNode):
            yield item_name, item
            continue
        stack.append((item_name, item, True))          # come back after the children
        # Push in reverse so the alphabetically first child is popped (released) first.
        for child_name, child in reversed(list(item.children.iterate_sorted())):
            stack.append((child_name, child, False))


def find_bfs_following_links(root: DirectoryNode, resolver: PathResolver, start_path: str,
                             name: str) -> List[str]:
    """find -L: like find_bfs, but links to directories are followed.

    Every REAL directory is expanded at most once (remembered by node_id), so two links to
    the same directory, or a link back to an ancestor, cannot repeat or loop. A match is
    reported with the path it was reached by. Dangling or cyclic links are simply not entered.
    Queue entries: (display path, name, node, real path of this entry where it sits).
    """
    real_start, start_node = resolver.resolve(root, start_path, follow_final=True)
    start_name = start_path.rsplit("/", 1)[1] if start_path != "/" else ""
    matches: List[str] = []
    visited_dirs = set()
    queue = Queue()
    queue.enqueue((start_path, start_name, start_node, real_start))
    while not queue.is_empty():
        display, entry_name, node, real = queue.dequeue()
        if entry_name == name and display != "/":
            matches.append(display)
        target, target_real = node, real
        if isinstance(node, SymlinkNode):
            container = real.rsplit("/", 1)[0] or "/"            # the real directory holding the link
            try:
                target_real, target = resolver.resolve(root, normalize(container, node.target_path))
            except AboGidaError:
                continue                                         # dangling or cyclic: nothing to enter
        if isinstance(target, DirectoryNode):
            if target.node_id in visited_dirs:
                continue                                         # each real directory only once
            visited_dirs.add(target.node_id)
            for child_name, child in target.children.iterate_sorted():
                queue.enqueue((join_path(display, child_name), child_name, child,
                               join_path(target_real, child_name)))
    return matches
