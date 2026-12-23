# Actors, mob AI and scripts

## What makes an actor tick

1. A ticking chunk puts `ActorTickNeededComponent` on every actor in it. Global actors get it from system 11 instead. **S**
2. System 303 runs `Actor::tick` `0xb72d070` on marked actors, then adds `ActorTickedComponent`. **S**
3. AI, navigation, sensors and despawn only look at actors with `ActorTickedComponent`. **S**

So removing the first mark skips the whole mob. Endstone's unreleased activation range does exactly that. **C**

`Mob::normalTick` `0xc0c7290` only does upkeep and target checks. Jumping, travel, pushing, navigation and AI are separate systems. Hooking `normalTick` or `aiStep` misses most of a mob's cost. **S**

## Mob AI

`GoalSelectorSystem` (506, `0x717df70`) visits every ticked mob on every tick. Nothing is spread over ticks. **L**

Per mob, `0x717e240` picks goals `0x717d5d0` and runs them `0x717dc30`, first for target goals, then for the rest. Goals run after movement, so a decision moves the mob on the next tick. **I**

### Three costs that repeat work

| What | Where | Evidence |
|---|---|---|
| **Target search every tick.** A mob that already has a target repeats the full search if its goal has `reselect_targets` (19 vanilla mob types, 20 with the prioritized variant). `scan_interval` only applies without a target | `0xbfa6cd0`, search `0xbfa64d0` | **L** 8.5% of samples |
| **Path find before the spear check.** The spear goal runs the whole melee check, including a full path find, and only then checks for a spear | `0x45e8370` | **L** 5.0% of samples, 61% of path finds with 20 husks |
| **Player lookups always miss.** Players are not in the dimension's id map, so each lookup walks the whole player list. About 20 lookups per mob per tick | `0xcc767a0` | **L** 6.7% of samples |

They overlap, so do not add them up. Samples are from 25 fake players and 400 mobs. A search fetches every mob and player in range, sorts them by distance and stops at the first match, so crowds are the worst case. **S**

- Searching less often changes behaviour, because mobs would switch targets later. Making the search cheaper does not.
- The melee check also stores a path and target, and may mark the mob persistent (`0xb7247e0`). Check that before moving the spear check. **S**

## Threading mob AI

An early attempt crashed. A later prototype runs 19 mob systems on 3 threads, 1.39x ±0.07 faster with 1,200 mobs. **R** Mobs think in parallel, and anything that changes the world finishes on the server thread in mob order. Its final build was not soak tested.

| Shared state | Why it matters |
|---|---|
| `BlockSource::getChunk` `0xcbcdc40` | Writes its one-chunk cache on a miss. Each thread needs its own `BlockSource` **S** |
| Nearby fetch `0xcbd6080`, `0xcbd56e0` | Fill scratch lists kept on the `BlockSource` **R** |
| Level random generator `0xf7b8b10` | Shared by AI, spawning and shuffles. A different draw order changes what mobs do **S** |
| Weak reference locks `0x379cd70` | Every lookup changes a shared counter, so threads fight over it **R** |
| Loaded chunk map `0xccab0c0` | No lock. Endstone's unreleased replacement also fills a map during the call **C** |
| Item registry | Reached through a thread-local pointer. Without `0xcc0e7d0` a worker sees an empty registry **S** |
| Thread checks | About 30 functions check the thread and quietly act differently **S** None showed up in traced goals **R** |
| Path finding `0xcb93200` | Only wrote its own memory, the chunk cache and reference counts in 333 traced searches **R** |
| Changing a target `0xb725d00` | Visible to other mobs at once **R** |
| Damage, explosions, events | Reach scripts and plugins, so they must stay on the server thread **I** |

Remove wasted work first, then thread what is left.

## Scripts and events

- Scripts run on `MC_SERVER` at the end of the level tick: `runJob` steps, then `system.run` callbacks and after-events, repeated until the queue is empty. **L**
- The `runJob` budget is at most 25 ms. Generators with very short steps used 80 to 90 ms per tick. **L** `?`
- Each event goes to the script handler first, then to a listener list. Endstone hooks the script handler, so it sees events before scripts do. **C**
