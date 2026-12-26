import unittest
from abogida.core.errors import (DirectoryCycleError, DirectoryNotEmptyError, InvalidNodeTypeError,
                                 InvalidPathError, NameAlreadyExistsError, PathNotFoundError)
from abogida.core.filesystem import FileSystem
from abogida.core.nodes import DirectoryNode
from tests.helpers import fs_fingerprint, tree_fingerprint
class TestBasicCommands(unittest.TestCase):
    def setUp(self):
        self.fs = FileSystem()

    def test_assignment_example_session(self):
        fs = self.fs
        fs.mkdir("docs")
        fs.cd("docs")
        self.assertEqual(fs.pwd(), "/docs")
        fs.write("notes.txt", "hello")
        self.assertEqual(fs.cat("notes.txt"), "hello")
        fs.mv("notes.txt", "/readme.txt")
        self.assertEqual(fs.ls("/"), ["docs", "readme.txt"])
        self.assertEqual(fs.cat("/readme.txt"), "hello")

    def test_ls_is_alphabetical(self):
        for name in ["zeta", "alpha", "Mid", "beta"]:
            self.fs.mkdir(name)
        self.assertEqual(self.fs.ls(), sorted(["zeta", "alpha", "Mid", "beta"]))

    def test_write_creates_then_replaces_and_keeps_node_id(self):
        fs = FileSystem(max_undo=0)                           
        fs.write("f", "one")
        first_id = fs.resolver.lookup(fs.root, "/f").node_id
        fs.write("f", "two")
        self.assertEqual(fs.cat("f"), "two")
        self.assertEqual(fs.resolver.lookup(fs.root, "/f").node_id, first_id)
        fs.reclaim_blocks()
        self.assertEqual(fs.store.used_blocks(), 1)          

    def test_empty_file_uses_no_blocks_and_utf8_size(self):
        self.fs.touch("e")
        self.assertEqual(self.fs.store.used_blocks(), 0)
        self.assertEqual(self.fs.cat("e"), "")
        self.fs.write("u", "é")
        self.assertEqual(self.fs.resolver.lookup(self.fs.root, "/u").size_bytes, 2)

    def test_touch_existing_file_does_nothing(self):
        self.fs.write("f", "data")
        before = fs_fingerprint(self.fs)
        self.fs.touch("f")
        self.assertEqual(fs_fingerprint(self.fs), before)

    def test_rm_file_and_empty_directory(self):
        fs = FileSystem(max_undo=0)
        fs.write("f", "x")
        fs.mkdir("d")
        fs.rm("f")
        fs.rm("d")
        self.assertEqual(fs.ls(), [])
        fs.reclaim_blocks()
        self.assertEqual(fs.store.used_blocks(), 0)

    def test_mv_rename_and_move_directory(self):
        self.fs.mkdir("a")
        self.fs.mkdir("b")
        self.fs.write("a/f", "x")
        self.fs.mv("a", "/b/a2")
        self.assertEqual(self.fs.ls("/b"), ["a2"])
        self.assertEqual(self.fs.cat("/b/a2/f"), "x")
        self.fs.mv("/b/a2", "/b/a3")                     
        self.assertEqual(self.fs.ls("/b"), ["a3"])

    def test_relative_paths_use_normalize(self):
        self.fs.mkdir("a")
        self.fs.mkdir("a/b")
        self.fs.cd("a/b")
        self.fs.write("../x.txt", "hi")
        self.assertEqual(self.fs.cat("/a/x.txt"), "hi")
        self.fs.cd("../..")
        self.assertEqual(self.fs.pwd(), "/")


class TestErrorsLeaveTreeUnchanged(unittest.TestCase):
    def setUp(self):
        self.fs = FileSystem()
        self.fs.mkdir("d")
        self.fs.mkdir("d/sub")
        self.fs.write("d/f", "data")
        self.fs.write("g", "other")
        self.before = fs_fingerprint(self.fs)

    def assertFails(self, error, func, *args):
        with self.assertRaises(error):
            func(*args)
        self.assertEqual(fs_fingerprint(self.fs), self.before)

    def test_mkdir_errors(self):
        self.assertFails(NameAlreadyExistsError, self.fs.mkdir, "d")
        self.assertFails(PathNotFoundError, self.fs.mkdir, "missing/x")
        self.assertFails(InvalidNodeTypeError, self.fs.mkdir, "g/x")
        self.assertFails(InvalidPathError, self.fs.mkdir, "/")

    def test_cat_cd_ls_errors(self):
        self.assertFails(PathNotFoundError, self.fs.cat, "nope")
        self.assertFails(InvalidNodeTypeError, self.fs.cat, "d")
        self.assertFails(InvalidNodeTypeError, self.fs.cd, "g")
        self.assertFails(PathNotFoundError, self.fs.cd, "nope")
        self.assertFails(PathNotFoundError, self.fs.ls, "nope")

    def test_write_and_touch_errors(self):
        self.assertFails(InvalidNodeTypeError, self.fs.write, "d", "x")
        self.assertFails(PathNotFoundError, self.fs.write, "missing/f", "x")
        self.assertFails(InvalidNodeTypeError, self.fs.touch, "d")

    def test_rm_errors(self):
        self.assertFails(DirectoryNotEmptyError, self.fs.rm, "d")
        self.assertFails(PathNotFoundError, self.fs.rm, "nope")
        self.assertFails(InvalidPathError, self.fs.rm, "/")

    def test_mv_errors(self):
        self.assertFails(DirectoryCycleError, self.fs.mv, "d", "d/sub/x")
        self.assertFails(DirectoryCycleError, self.fs.mv, "d", "d")
        self.assertFails(NameAlreadyExistsError, self.fs.mv, "g", "d")      
        self.assertFails(NameAlreadyExistsError, self.fs.mv, "g", "d/f")
        self.assertFails(PathNotFoundError, self.fs.mv, "nope", "x")
        self.assertFails(PathNotFoundError, self.fs.mv, "g", "missing/x")
        self.assertFails(InvalidPathError, self.fs.mv, "/", "x")


class TestPersistence(unittest.TestCase):
    """Path copying: a change must never alter an older root."""

    def test_old_root_is_untouched_and_unchanged_parts_are_shared(self):
        fs = FileSystem()
        fs.mkdir("a")
        fs.mkdir("b")
        fs.write("a/f", "x")
        old_root = fs.root
        old_fp = tree_fingerprint(old_root)
        fs.write("b/g", "y")
        self.assertIsNot(fs.root, old_root)
        self.assertEqual(tree_fingerprint(old_root), old_fp)            
        self.assertIs(fs.root.children.get("a"), old_root.children.get("a"))   
        self.assertIsNot(fs.root.children.get("b"), old_root.children.get("b"))  

    def test_cwd_moves_to_nearest_surviving_parent(self):
        fs = FileSystem()
        fs.mkdir("a")
        fs.mkdir("a/b")
        fs.cd("/a/b")
        fs.rm("/a/b")
        self.assertEqual(fs.pwd(), "/a")
        fs.cd("/")
        fs.mkdir("x")
        fs.cd("x")
        fs.mv("/x", "/y")
        self.assertEqual(fs.pwd(), "/")

    def test_node_ids_are_never_reused(self):
        fs = FileSystem()
        fs.mkdir("a")
        id_a = fs.resolver.lookup(fs.root, "/a").node_id
        fs.rm("a")
        fs.mkdir("a")
        self.assertNotEqual(fs.resolver.lookup(fs.root, "/a").node_id, id_a)
        self.assertIsInstance(fs.root, DirectoryNode)


if __name__ == "__main__":
    unittest.main()
