import glob
import os
import shlex
import shutil
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class DosShell:
    def __init__(self, config=None):
        config = config or {
            "system_name": "WT/OS",
            "version": "1.0",
            "startup_directory": ".",
            "show_banner": True,
        }
        self.system_name = config["system_name"]
        self.version_text = f"{self.system_name} version {config['version']}"
        startup_directory = Path(config["startup_directory"])
        if not startup_directory.is_absolute():
            startup_directory = ROOT / startup_directory
        self.cwd = startup_directory.resolve()
        if not self.cwd.is_dir():
            raise NotADirectoryError(f"Startup directory not found: {self.cwd}")
        self.show_banner = config["show_banner"]
        self.running = True

    def prompt(self):
        return f"{self.cwd}> "

    def parse(self, line):
        lexer = shlex.shlex(line, posix=False)
        lexer.whitespace_split = True
        lexer.commenters = ""
        arguments = list(lexer)
        return [
            argument[1:-1]
            if len(argument) >= 2 and argument[0] == argument[-1] == '"'
            else argument
            for argument in arguments
        ]

    def resolve(self, value):
        path = Path(value)
        if not path.is_absolute():
            path = self.cwd / path
        return path.resolve()

    def matches(self, value):
        path = self.resolve(value)
        if glob.has_magic(str(path)):
            return [Path(match) for match in glob.glob(str(path))]
        return [path]

    def dispatch(self, line):
        try:
            arguments = self.parse(line)
            if not arguments:
                return
            command = arguments[0].lower()
            args = arguments[1:]

            handlers = {
                "help": self.help,
                "/?": self.help,
                "cls": self.clear,
                "clear": self.clear,
                "dir": self.directory,
                "ls": self.directory,
                "cd": self.change_directory,
                "chdir": self.change_directory,
                "md": self.make_directory,
                "mkdir": self.make_directory,
                "rd": self.remove_directory,
                "rmdir": self.remove_directory,
                "type": self.show_file,
                "cat": self.show_file,
                "copy": self.copy_file,
                "move": self.move_file,
                "ren": self.rename_file,
                "rename": self.rename_file,
                "del": self.delete_file,
                "erase": self.delete_file,
                "touch": self.touch_file,
                "echo": self.echo,
                "ver": self.version,
                "sysinfo": self.system_info,
                "date": self.show_date,
                "time": self.show_time,
                "vol": self.volume,
                "tree": self.tree,
                "exit": self.exit,
                "quit": self.exit,
            }
            handler = handlers.get(command)
            if handler is None:
                print(f"'{arguments[0]}' is not recognized. Type HELP for a list of commands.")
                return
            handler(args)
        except (OSError, ValueError) as error:
            print(f"WT/OS: {error}")

    def help(self, _args):
        print(
            "Commands:\n"
            "  DIR [path]             List files and directories\n"
            "  CD [path]              Show or change the current directory\n"
            "  MD, MKDIR <path>        Create a directory\n"
            "  RD, RMDIR <path>        Remove an empty directory\n"
            "  TYPE <file>             Display a text file\n"
            "  COPY <source> <dest>    Copy a file\n"
            "  MOVE <source> <dest>    Move a file or directory\n"
            "  REN <old> <new>         Rename a file or directory\n"
            "  DEL <file>              Delete a file (wildcards supported)\n"
            "  TOUCH <file>            Create an empty file if needed\n"
            "  TREE [path]             Display a directory tree\n"
            "  ECHO <text>             Display text\n"
            "  CLS                     Clear the screen\n"
            "  VER, SYSINFO             Show system version\n"
            "  DATE, TIME, VOL          Show date, time, or drive\n"
            "  HELP, /?                 Show this help\n"
            "  EXIT, QUIT               Leave WT/OS"
        )

    def clear(self, _args):
        if os.name == "nt":
            os.system("cls")
        else:
            print("\033[2J\033[H", end="")

    def directory(self, args):
        target = self.resolve(args[0]) if args else self.cwd
        if target.is_dir():
            entries = sorted(target.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
        elif glob.has_magic(str(target)):
            entries = [Path(match) for match in glob.glob(str(target))]
        elif target.exists():
            entries = [target]
        else:
            print(f"File not found: {target}")
            return

        print(f" Directory of {target if target.is_dir() else target.parent}")
        file_count = 0
        total_size = 0
        for entry in entries:
            modified = datetime.fromtimestamp(entry.stat().st_mtime).strftime("%m/%d/%Y  %I:%M %p")
            if entry.is_dir():
                size = "<DIR>"
            else:
                size = f"{entry.stat().st_size:,}"
                file_count += 1
                total_size += entry.stat().st_size
            print(f"{modified:20} {size:>12}  {entry.name}")
        print(f"       {file_count} File(s)  {total_size:,} bytes")
        print(f"       {sum(entry.is_dir() for entry in entries)} Dir(s)")

    def change_directory(self, args):
        if not args:
            print(self.cwd)
            return
        if len(args) != 1:
            print("Usage: CD [path]")
            return
        target = self.resolve(args[0])
        if not target.is_dir():
            print(f"The system cannot find the path specified: {target}")
            return
        self.cwd = target

    def make_directory(self, args):
        if not args:
            print("Usage: MD <path> [path ...]")
            return
        for value in args:
            self.resolve(value).mkdir()

    def remove_directory(self, args):
        if not args:
            print("Usage: RD <path>")
            return
        for value in args:
            self.resolve(value).rmdir()

    def show_file(self, args):
        if not args:
            print("Usage: TYPE <file>")
            return
        for value in args:
            path = self.resolve(value)
            if not path.is_file():
                print(f"File not found: {path}")
                continue
            print(path.read_text(encoding="utf-8", errors="replace"), end="")

    def copy_file(self, args):
        if len(args) != 2:
            print("Usage: COPY <source> <destination>")
            return
        source = self.resolve(args[0])
        destination = self.resolve(args[1])
        if not source.is_file():
            print(f"File not found: {source}")
            return
        if destination.is_dir():
            destination = destination / source.name
        shutil.copy2(source, destination)
        print(f"        {source} -> {destination}")

    def move_file(self, args):
        if len(args) != 2:
            print("Usage: MOVE <source> <destination>")
            return
        source = self.resolve(args[0])
        destination = self.resolve(args[1])
        if not source.exists():
            print(f"File not found: {source}")
            return
        if destination.is_dir():
            destination = destination / source.name
        shutil.move(str(source), str(destination))
        print(f"        {source} -> {destination}")

    def rename_file(self, args):
        if len(args) != 2:
            print("Usage: REN <old name> <new name>")
            return
        source = self.resolve(args[0])
        if not source.exists():
            print(f"File not found: {source}")
            return
        if Path(args[1]).name != args[1]:
            print("The new name must not include a path.")
            return
        source.rename(source.with_name(args[1]))

    def delete_file(self, args):
        if not args:
            print("Usage: DEL <file> [file ...]")
            return
        for value in args:
            paths = self.matches(value)
            if not paths:
                print(f"File not found: {value}")
                continue
            for path in paths:
                if path.is_dir():
                    print(f"Access denied: {path} is a directory.")
                elif path.is_file():
                    path.unlink()
                    print(f"Deleted: {path}")
                else:
                    print(f"File not found: {path}")

    def touch_file(self, args):
        if not args:
            print("Usage: TOUCH <file> [file ...]")
            return
        for value in args:
            self.resolve(value).touch(exist_ok=True)

    def echo(self, args):
        print(" ".join(args))

    def version(self, _args):
        print(self.version_text)

    def system_info(self, _args):
        print(f"{self.version_text}\nPython {sys.version.split()[0]} on {sys.platform}")

    def show_date(self, _args):
        print(datetime.now().strftime("%a %m/%d/%Y"))

    def show_time(self, _args):
        print(datetime.now().strftime("%I:%M:%S %p"))

    def volume(self, _args):
        print(f"Volume in drive {self.cwd.drive or 'current'}")
        print(f"Volume serial number: WTOS-0001")

    def tree(self, args):
        root = self.resolve(args[0]) if args else self.cwd
        if not root.is_dir():
            print(f"Path not found: {root}")
            return
        print(root)
        for current, directories, files in os.walk(root):
            directories.sort(key=str.lower)
            files.sort(key=str.lower)
            current_path = Path(current)
            depth = len(current_path.relative_to(root).parts)
            for name in directories:
                print(f"{'  ' * depth}+-- {name}")
            for name in files:
                print(f"{'  ' * depth}+-- {name}")

    def exit(self, _args):
        self.running = False

    def run(self):
        if self.show_banner:
            print(f"Welcome to {self.system_name}!  {self.version_text}")
        print("Type HELP for available commands.\n")

        while self.running:
            try:
                self.dispatch(input(self.prompt()))
            except EOFError:
                print()
                self.exit([])
            except KeyboardInterrupt:
                print()


def main(config=None):
    DosShell(config).run()


if __name__ == "__main__":
    main()
