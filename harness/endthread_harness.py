import json
import os
import subprocess
from math import dist
from pathlib import Path
from random import Random
from time import perf_counter

from endstone import Player, __version__
from endstone.plugin import Plugin

WARMUP, MEASURE = 2, 4
PER_PROCESS = 25


class Harness(Plugin):
    players = ()
    api_version = ".".join(__version__.split(".")[:2])

    def on_enable(self):
        if "HARNESS_JOB" in os.environ:
            self.job = json.loads(os.environ["HARNESS_JOB"])
            self.random = Random(self.job["seed"])
            self.test = self.run()
            self.task = self.server.scheduler.run_task(self, self.step, delay=1, period=1)

    def step(self):
        start = perf_counter()
        try:
            next(self.test)
            self.own_ms = (perf_counter() - start) * 1000
            return
        except StopIteration as end:
            result = end.value
        except Exception as error:
            result = {"error": str(error)}
        self.task.cancel()
        for process in self.players:
            process.kill()
        Path("result.json").write_text(json.dumps(result))
        self.server.shutdown()

    def command(self, line):
        if not self.server.dispatch_command(self.server.command_sender, line):
            raise RuntimeError(f"command failed: {line}")

    def retry(self, line):
        while not self.server.dispatch_command(self.server.command_sender, line):
            yield

    def summon(self, mob, low, high):
        self.command(f"summon {mob} {self.random.uniform(low, high):.2f} 97 {self.random.uniform(low, high):.2f}")

    def run(self):
        self.command("tickingarea add 0 0 0 143 0 143 harness")
        self.command("gamerule domobspawning false")
        self.command("gamerule dodaylightcycle false")
        self.command("time set midnight")
        yield from self.retry("fill 8 96 8 135 96 135 stone")
        for wall in ("8 97 8 135 98 8", "8 97 135 135 98 135", "8 97 8 8 98 135", "135 97 8 135 98 135"):
            self.command(f"fill {wall} glass")
        if self.job["players"]:
            yield from self.join()
        for i in range(self.job["mobs"]):
            self.summon("cow" if i % 6 else "zombie", 12, 131)
        for line in self.job["setup"]:
            self.command(line)
        for _ in range(200):
            yield
        result = yield from getattr(self, self.job["mode"])()
        if self.stopped() or len(self.server.online_players) != self.job["players"]:
            raise RuntimeError("some fake players dropped out")
        return result

    def join(self):
        server = self.server
        details = [str(server.port), str(server.protocol_version)]
        names = [f"Fake{i}" for i in range(self.job["players"])]
        clean = {name: value for name, value in os.environ.items() if not name.startswith("LD_")}
        self.players = [
            subprocess.Popen([*self.job["play"], *details, *names[i : i + PER_PROCESS]], env=clean)
            for i in range(0, len(names), PER_PROCESS)
        ]
        while len(server.online_players) < len(names):
            if self.stopped():
                raise RuntimeError("the fake players could not join, see the log")
            yield
        for player in server.online_players:
            x, z = self.random.uniform(20, 123), self.random.uniform(20, 123)
            yield from self.retry(f"tp {player.name} {x:.2f} 97 {z:.2f}")
        self.command("effect @a resistance 1000000 255 true")

    def stopped(self):
        return any(process.poll() is not None for process in self.players)

    def mobs(self):
        return [actor for actor in self.server.level.actors if not isinstance(actor, Player)]

    def positions(self):
        return {mob.id: (mob.location.x, mob.location.z) for mob in self.mobs()}

    def speed(self):
        modes = {"normal": self.job["off"], "check": self.job["off"], "patched": self.job["on"]}
        if not self.job["on"]:
            del modes["patched"]
        ms, moved = {mode: [] for mode in modes}, {mode: [] for mode in modes}
        for _ in range(self.job["rounds"]):
            for mode in self.random.sample(list(modes), len(modes)):
                if modes[mode]:
                    self.command(modes[mode])
                for _ in range(WARMUP):
                    yield
                before, total = self.positions(), 0
                for _ in range(MEASURE):
                    yield
                    total += self.server.current_mspt - self.own_ms
                after = self.positions()
                ms[mode].append(total / MEASURE)
                moved[mode].append(sum(dist(before[i], after[i]) for i in before if i in after) / max(len(before), 1))
        return {"ms": ms, "moved": moved}

    def stress(self):
        if self.job["on"]:
            self.command(self.job["on"])
        for _ in range(self.job["seconds"] * 20):
            for _ in range(4):
                self.summon(self.random.choice(["cow", "zombie", "iron_golem", "villager", "wolf", "chicken"]), 42, 70)
            mobs = self.mobs()
            for mob in self.random.sample(mobs, min(8, max(0, len(mobs) - self.job["mobs"]))):
                mob.remove()
            yield
        return {}
