import unittest

from abogida.core.errors import InvalidPathError
from abogida.core.path_resolver import normalize


class TestNormalize(unittest.TestCase):
    def test_examples_from_the_assignment(self):
        self.assertEqual(normalize("/", "/a/../b/./c"), "/b/c")
        self.assertEqual(normalize("/docs", "../img//x.png"), "/img/x.png")
        self.assertEqual(normalize("/docs", "../../.."), "/")
        self.assertEqual(normalize("/docs/old", "drafts/"), "/docs/old/drafts")

    def test_root_boundary_and_slashes(self):
        self.assertEqual(normalize("/", ".."), "/")
        self.assertEqual(normalize("/", "////"), "/")
        self.assertEqual(normalize("/a", "/../../b"), "/b")
        self.assertEqual(normalize("/a/b", "."), "/a/b")

    def test_relative_and_absolute(self):
        self.assertEqual(normalize("/a/b", "c/d"), "/a/b/c/d")
        self.assertEqual(normalize("/a/b", "/x"), "/x")
        self.assertEqual(normalize("/", "a//b///c/"), "/a/b/c")

    def test_empty_path_is_an_error(self):
        with self.assertRaises(InvalidPathError):
            normalize("/", "")


if __name__ == "__main__":
    unittest.main()
