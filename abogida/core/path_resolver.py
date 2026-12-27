from typing import FrozenSet, List, Tuple
from abogida.core.errors import (InvalidNodeTypeError, InvalidPathError, PathNotFoundError,
                                 SymlinkCycleError)
from abogida.core.nodes import DirectoryNode, Node, SymlinkNode
def split_path(abs_path: str) -> List[str]:
    """'/a/b' -> ['a', 'b'];  '/' -> []. Expects an already-normalized path."""
    return [part for part in abs_path.split("/") if part]
def normalize(cwd: str, path: str) -> str:
    """Turn any path into a clean absolute path using a stack."""
    if path == "":
        raise InvalidPathError("empty path")
    if path.startswith("/"):
        pieces = path.split("/")
    else:
        pieces = cwd.split("/") + path.split("/")   # relative: start from cwd

    stack: List[str] = []
    for piece in pieces:
        if piece == "" or piece == ".":
            continue                    # repeated slash, leading/trailing slash, or "."
        if piece == "..":
            if stack:                   # ".." at the root stays at the root
                stack.pop()
        else:
            stack.append(piece)
    return "/" + "/".join(stack)


def _join(real_path: str, name: str) -> str:
    return "/" + name if real_path == "/" else real_path + "/" + name


class PathResolver:
    """Walks the tree from a given root. Stateless: the root is passed in."""

    def resolve(self, root: DirectoryNode, abs_path: str, follow_final: bool = True,
                _in_progress: FrozenSet[int] = frozenset()) -> Tuple[str, Node]:
        """Walk a NORMALIZED absolute path, following symbolic links.

        Returns (real_path, node): the path with every link replaced by where it really
        leads, and the node there. Links in the middle of the path are always followed;
        a link as the LAST component is followed only if follow_final is True.
        Raises PathNotFoundError (also for a link to a missing target),
        InvalidNodeTypeError (a file used as a directory) or SymlinkCycleError.
        """
        node: Node = root
        real = "/"
        parts = split_path(abs_path)
        for index, name in enumerate(parts):
            if not isinstance(node, DirectoryNode):
                raise InvalidNodeTypeError(f"{real}: not a directory")
            child = node.children.get(name)
            if child is None:
                raise PathNotFoundError(f"{abs_path}: no such file or directory")
            is_last = index == len(parts) - 1
            if isinstance(child, SymlinkNode) and (follow_final or not is_last):
                if child.node_id in _in_progress:
                    raise SymlinkCycleError(f"{abs_path}: too many levels of symbolic links (cycle)")
                target = normalize(real, child.target_path)   # relative: from the link's directory
                real, node = self.resolve(root, target, True, _in_progress | {child.node_id})
            else:
                node = child
                real = _join(real, name)
        return real, node

    def lookup(self, root: DirectoryNode, abs_path: str, follow_final_link: bool = False) -> Node:
        """Return the node at abs_path (links in the middle are followed; a link at the end
        is returned as itself unless follow_final_link is True)."""
        return self.resolve(root, abs_path, follow_final_link)[1]

    def split_parent(self, abs_path: str) -> Tuple[str, str]:
        """'/a/b/c' -> ('/a/b', 'c'). The root has no parent, so it is an error."""
        parts = split_path(abs_path)
        if not parts:
            raise InvalidPathError("/: the root directory cannot be used here")
        return "/" + "/".join(parts[:-1]), parts[-1]

    def directory_chain(self, root: DirectoryNode, dir_path: str) -> List[DirectoryNode]:
        """Directories from the root down to dir_path, inclusive: [root, a, b, ...].

        FileSystem uses this to know which directories must be copied.
        """
        chain = [root]
        current: Node = root
        for name in split_path(dir_path):
            child = current.children.get(name)
            if child is None:
                raise PathNotFoundError(f"{dir_path}: no such file or directory")
            if not isinstance(child, DirectoryNode):
                raise InvalidNodeTypeError(f"{dir_path}: not a directory")
            chain.append(child)
            current = child
        return chain
