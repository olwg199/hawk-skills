#!/usr/bin/env python3
import importlib.util
import subprocess
import sys
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent


class Repository:
    def __init__(self, root: Path):
        self.root = root
        self.git("init", "-q")
        self.git("config", "user.name", "Eval Fixture")
        self.git("config", "user.email", "fixture@example.invalid")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, relative_path: str, text: str) -> None:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def append(self, relative_path: str, text: str) -> None:
        with (self.root / relative_path).open("ab") as file:
            file.write(text.encode("utf-8"))

    def read(self, relative_path: str) -> str:
        return (self.root / relative_path).read_bytes().decode("utf-8")

    def replace(self, relative_path: str, old: str, new: str) -> None:
        text = self.read(relative_path)
        if text.count(old) != 1:
            raise ValueError(f"{relative_path} must contain {old!r} exactly once, found {text.count(old)}")
        self.write(relative_path, text.replace(old, new))

    def commit(self, message: str, paths: tuple = ("-A",)) -> None:
        self.git("add", *paths)
        self.git("commit", "-qm", message)

    def remove_tracked(self, relative_path: str) -> None:
        self.git("rm", "-q", relative_path)

    def include(self, case_name: str) -> None:
        load_build(EVALS_DIR / case_name)(self)


def load_build(case_dir: Path):
    module_name = f"scaffold_{case_dir.name.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, case_dir / "scaffold.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build


def build_case(case_dir: Path, root: Path) -> None:
    load_build(case_dir)(Repository(root))


if __name__ == "__main__":
    build_case(Path(sys.argv[1]).resolve(), Path.cwd())
