# Entity systems

BDS uses the EnTT library. 670 systems sit in one collection (vtable `0xfd4f810`), owned by `EntitySystems` (vtable `0xfa3b950`). **L**

## How they run

- `EntitySystems::tick` `0x71b4530` picks a category. `0xdbff910` walks its list in registration order and `0xdbffbc0` runs each system. No queue, worker or reordering exists in that path. **L**
- A system can name one component as a skip rule: skip if nothing has it (267 systems), or skip and clear it (42 systems). About 300 of 655 are skipped in a normal tick. **S**, the count is **L** `?`
- The runner itself was 0.6% of the server thread under load, so there is little to gain there. **L**
- Per-system timing is built in but off. The switch is the byte at `EntitySystems+0x58`. **L**

## Categories

| Id | Systems | Runs |
|---|---|---|
| 0 | 655 | Once per level tick **L** |
| 1 | 456 | Movement catch-up `0x71b4d00`, outside the level tick **L** |
| 2, 3 | 332, 545 | Movement correction replay, and the editor or paused tick. Never seen running **C** |
| 5 | 4 | Upgrade steps, called by system 7 **S** |
| 4, 6 to 12 | 5 to 76 | For one entity, when actor code needs it: move, ride, liquids, jump **L** |

Movement catch-up starts whenever a player has input waiting, after a tick and between ticks. Nearly all player movement happens here. **L**

- One run handles every waiting player at once: about 0.4 ms, plus 0.07 ms per moving player. **R** Players in one process stay in step and cost 1 run per tick. Players in 7 processes cost 3.4 runs per tick **L**, and 21% of the server thread against 38% for the normal tick **L** `?`.
- When ticks are slow it may repeat up to 41 times per call, so a lagging server does more of it. **S**

## Declared access and the blocking flag

Each system stores which components it filters on, reads, writes and adds or removes. BDS does not use any of it to schedule work: watching two systems' records in memory showed no reads while ticking. **L** No other code was found that uses it. **I**

- 80 systems are flagged blocking. They are exactly the 80 that declare nothing. **L** The name `mBlocking` is **C**.
- They hold about 70% of the entity system time: mob AI, motion sync and the old per-actor tick lead. **L**
- The other declarations cannot be trusted. 100 systems declare writing `ActorOwnerComponent`, which hands them the whole actor. `CheckFallDamageSystem` runs nine more systems per mob and declares none of what they write. **L**
- Even on paper, keeping the order needs 400 steps for 655 systems, or 302 if the flag is ignored. **I** EndThread tests put the best case for threading by declaration between 1.03x and 1.09x. **R**

## Storage

- Component ids are the 32-bit FNV-1a hash of the type name, so an id in the code can be turned back into a name. **S**
- Some storages delete in place and keep addresses stable. Others swap the last entry in, so addresses move. **L** `?`
- Adding and removing takes effect at once. Systems defer work by tagging entities and cleaning up later. **I**
- Some systems keep working state in the system object, so one object cannot run on two threads. Checked for `MoveCollisionSystem`. **S**

## Run order

| Index | Stage |
|---|---|
| 0 to 14 | Start, chunk ticking (1), mark global actors (11) |
| 15 to 107 | Player tick policy, passengers, vehicles |
| 108 to 183 | Liquids, rails, first move pass |
| 184 to 302 | Player input, AI step, jumping |
| 303 | Old per-actor tick |
| 304 to 448 | Travel, second move pass, drag, gravity, pushing |
| 449 to 502 | Passengers, inside-block effects, attributes |
| 503 to 612 | Mob AI (506), navigation (511), controls (512 to 514), sensors (518), despawn (582) |
| 613 to 625 | Movement corrections, player broadcast (614), motion sync (622) |
| 626 to 669 | Death, cleanup, dimension changes |

The move pass is registered twice (139 to 177 and 348 to 386) with the same code, so a profile cannot tell the two apart. **L**
