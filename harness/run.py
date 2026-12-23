"""Tests EndThread on a server.

python run.py speed --server bds --plugin endthread.so --off "..." --on "..."
python run.py stress --server bds --plugin endthread.so --on "..."
"""

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from math import exp, log, sqrt
from pathlib import Path
from statistics import mean, stdev

PROPERTIES = """level-type=FLAT
level-seed=1
online-mode=false
allow-list=false
allow-cheats=true
difficulty=easy
enable-lan-visibility=false
server-port=19199
max-players=1000
"""


def compare(normal, patched):
    logs = [log(n / p) for n, p in zip(normal, patched, strict=True)]
    ratio = exp(mean(logs))
    return ratio, ratio * 2 * stdev(logs) / sqrt(len(logs))


def judge(speedup, margin, check, check_margin, max_slowdown):
    if abs(speedup - 1) <= max(margin, abs(check - 1) + check_margin):
        return "PASS: no measurable difference"
    if speedup > 1:
        return "PASS: faster"
    return "PASS: slightly slower" if speedup > 1 - max_slowdown else "FAIL: too slow"


def play(args, folder):
    shutil.copytree(args.server, folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("worlds", "plugins", "logs"))
    (folder / "server.properties").write_text(PROPERTIES)
    config = folder / "endstone.toml"
    config.write_text(re.sub("connection-throttle = .*", "connection-throttle = 0", config.read_text()))
    (folder / "plugins").mkdir()
    for plugin in args.plugin:
        shutil.copy(plugin, folder / "plugins")
    job = {name: getattr(args, name) for name in ("mode", "on", "off", "mobs", "players", "rounds", "seconds", "seed")}
    job["play"] = [sys.executable, str(Path(__file__).with_name("players.py"))]
    job["setup"] = args.setup.read_text().splitlines() if args.setup else []
    with open(folder / "server.log", "w") as output:
        server = subprocess.Popen(
            [sys.executable, "-m", "endstone", "-y", "--no-interactive", "-s", folder],
            env=os.environ | {"HARNESS_JOB": json.dumps(job)},
            stdout=output,
            stderr=output,
            start_new_session=True,
        )
        try:
            crashed = server.wait(120 + 3 * args.seconds + 2 * args.rounds) != 0
        except subprocess.TimeoutExpired:
            crashed = True
        with contextlib.suppress(ProcessLookupError):
            os.killpg(server.pid, signal.SIGKILL)
    result = folder / "result.json"
    return None if crashed or not result.exists() else json.loads(result.read_text())


def report(args, result):
    if result is None:
        return "FAIL: the server crashed or hung"
    if "error" in result:
        return "FAIL: " + result["error"]
    if args.mode == "stress":
        return f"PASS: survived {args.seconds} seconds"
    ms = result["ms"]
    for mode in ms:
        print(f"{mode:8} {mean(ms[mode]):6.2f} ms per tick, mobs moved {mean(result['moved'][mode]):.3f} blocks")
    check = compare(ms["normal"], ms["check"])
    print("noise    {:.3f}x +-{:.3f}".format(*check))
    if "patched" not in ms:
        return "PASS: nothing to compare, this only shows the noise"
    speedup = compare(ms["normal"], ms["patched"])
    print("speedup  {:.3f}x +-{:.3f}".format(*speedup))
    return judge(*speedup, *check, args.max_slowdown)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["speed", "stress"])
    parser.add_argument("--server", type=Path, required=True, help="folder where endstone has been started once")
    parser.add_argument("--plugin", action="append", default=[], help="plugin file to test")
    parser.add_argument("--on", default="", help="command that turns the patch on")
    parser.add_argument("--off", default="", help="command that turns the patch off")
    parser.add_argument("--mobs", type=int, default=200)
    parser.add_argument("--players", type=int, default=100, help="fake players walking around")
    parser.add_argument("--setup", type=Path, help="file with extra server commands to run first, one per line")
    parser.add_argument("--rounds", type=int, default=200, help="speed: times each mode is measured")
    parser.add_argument("--seconds", type=int, default=60, help="stress: how long it runs")
    parser.add_argument("--max-slowdown", type=float, default=0.10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", type=Path, help="save all measurements to this file")
    args = parser.parse_args()

    folder = Path(tempfile.mkdtemp(prefix="endthread-harness-"))
    result = play(args, folder)
    if args.json:
        args.json.write_text(json.dumps(result))
    verdict = report(args, result)
    print(verdict)
    if verdict.startswith("FAIL"):
        sys.exit(f"the server's log is in {folder}")
    shutil.rmtree(folder)


if __name__ == "__main__":
    main()
