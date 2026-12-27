import unittest
from abogida.structures.trie import Trie

class TestTrie(unittest.TestCase):
    def test_complete_is_alphabetical_and_prefix_only(self):
        t = Trie()
        for name in ["notes", "note", "nope", "readme", "n", "Notes"]:
            t.insert_name(name)
        self.assertEqual(t.complete("no"), ["nope", "note", "notes"])
        self.assertEqual(t.complete("n"), ["n", "nope", "note", "notes"])
        self.assertEqual(t.complete("zzz"), [])
        self.assertEqual(t.complete(""), ["Notes", "n", "nope", "note", "notes", "readme"])

    def test_duplicate_names_are_counted_and_listed_once(self):
        t = Trie()
        t.insert_name("a.txt")
        t.insert_name("a.txt")
        self.assertEqual(t.complete("a"), ["a.txt"])
        self.assertEqual(t.count_of("a.txt"), 2)
        t.remove_name("a.txt")                           # one copy left
        self.assertEqual(t.complete("a"), ["a.txt"])
        t.remove_name("a.txt")                           # last copy gone
        self.assertEqual(t.complete("a"), [])
        self.assertEqual(t.count_of("a.txt"), 0)

    def test_pruning_removes_dead_branches_but_keeps_live_ones(self):
        t = Trie()
        t.insert_name("car")
        t.insert_name("cart")
        t.remove_name("cart")                            # 't' branch dies, "car" stays
        self.assertEqual(t.node_count(), 3)
        self.assertEqual(t.complete("ca"), ["car"])
        t.remove_name("car")
        self.assertEqual(t.node_count(), 0)

    def test_removing_a_prefix_word_keeps_longer_words(self):
        t = Trie()
        t.insert_name("car")
        t.insert_name("cart")
        t.remove_name("car")
        self.assertEqual(t.complete("ca"), ["cart"])
        self.assertEqual(t.node_count(), 4)

    def test_error_cases_change_nothing(self):
        t = Trie()
        t.insert_name("abc")
        before = (t.node_count(), t.complete(""))
        self.assertFalse(t.remove_name("ab"))            # prefix, not a stored word
        self.assertFalse(t.remove_name("xyz"))
        self.assertEqual((t.node_count(), t.complete("")), before)
        with self.assertRaises(ValueError):
            t.insert_name("")

if __name__ == "__main__":
    unittest.main()

