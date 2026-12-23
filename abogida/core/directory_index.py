from typing import Any,Iterator,Optional,Tuple

class HashDirectoryIndex:
    """Children stored in a python dictionary"""
    def __init__(self,entries:Optional[dict]=None)-> None:
        self._entries=dict(entries) if entries else {} #dict(entries) makes a shlallow copy, useful when implementing cloning for snapshots
    def get(self,name:str)->Optional[Any]:
        return self._entries.get(name)
    def contains(self,name:str)->bool:
        return name in self._entries
    
    def insert(self,name:str, node:Any)-> bool: #
        is_new=name not in self._entries
        self._entries[name]=node
        return is_new
    def remove(self,name:str)-> Optional[Any]:
        return self._entries.pop(name,None)
    def count(self)->int:
        return len(self._entries)
    def iterate_sorted(self)->Iterator[Tuple[str,Any]]:
        for name in sorted(self._entries):
            yield name,self._entries[name]
    def range_query(self,first:str,last:str)-> Iterator[Tuple[str,Any]]:
        in_range=[
            name for name in self._entries
            if first<=name<=last
        ]
        for name in sorted(in_range):
            yield name, self._entries[name]
    def clone(self)->"HashDirectoryIndex":
        return HashDirectoryIndex(self._entries)
class DirectoryIndex:
    """Provides one interface for directory child storage.Hides the implementation details"""
    PROMOTION_THRESHOLD = 65 #we switch from a hash map to a B-tree after 64 children
    def __init__(self) -> None:
        self._index = HashDirectoryIndex()
    def get(self, name: str) -> Optional[Any]:
        return self._index.get(name)
    def contains(self, name: str) -> bool:
        return self._index.contains(name)
    def insert(self, name: str, node: Any) -> bool:#task for memeber  hashmap to B-tree promotion
        return self._index.insert(name, node)
    def remove(self, name: str) -> Optional[Any]:
        return self._index.remove(name)
    def count(self) -> int:
        return self._index.count()
    def iterate_sorted(self) -> Iterator[Tuple[str, Any]]:
        return self._index.iterate_sorted()
    def range_query(self, first: str, last: str) -> Iterator[Tuple[str, Any]]:
        return self._index.range_query(first, last)
    def clone(self) -> "DirectoryIndex":
        new_index = DirectoryIndex()
        new_index._index = self._index.clone()
        return new_index