class AboGidaError(Exception):
    """Base class for all AboGida errors."""
class InvalidInputError(AboGidaError):
    """path text is invalid"""
class InvalidPathError(AboGidaError):
    """the path is unusable"""
class PathNotFoundError(AboGidaError):
    """path does not exist"""
class InvalidNameError(AboGidaError):
    """file or directory name is invalid"""
class NameAlreadyExistsError(AboGidaError):
    """name is already taken in that directory"""
class InvalidCommandError(AboGidaError):
    """user entered an unknow or wrong command"""
class InvalidNodeTypeError(AboGidaError):
    """Wrong kind of node for the operation"""
class DirectoryNotEmptyError(AboGidaError):
    """Directory is not empty, it still has children"""
class DirectoryCycleError(AboGidaError):
    """Directory is already in the path of its parent"""
class SymlinkCycleError(AboGidaError):
    """following symbolic links leads to a cycle"""
class DiskFullError(AboGidaError):
    """Disk is full, not enough free blocks for a writ"""
class SnapshotNotFoundError(AboGidaError):
    """Snapshot does not exist"""
class SnapShotAlreadyExistsError(AboGidaError):
    """a Snapshot with that name already exists"""
class UndoHistoryEmptyError(AboGidaError):
    """There are no operations left to undo"""
class RedoHistoryEmptyError(AboGidaError):
    """there are no operation left to redo"""
class InvalidOperationError(AboGidaError):
    """requested operation is not permitted"""