"""Start AboGida:  python3 main.py [--allocator bitmap|freelist] [--cache-size N]

Everything lives in memory; nothing here touches the real disk.
"""
import argparse
import sys

from abogida.command_interpreter import CommandInterpreter
from abogida.core.filesystem import FileSystem
from abogida.storage.storage_manager import StorageManager
from abogida.structures.lru_cache import LRUCache


def choose_allocator(requested):
    if requested is not None:
        return requested
    if sys.stdin.isatty():                       # ask at startup when run by hand
        answer = input("Block allocator [bitmap/freelist] (bitmap): ").strip().lower()
        if answer in ("bitmap", "freelist"):
            return answer
    return "bitmap"


def main() -> None:
    parser = argparse.ArgumentParser(description="AboGida in-memory file system")
    parser.add_argument("--allocator", choices=["bitmap", "freelist"])
    parser.add_argument("--cache-size", type=int, default=LRUCache.DEFAULT_CAPACITY,
                        help="LRU cache capacity in files (default 8)")
    args = parser.parse_args()
    if args.cache_size < 1:
        parser.error("--cache-size must be at least 1")

    allocator = choose_allocator(args.allocator)
    fs = FileSystem(StorageManager(allocator), cache_capacity=args.cache_size)
    shell = CommandInterpreter(fs)
    print(f"AboGida ready ({allocator} allocator, cache of {args.cache_size}). Type help.")
    while shell.running:
        try:
            line = input(shell.prompt())
        except EOFError:
            break
        except KeyboardInterrupt:
            print()
            continue
        output = shell.execute(line)
        if output:
            print(output)


if __name__ == "__main__":
    main()
