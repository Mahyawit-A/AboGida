from abogida.core.nodes import DirectoryNode, FileNode

root = DirectoryNode(1)
root.children.insert("b.txt", FileNode(2))
root.children.insert("a.txt", FileNode(3))

print([name for name, _ in root.children.iterate_sorted()])

copy = root.clone()
copy.children.remove("a.txt")

print(root.children.count(), copy.children.count())

print(root.children.get("b.txt") is copy.children.get("b.txt"))