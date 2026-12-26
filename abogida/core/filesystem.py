"""FileSystem: the commands, built on a persistent (path-copying) tree.

Golden rules
  1. Nodes of a committed version are never modified. A change builds a NEW
     root with _rebuild(); the old root is untouched.
  2. Every command has phases: VALIDATE (no changes) -> PREPARE (build the new
     root, store contents) -> COMMIT (_install_root, then Trie/cache/disk
     cleanup, none of which can fail). Errors are raised only before COMMIT,
     so a failed command changes nothing.
  3. No parent pointers. The current directory is the string self.cwd.

"""
from typing import Callable, Dict, List, Optional, Set, Tuple

from abogida.core.errors import (AboGidaError, DirectoryCycleError, DirectoryNotEmptyError,
                                 DiskFullError,
                                 InvalidNodeTypeError, NameAlreadyExistsError,
                                 PathNotFoundError)
from abogida.core.nodes import DirectoryNode, FileNode, Node, SymlinkNode
from abogida.core.path_resolver import PathResolver, normalize, split_path
from abogida.features.history import MAX_UNDO, History, live_first_blocks
from abogida.features.search import (du_iterative, du_recursive, find_bfs, join_path,
                                     post_order)
from abogida.storage.content_store import ContentStore, InMemoryContentStore
from abogida.structures.lru_cache import LRUCache
from abogida.structures.trie import Trie

class FileSystem:
    def __init__(self, content_store: Optional[ContentStore] = None,
                 cache_capacity: int = LRUCache.DEFAULT_CAPACITY,
                 max_undo: int = MAX_UNDO) -> None:
        self._last_id = 0                       # ids only go up and are never reused
        self.store: ContentStore = content_store if content_store is not None \
            else InMemoryContentStore()
        self.resolver = PathResolver()
        self.trie = Trie()                      # Task 4: every file/directory name
        self.cache = LRUCache(cache_capacity)   # Task 7: file contents, keyed by node_id
        self.history = History(max_undo)        # Task 9: undo/redo stacks and snapshots
        self._blocks_dirty = False              # True: some version was forgotten, so
                                                # some disk blocks may now be garbage
        self.root = DirectoryNode(self._new_id())
        self.cwd = "/"

    # ------------------------------------------------------------ helpers
    def _new_id(self) -> int:
        self._last_id += 1
        return self._last_id

    def _require_dir(self, abs_path: str) -> DirectoryNode:
        node = self.resolver.lookup(self.root, abs_path)
        if not isinstance(node, DirectoryNode):
            raise InvalidNodeTypeError(f"{abs_path}: not a directory")
        return node

    def _rebuild(self, root: DirectoryNode, dir_path: str,
                 edit: Callable[[DirectoryNode], object]) -> DirectoryNode:
        """Path copying. Returns a NEW root where the directory at dir_path was
        changed by edit(). Copies only the directories from the root down to
        dir_path; everything else is shared with the old tree. Does not touch self.root.
        """
        chain = self.resolver.directory_chain(root, dir_path)   # [root, ..., target]
        names = split_path(dir_path)
        new_dir = chain[-1].clone()
        edit(new_dir)                                           # only a private copy changes
        for depth in range(len(chain) - 2, -1, -1):             # walk back up to the root
            parent_copy = chain[depth].clone()
            parent_copy.children.insert(names[depth], new_dir)
            new_dir = parent_copy
        return new_dir

    def _install_root(self, new_root: DirectoryNode) -> None:
        """The ONE place where the current version changes (the commit point)."""
        old_root = self.root
        self.root = new_root
        self._repair_cwd()
        self.history.record(old_root)            # Task 9: the old version stays readable
        if self.history.take_discarded():
            self._blocks_dirty = True

    def _switch_version(self, new_root: DirectoryNode) -> None:
        """Make an OLD version current (undo / redo / restore). Not a new change, so
        nothing is recorded here: the History object has already moved the stacks."""
        self.root = new_root
        self.refresh_after_version_change()      # cwd repair, cache cleared, Trie rebuilt
        if self.history.take_discarded():
            self._blocks_dirty = True

    def reclaim_blocks(self) -> int:
        """Mark-and-sweep: free every disk chain that no saved version uses any more.
        A block is freed only when the current tree, the undo and redo stacks and all
        snapshots have ALL stopped referencing it. Returns how many chains were freed."""
        live = live_first_blocks(self.history.all_roots(self.root))
        freed = self.store.sweep(live)
        self._blocks_dirty = False
        return freed

    def _store_with_reclaim(self, data: bytes) -> Optional[int]:
        """store(); if the disk is full but garbage exists, sweep it and try once more."""
        try:
            return self.store.store(data)
        except DiskFullError:
            if not self._blocks_dirty:
                raise
            self.reclaim_blocks()
            return self.store.store(data)

    def _repair_cwd(self) -> None:
        """If cwd no longer exists, move to the nearest surviving parent."""
        parts = split_path(self.cwd)
        while parts:
            try:
                if isinstance(self.resolver.lookup(self.root, "/" + "/".join(parts)),
                              DirectoryNode):
                    break
            except AboGidaError:
                pass
            parts.pop()
        self.cwd = "/" + "/".join(parts)

    @staticmethod
    def _is_named_in_trie(node: Node) -> bool:
        """Task 4 wording: files and directories. Symlink names are an open question."""
        return not isinstance(node, SymlinkNode)

    def refresh_after_version_change(self) -> None:
        """Call after self.root was swapped by undo / redo / restore (Task 9).
        Rebuilds the Trie from the tree, empties the cache, repairs the cwd."""
        self._repair_cwd()
        self.cache.clear()
        self.trie.clear()
        stack = [self.root]
        while stack:
            directory = stack.pop()
            for name, child in directory.children.iterate_sorted():
                if self._is_named_in_trie(child):
                    self.trie.insert_name(name)
                if isinstance(child, DirectoryNode):
                    stack.append(child)

    def _release_removed(self, removed: List[Tuple[str, Node]]) -> None:
        """Clean up after nodes left the current tree. `removed` is in post-order."""
        for item_name, item in removed:
            if isinstance(item, FileNode):
                self.cache.remove(item.node_id)                 # Task 7
                # Blocks are NOT freed here: an older version (undo, snapshot) may still
                # use them. reclaim_blocks() frees them once nothing references them.
            if self._is_named_in_trie(item):
                self.trie.remove_name(item_name)                # Task 4

    # ------------------------------------------------------------ Task 1 commands
    def pwd(self) -> str:
        return self.cwd

    def mkdir(self, path: str) -> None:
        abs_path = normalize(self.cwd, path)
        parent_path, name = self.resolver.split_parent(abs_path)
        parent = self._require_dir(parent_path)
        if parent.children.contains(name):
            raise NameAlreadyExistsError(f"{abs_path}: already exists")
        new_dir = DirectoryNode(self._new_id())
        new_root = self._rebuild(self.root, parent_path,
                                 lambda d: d.children.insert(name, new_dir))
        self._install_root(new_root)
        self.trie.insert_name(name)

    def touch(self, path: str) -> None:
        abs_path = normalize(self.cwd, path)
        parent_path, name = self.resolver.split_parent(abs_path)
        parent = self._require_dir(parent_path)
        existing = parent.children.get(name)
        if existing is not None:
            if isinstance(existing, FileNode):
                return                                   # touch on an existing file: nothing
            raise InvalidNodeTypeError(f"{abs_path}: exists and is not a file")
        new_file = FileNode(self._new_id())
        new_root = self._rebuild(self.root, parent_path,
                                 lambda d: d.children.insert(name, new_file))
        self._install_root(new_root)
        self.trie.insert_name(name)

    def write(self, path: str, content: str) -> None:
        """Create the file if missing, otherwise replace its content."""
        data = content.encode("utf-8")
        abs_path = normalize(self.cwd, path)
        parent_path, name = self.resolver.split_parent(abs_path)
        parent = self._require_dir(parent_path)
        existing = parent.children.get(name)
        if existing is not None and not isinstance(existing, FileNode):
            raise InvalidNodeTypeError(f"{abs_path}: exists and is not a file")

        first_block = self._store_with_reclaim(data)     # may raise DiskFullError (Task 6)
        if existing is None:
            new_file = FileNode(self._new_id(), first_block, len(data))
        else:
            new_file = existing.with_content(first_block, len(data))   # same node_id
        try:
            new_root = self._rebuild(self.root, parent_path,
                                     lambda d: d.children.insert(name, new_file))
        except Exception:
            self.store.free_chain(first_block)           # do not leak the new chain
            raise
        self._install_root(new_root)
        if existing is None:
            self.trie.insert_name(name)                  # a NEW name; an update adds nothing
        else:
            self.cache.update_if_present(new_file.node_id, content)      # Task 7
            # The old chain is not freed: the previous version (undo) still uses it.

    def cat(self, path: str) -> str:
        abs_path = normalize(self.cwd, path)
        node = self.resolver.lookup(self.root, abs_path)
        if not isinstance(node, FileNode):
            raise InvalidNodeTypeError(f"{abs_path}: not a file")
        cached = self.cache.get(node.node_id)            # test `is None`: "" is a valid content
        if cached is not None:
            return cached
        content = self.store.load(node.first_block, node.size_bytes).decode("utf-8")
        self.cache.put(node.node_id, content)
        return content

    def ls(self, path: str = ".", name_range: Optional[Tuple[str, str]] = None) -> List[str]:
        """Names in alphabetical order. name_range=(first, last) is `ls --range`."""
        abs_path = normalize(self.cwd, path)
        node = self.resolver.lookup(self.root, abs_path)
        if isinstance(node, DirectoryNode):
            if name_range is not None:
                pairs = node.children.range_query(name_range[0], name_range[1])
            else:
                pairs = node.children.iterate_sorted()
            return [name for name, _ in pairs]
        if name_range is not None:
            raise InvalidNodeTypeError(f"{abs_path}: not a directory")
        return [split_path(abs_path)[-1]]                # ls on a file shows its name

    def cd(self, path: str) -> None:
        abs_path = normalize(self.cwd, path)
        self._require_dir(abs_path)                      # must exist and be a directory
        self.cwd = abs_path

    def rm(self, path: str, recursive: bool = False) -> None:
        """Remove a file, symlink or empty directory. With recursive=True a directory
        and everything below it is removed (children released before the directory)."""
        abs_path = normalize(self.cwd, path)
        parent_path, name = self.resolver.split_parent(abs_path)   # root -> error
        parent = self._require_dir(parent_path)
        node = parent.children.get(name)
        if node is None:
            raise PathNotFoundError(f"{abs_path}: no such file or directory")
        if isinstance(node, DirectoryNode) and node.children.count() > 0 and not recursive:
            raise DirectoryNotEmptyError(f"{abs_path}: directory not empty (use rm -r)")
        new_root = self._rebuild(self.root, parent_path, lambda d: d.children.remove(name))
        self._install_root(new_root)
        self._release_removed(list(post_order(name, node)))

    def mv(self, src: str, dst: str) -> None:
        abs_src = normalize(self.cwd, src)
        abs_dst = normalize(self.cwd, dst)
        src_parent_path, src_name = self.resolver.split_parent(abs_src)   # root -> error
        node = self.resolver.lookup(self.root, abs_src)

        if isinstance(node, DirectoryNode) and (
                abs_dst == abs_src or abs_dst.startswith(abs_src + "/")):
            raise DirectoryCycleError(f"cannot move {abs_src} into itself or its descendants")
        if abs_dst == "/":
            raise NameAlreadyExistsError("/: already exists")
        dst_parent_path, dst_name = self.resolver.split_parent(abs_dst)
        dst_parent = self._require_dir(dst_parent_path)
        if dst_parent.children.contains(dst_name):
            raise NameAlreadyExistsError(f"{abs_dst}: already exists")

        if src_parent_path == dst_parent_path:           # a rename: one edit, one path copy
            def edit(d: DirectoryNode) -> None:
                d.children.remove(src_name)
                d.children.insert(dst_name, node)
            new_root = self._rebuild(self.root, src_parent_path, edit)
        else:                                            # two edits, still ONE commit
            without = self._rebuild(self.root, src_parent_path,
                                    lambda d: d.children.remove(src_name))
            new_root = self._rebuild(without, dst_parent_path,
                                     lambda d: d.children.insert(dst_name, node))
        self._install_root(new_root)
        if src_name != dst_name and self._is_named_in_trie(node):
            self.trie.remove_name(src_name)              # only the moved item's own name changes
            self.trie.insert_name(dst_name)
        # The cache needs nothing: its key is node_id, which mv does not change.

    # ------------------------------------------------------------ Task 2/3/4/6/7 queries
    def find(self, path: str, name: str, follow_links: bool = False) -> List[str]:
        """Breadth-first search below path; shallowest matches first."""
        if follow_links:
            # TASK 5 (Member B): find -L. Follow links to directories; visit each real
            # directory (by node_id) at most once.
            raise NotImplementedError("find -L is Task 5 (Member B)")
        abs_path = normalize(self.cwd, path)
        start = self.resolver.lookup(self.root, abs_path)
        return find_bfs(start, abs_path, name)

    def du(self, path: str = ".", iterative: bool = False) -> int:
        """Total bytes of files below path (a file gives its own size)."""
        abs_path = normalize(self.cwd, path)
        node = self.resolver.lookup(self.root, abs_path)
        return du_iterative(node) if iterative else du_recursive(node)

    def complete(self, prefix: str) -> List[str]:
        """Task 4: every file/directory name in the system starting with prefix."""
        return self.trie.complete(prefix)

    def df(self) -> Tuple[int, int]:
        """(used blocks, free blocks) of the simulated disk."""
        if self._blocks_dirty:
            self.reclaim_blocks()                # report the real numbers, not garbage
        return self.store.df()

    def cache_report(self) -> Tuple[int, int, List[str]]:
        """(hits, misses, paths of cached files from most to least recently used)."""
        hits, misses = self.cache.stats()
        ids = self.cache.keys_mru_to_lru()
        paths = self._paths_of_files(set(ids))
        return hits, misses, [paths.get(i, f"<id {i}>") for i in ids]

    def _paths_of_files(self, wanted: Set[int]) -> Dict[int, str]:
        found: Dict[int, str] = {}
        stack: List[Tuple[str, DirectoryNode]] = [("/", self.root)]
        while stack and len(found) < len(wanted):
            path, directory = stack.pop()
            for name, child in directory.children.iterate_sorted():
                child_path = join_path(path, name)
                if isinstance(child, FileNode) and child.node_id in wanted:
                    found[child.node_id] = child_path
                elif isinstance(child, DirectoryNode):
                    stack.append((child_path, child))
        return found

    # ------------------------------------------------------------ TASK 5 (Member B)
    def ln_s(self, target: str, link: str) -> None:
        """Create a symbolic link `link` whose target text is `target`.
        The target need not exist. See docs/architecture.md for the rules."""
        raise NotImplementedError("ln -s is Task 5 (Member B)")

    # ------------------------------------------------------------ Task 9: history
    def undo(self) -> None:
        """Go back to the previous version. Error (nothing changes) if there is none."""
        self._switch_version(self.history.undo(self.root))

    def redo(self) -> None:
        self._switch_version(self.history.redo(self.root))

    def snapshot(self, name: str) -> None:
        """Save the current version under a name. Not a change (not undoable)."""
        self.history.snapshot(name, self.root)

    def restore(self, name: str) -> None:
        """Go back to a saved version. This is a change: undo brings the old one back."""
        self._switch_version(self.history.restore(name, self.root))
