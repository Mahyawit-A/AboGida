"""Shared test tools."""
def tree_fingerprint(node):
    """A nested tuple describing the whole tree. Equal fingerprints = identical trees."""
    if node.kind == "directory":
        return ("dir", node.node_id,
                tuple((name, tree_fingerprint(child))
                      for name, child in node.children.iterate_sorted()))
    if node.kind == "file":
        return ("file", node.node_id, node.first_block, node.size_bytes)
    return ("link", node.node_id, node.target_path)


def fs_fingerprint(fs):
    """Tree + current directory + number of used blocks."""
    return (tree_fingerprint(fs.root), fs.cwd, fs.store.used_blocks())


def tree_name_counts(root):
    """{name: how many times it appears} over files and directories (not symlinks)."""
    counts = {}
    stack = [root]
    while stack:
        directory = stack.pop()
        for name, child in directory.children.iterate_sorted():
            if child.kind != "symlink":
                counts[name] = counts.get(name, 0) + 1
            if child.kind == "directory":
                stack.append(child)
    return counts


def assert_trie_matches_tree(test, fs):
    """The Trie must hold exactly the names (and counts) found by walking the tree."""
    expected = tree_name_counts(fs.root)
    test.assertEqual(fs.trie.complete(""), sorted(expected))
    for name, count in expected.items():
        test.assertEqual(fs.trie.count_of(name), count, name)
