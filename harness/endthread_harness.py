import json
import os
from math import dist
from pathlib import Path
from random import Random
from time import perf_counter

from endstone import __version__
from endstone.plugin import Plugin

WARMUP, MEASURE = 2, 4


class Harness(Plugin):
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
        Path("result.json").write_text(json.dumps(result))
        self.server.shutdown()

    def command(self, line):
        if not self.server.dispatch_command(self.server.command_sender, line):
            raise RuntimeError(f"command failed: {line}")

    def summon(self, mob, low, high):
        self.command(f"summon {mob} {self.random.uniform(low, high):.2f} 97 {self.random.uniform(low, high):.2f}")

    def run(self):
        self.command("tickingarea add 0 0 0 143 0 143 harness")
        self.command("gamerule domobspawning false")
        self.command("gamerule dodaylightcycle false")
        self.command("time set midnight")
        floor = "fill 8 96 8 135 96 135 stone"
        while not self.server.dispatch_command(self.server.command_sender, floor):
            yield
        for wall in ("8 97 8 135 98 8", "8 97 135 135 98 135", "8 97 8 8 98 135", "135 97 8 135 98 135"):
            self.command(f"fill {wall} glass")
        for i in range(self.job["mobs"]):
            self.summon("cow" if i % 6 else "zombie", 12, 131)
        for line in self.job["setup"]:
            self.command(line)
        for _ in range(200):
            yield
        return (yield from getattr(self, self.job["mode"])())

    def positions(self):
        return {mob.id: (mob.location.x, mob.location.z) for mob in self.server.level.actors}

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
            mobs = self.server.level.actors
            for mob in self.random.sample(mobs, min(8, max(0, len(mobs) - self.job["mobs"]))):
                mob.remove()
            yield
        return {}
