from typing import Optional

from abogida.core.directory_index import DirectoryIndex

class Node:
    """Base class: every node has a stable id that survives mv, undo and restore."""
    kind = "node"
    def __init__(self, node_id: int) -> None:
        self.node_id = node_id
      
class FileNode(Node):
    """A file. The content lives in the content store, not in the node."""
    kind = "file"
    def __init__(
        self,
        node_id: int,
        first_block: Optional[int] = None,
        size_bytes: int = 0
    ) -> None:
        super().__init__(node_id)
        self.first_block = first_block
        self.size_bytes = size_bytes
    def with_content(
        self,
        first_block: Optional[int],
        size_bytes: int
    ) -> "FileNode":
        """Return a NEW FileNode with the same id but different content."""
        return FileNode(self.node_id, first_block, size_bytes)

class SymlinkNode(Node):
    """A symbolic link: just remembers a target path as text."""
    kind = "symlink"
    def __init__(self, node_id: int, target_path: str) -> None:
        super().__init__(node_id)
        self.target_path = target_path
class DirectoryNode(Node):
    """A directory: a DirectoryIndex mapping child name -> child node."""
    kind = "directory"
    def __init__(
        self,
        node_id: int,
        children: Optional[DirectoryIndex] = None
    ) -> None:
        super().__init__(node_id)
        self.children = children if children is not None else DirectoryIndex()
    def clone(self) -> "DirectoryNode":
        """Copy this directory (same id, copied index, SHARED child nodes)."""
        return DirectoryNode(self.node_id, self.children.clone())