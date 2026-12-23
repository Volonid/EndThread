# Threading mobs

What a working prototype had to handle to run 19 mob systems on several threads. It comes from one EndThread prototype, so everything here is **R** unless marked. Nobody has tried to break it yet.

## Results

| Threads | 1,200 mobs, no players | 600 mobs, 25 players |
|---|---|---|
| 2 | 1.25x ±0.05 | 1.21x ±0.06 |
| 3 | 1.39x ±0.07 | 1.31x ±0.06 |
| 4 | 1.41x ±0.06 | Not run |

Measured on 4 cores, against 0.99x for the unmodified server tested against itself. With no extra threads the prototype costs about 6%.

It ran 7 minutes with about 300 mobs and 6 players without a crash, but on an earlier build than the one timed above.

## How it works

1. Each system hands its mobs out to the server thread and the workers.
2. A mob that is about to change something shared stops and waits.
3. When every mob has thought, the waiting ones finish on the server thread, in mob order.

Systems by index: 188, 245, 303, 357, 429, 485, 489, 506, 511, 512, 513, 514, 518, 524, 535, 582, 585, 600, 619. In 303, players, lightning, evoker fangs and TNT minecarts stay on the server thread.

## What mobs share

| State | Where | Handled by |
|---|---|---|
| One-chunk cache | `BlockSource+0xc8`, `0xcbcdc40` | Private copy |
| Scratch lists for nearby searches | `BlockSource+0x48`, `+0x100`, `+0x130` | Private copy |
| Random generator | `0xf7b8b10` | One stream per mob |
| Item registry | Thread-local, read by `0xc537130` | Set on each worker |
| Move system lists | System `+0x8`, `+0x20`, `+0x38`, `+0x50` | Private copy |
| Reference counts on the registry and dimension | `0x379cd70` | Private counter |
| Temporary actor set | `Level+0x260`, `0xcb95c50`, `0xcb95c80` | Lock |
| Spawner mob count | `0xcbc3ae0` | Lock |
| Pushing other mobs | `0x6e08310` | Saved up, replayed in order |

## What has to finish on the server thread

| Action | Where |
|---|---|
| Changing target | `0xb725d00` |
| Melee and damage | `0xc0f81f0`, `0xb719a00`, `0xc0eb1f0`, `0xb734780` |
| Health, effects, fire | `0xbd5f310`, `0xb7582f0`, `0x7081f40` |
| Explosions | `0xcb93d00` |
| Spawning, removing, despawning | `0xae886d0`, `0xb72a1a0`, `0xb74e110` |
| Events and vibrations | `0xaf286f0`, `0xc6be760`, `0xc654f00` |
| Packets and level events | `0xcc79d20`, `0x871bc20`, `0xcb41330`, `0xcb93790` |
| Adding or removing components | `0x411f6a0`, `0x411f350` |

## Not vanilla, or not proven

- **Random numbers differ.** Each mob gets its own even stream, so odds match but outcomes do not.
- **Shared effects land later.** They run after every mob has finished the system, not between mobs.
- **One event is skipped on workers.** A script or plugin listening to the per-actor tick would miss it.
- **Combat is unproven.** Movement matched vanilla, but two vanilla runs differed by 27% in hits, so the test could not tell.
- **One crash is unexplained.** A chunk save failed once on an early build. Threading is not ruled out.
- **Endstone's next chunk map has no lock** and would probably crash the workers.
- Not tested: more than 4 cores, Windows, real players, add-ons, the Nether, the End.
