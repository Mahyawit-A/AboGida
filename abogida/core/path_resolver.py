from typing import List, Tuple
from abogida.core.errors import InvalidNodeTypeError, InvalidPathError, PathNotFoundError
from abogida.core.nodes import DirectoryNode, Node

def split_path(abs_path: str) -> List[str]:
    """'/a/b' -> ['a', 'b'];  '/' -> []. Expects an already-normalized path."""
    return [part for part in abs_path.split("/") if part]
def normalize(cwd: str, path: str) -> str:
    """Turn any path into a clean absolute path using a stack. """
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
class PathResolver:
    """Walks the tree from a given root. Stateless: the root is passed in."""

    def lookup(self, root: DirectoryNode, abs_path: str) -> Node:
        """Return the node at abs_path. Raises PathNotFoundError / InvalidNodeTypeError."""
        node: Node = root
        walked = ""
        for name in split_path(abs_path):
            if not isinstance(node, DirectoryNode):
                raise InvalidNodeTypeError(f"{walked or '/'}: not a directory")
            child = node.children.get(name)
            if child is None:
                raise PathNotFoundError(f"{abs_path}: no such file or directory")
            node = child
            walked += "/" + name
        return node
    def split_parent(self, abs_path: str) -> Tuple[str, str]:
        """'/a/b/c' -> ('/a/b', 'c'). The root has no parent, so it is an error."""
        parts = split_path(abs_path)
        if not parts:
            raise InvalidPathError("/: the root directory cannot be used here")
        return "/" + "/".join(parts[:-1]), parts[-1]

    def directory_chain(self, root: DirectoryNode, dir_path: str) -> List[DirectoryNode]:
        """FileSystem uses this to know which directories must be copied.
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
