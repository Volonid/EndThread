import subprocess
import sys
from pathlib import Path

LIMIT = 400
CODE = {".py", ".cpp", ".h"}


def is_test(path):
    return Path(path).name.startswith("test_")


def too_big(changes):
    size = sum(int(added) + int(removed) for added, removed, path in changes if added != "-" and not is_test(path))
    return [f"{size} changed lines, the limit is {LIMIT}"] if size > LIMIT else []


def untested(new_files, tests):
    code = [Path(path) for path in new_files if Path(path).suffix in CODE and not is_test(path)]
    return [f"{path} is new and has no test_{path.stem} file" for path in code if f"test_{path.stem}" not in tests]


def diff(*options):
    command = ["git", "diff", "--no-renames", *options, "--merge-base", "origin/dev"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.splitlines()


def run(*command):
    result = subprocess.run([sys.executable, "-m", *command], capture_output=True, text=True)
    return [result.stdout + result.stderr] if result.returncode else []


def main():
    tests = {path.stem for path in Path().rglob("test_*")}
    checks = {
        "size": too_big([line.split("\t") for line in diff("--numstat")]),
        "new files": untested(diff("--name-only", "--diff-filter=A"), tests),
        "unit tests": run("pytest", "-q"),
        "code style": run("ruff", "check") + run("ruff", "format", "--check"),
    }
    for name, problems in checks.items():
        print(f"{'FAIL' if problems else 'PASS'} {name}", *problems, sep="\n  ")
    sys.exit(any(checks.values()))


if __name__ == "__main__":
    main()
