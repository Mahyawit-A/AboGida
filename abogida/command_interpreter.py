import shlex
from typing import Callable, Dict, List

from abogida.core.errors import AboGidaError
from abogida.core.filesystem import FileSystem

HELP_TEXT = """Commands:
  mkdir <path>                 create a directory
  touch <path>                 create an empty file (nothing if it exists)
  write <path> "<text>"        create or replace a file's content
  cat <path>                   print a file
  ls [path]                    list names, alphabetical
  ls --range <first> <last> [path]   list names between two values
  cd [path]                    change directory (no argument: go to /)
  pwd                          print the current directory
  rm [-r] <path>               remove a file or empty directory (-r: with everything below)
  mv <source> <destination>    move or rename
  find [-L] <path> <name>      breadth-first search, shallowest first (-L follows links)
  du [--iterative] <path>      total bytes of files below the path
  complete <prefix>            names starting with the prefix
  ln -s <target> <link>        create a symbolic link
  df                           used and free disk blocks
  cache                        cache hits, misses and contents
  undo | redo                  step through history
  snapshot <name> | restore <name>
  help | exit"""


class UsageError(Exception):
    """Wrong arguments for a command; the message is the usage line."""
class CommandInterpreter:
    def __init__(self, fs: FileSystem) -> None:
        self.fs = fs
        self.running = True
        self._commands: Dict[str, Callable[[List[str]], str]] = {
            "mkdir": self._mkdir, "touch": self._touch, "write": self._write,
            "cat": self._cat, "ls": self._ls, "cd": self._cd, "pwd": self._pwd,
            "rm": self._rm, "mv": self._mv, "find": self._find, "du": self._du,
            "complete": self._complete, "ln": self._ln, "df": self._df,
            "cache": self._cache, "undo": self._undo, "redo": self._redo,
            "snapshot": self._snapshot, "restore": self._restore,
            "help": self._help, "exit": self._exit, "quit": self._exit,
        }

    def prompt(self) -> str:
        return self.fs.pwd() + "> "
    def execute(self, line: str) -> str:
        try:
            parts = shlex.split(line)
        except ValueError as problem:               
            return f"error: {problem}"
        if not parts:
            return ""
        handler = self._commands.get(parts[0])
        if handler is None:
            return f"error: unknown command '{parts[0]}' (type help)"
        try:
            return handler(parts[1:])
        except UsageError as problem:
            return f"usage: {problem}"
        except AboGidaError as problem:
            return f"error: {problem}"
        except NotImplementedError as problem:
            return f"not implemented yet: {problem}"

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _need(args: List[str], count: int, usage: str) -> None:
        if len(args) != count:
            raise UsageError(usage)

    # ---------------------------------------------------------------- commands
    def _mkdir(self, args: List[str]) -> str:
        self._need(args, 1, "mkdir <path>")
        self.fs.mkdir(args[0])
        return ""

    def _touch(self, args: List[str]) -> str:
        self._need(args, 1, "touch <path>")
        self.fs.touch(args[0])
        return ""

    def _write(self, args: List[str]) -> str:
        self._need(args, 2, 'write <path> "<text>"')
        self.fs.write(args[0], args[1])
        return ""

    def _cat(self, args: List[str]) -> str:
        self._need(args, 1, "cat <path>")
        return self.fs.cat(args[0])

    def _ls(self, args: List[str]) -> str:
        name_range = None
        if "--range" in args:
            i = args.index("--range")
            if len(args) < i + 3:
                raise UsageError("ls --range <first> <last> [path]")
            name_range = (args[i + 1], args[i + 2])
            args = args[:i] + args[i + 3:]
        if len(args) > 1:
            raise UsageError("ls [--range <first> <last>] [path]")
        return " ".join(self.fs.ls(args[0] if args else ".", name_range))

    def _cd(self, args: List[str]) -> str:
        if len(args) > 1:
            raise UsageError("cd [path]")
        self.fs.cd(args[0] if args else "/")
        return ""

    def _pwd(self, args: List[str]) -> str:
        self._need(args, 0, "pwd")
        return self.fs.pwd()

    def _rm(self, args: List[str]) -> str:
        recursive = "-r" in args
        paths = [a for a in args if a != "-r"]
        self._need(paths, 1, "rm [-r] <path>")
        self.fs.rm(paths[0], recursive=recursive)
        return ""

    def _mv(self, args: List[str]) -> str:
        self._need(args, 2, "mv <source> <destination>")
        self.fs.mv(args[0], args[1])
        return ""

    def _find(self, args: List[str]) -> str:
        follow = "-L" in args
        rest = [a for a in args if a != "-L"]
        self._need(rest, 2, "find [-L] <path> <name>")
        return "\n".join(self.fs.find(rest[0], rest[1], follow_links=follow))

    def _du(self, args: List[str]) -> str:
        iterative = "--iterative" in args
        rest = [a for a in args if a != "--iterative"]
        if len(rest) > 1:
            raise UsageError("du [--iterative] [path]")
        return str(self.fs.du(rest[0] if rest else ".", iterative=iterative))

    def _complete(self, args: List[str]) -> str:
        self._need(args, 1, "complete <prefix>")
        return " ".join(self.fs.complete(args[0]))

    def _ln(self, args: List[str]) -> str:
        if len(args) != 3 or args[0] != "-s":
            raise UsageError("ln -s <target> <link>")
        self.fs.ln_s(args[1], args[2])
        return ""

    def _df(self, args: List[str]) -> str:
        self._need(args, 0, "df")
        used, free = self.fs.df()
        return f"used: {used} blocks, free: {free} blocks"

    def _cache(self, args: List[str]) -> str:
        self._need(args, 0, "cache")
        hits, misses, paths = self.fs.cache_report()
        listing = " ".join(paths) if paths else "(empty)"
        return f"hits: {hits}, misses: {misses}\ncached (most to least recent): {listing}"

    def _undo(self, args: List[str]) -> str:
        self._need(args, 0, "undo")
        self.fs.undo()
        return ""

    def _redo(self, args: List[str]) -> str:
        self._need(args, 0, "redo")
        self.fs.redo()
        return ""

    def _snapshot(self, args: List[str]) -> str:
        self._need(args, 1, "snapshot <name>")
        self.fs.snapshot(args[0])
        return ""

    def _restore(self, args: List[str]) -> str:
        self._need(args, 1, "restore <name>")
        self.fs.restore(args[0])
        return ""

    def _help(self, args: List[str]) -> str:
        return HELP_TEXT

    def _exit(self, args: List[str]) -> str:
        self.running = False
        return "bye"
