# Threads

A vanilla server on 4 cores runs 20 threads. **L** With 10 players and 150 mobs on Endstone, three did nearly everything: `MC_SERVER` 79%, NetherNet Network 12%, REST Thread 8%. **L**

| Thread | Entry | Count | Work |
|---|---|---|---|
| main | `0x409bf90` | 1 | Console, services |
| `MC_SERVER` | `0x9c52b20` | 1 | The game |
| Pool workers | `0xf7a9940` | 8 | See below |
| NetherNet Network | `0xd864b10` | 1 | All players' UDP, DTLS and SCTP |
| NetherNet Worker, Signal, LAN | `0xd864b10`, `0xd85aed0` | 3 | Nearly idle |
| libHttpClient | `0x3c8191e`, `0x3c81e40` | 1 per core + 1 | HTTP `?` |

Names over 15 characters fail on Linux, so `Streaming Pool`, `LevelDBCompaction`, `Gameface Layout` and three NetherNet threads keep the process name. **L** Under Endstone several threads are called `MC_SERVER`. Find the real one by its entry, not its name. **L**

## Worker pools

| Pool | Threads | Used for |
|---|---|---|
| Streaming | 1 below 3 cores, otherwise at least 2 and up to cores - 1, limited by `max-threads` | Chunk generation, resource loading |
| IO | 1 | Chunk storage |
| REST | 1 | **Compression for every player**, HTTP |
| LevelDB | 1 | Database flush and compaction |
| LevelDBCompaction, Gameface Layout | 1 each | Nothing seen |

Rendering, Connected Storage, Watchdog and Input get no threads. **L** Thread priorities are requested but every call fails on Linux, and no core pinning is set. **L**

- Tasks run by priority number, lowest first. Equal priorities have no fixed order, and unfinished tasks double their number. **S**
- A second worker is only woken when the estimated backlog passes 50 ms per busy worker. Endstone sets this to 0 for Streaming. **L**
- **Workers are wrongly marked idle.** The byte at worker `+0xc0` is set after each task and never cleared when the next starts, so 1,008 of 1,048 wake-ups went to a worker that was already busy. Endstone does not change this. **L**

## Getting work back to the server thread

A `TaskGroup` ties a pool to a scheduler. The task runs on the pool, and its callback waits for the server loop to drain it `0xf7874c0`, under the budget in [tick.md](tick.md). **S**

- Waiting for a task group on the server thread spins and burns a core. **S** `Packet Receiver` and `Level Chunk Save` sound like background work but run on the server thread. **L**

## Shared data

| Data | Guard |
|---|---|
| Task queues, mailbox | Mutex **S** |
| Chunk generation sets | Spin lock, then yield **S** |
| Chunk views used by workers | Shared mutex **S** |
| Loaded chunk map | None. Server thread only **S** |
| Outgoing batches | One sender at a time per player **S** |
| NetherNet sessions | One mutex, shared with the REST worker **L** |

Locks are not the problem: the server thread waited 12 times in 5 s, 0.45 ms in total, with 10 players. **L**

State tied to a thread: the item registry, two random generators `?`, a database write batch `?` and the thread checks at `0x100bd178` (main) and `0x100bd1d0` (server). **S**
