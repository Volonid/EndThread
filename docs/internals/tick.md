# Server loop and tick

## Two loops

| Loop | Thread | Period | Does |
|---|---|---|---|
| `0x409bf90` | main | 50 ms minus its own work **L** | Console lines (one per pass), telemetry, services, "Main Thread" callbacks |
| `0x9c52b20` | `MC_SERVER` | 5 ms **L** | Everything about the game |

The 5 ms comes from the undocumented property `server-wakeup-frequency` (default 200 per second). `0` crashes the server at startup, and `20` can beat against the tick timer. **L**

## One pass of the server loop

1. Advance the sim timer `0xaf64690`, which decides how many level ticks are due. **L**
2. `Minecraft::update` `0xaefa9c0`:
   1. Kick idle players.
   2. For each due tick: `Level::tick` `0xcb90c10`, network handler tick `0x87da570`, slow tick warning, movement catch-up `0xaefa730`.
   3. If no tick is due: movement catch-up only.
   4. Read the network `0x872cdb0`, then flush every connection `0x872be90`.
3. Callbacks from worker threads `0xf786f30`. Budget: 47 ms minus the time already used, at least 1 to 2 ms. A running callback is never cut off. **L**
4. Mailbox `0x9c55530`: console commands and the stop message. No time limit. **S**
5. Sleep until the deadline.

`Level::tick` is called from two places in `0xaefa9c0`: `0xaefadf6` and `0xaefb531`. A patch on call sites has to handle both. **S**

## One level tick

`Level::tick` calls `0x9c3af40`, which runs the subtick `0xcb91120` and then a short tail. Order from a live trace, with minor steps left out: **L**

| # | Step | Address | Notes |
|---|---|---|---|
| 1 | Shuffle chunk and player order | in `0xcb91120` | Every 20th tick, with the level's random generator |
| 2 | Each dimension | `0xcc71d00` | Weather, loading, actor transfers, unloading. Does not tick chunks |
| 3 | Ticking areas | `0xd3ff0d0` | Their chunks tick here, before any player's |
| 4 | Player tick manager | `0xcb0fa40` | Actor replication `0xcc6b8d0`, then per player tracking, chunk sending and villages `0x9be91e0` |
| 5 | Entity systems | `0xcb96050` | Chunks around players tick inside system 1. See [ecs.md](ecs.md) |
| 6 | Save dirty chunks | `0xcca7950` | At most one chunk per tick |
| 7 | Redstone graph rebuild | `0xd391810` | Every tick |
| 8 | Game data save timer | `0xd487b80` | Every 30 s, only once a player or ticking area exists |
| 9 | Redstone evaluation | `0xd397e20` | Every second tick. The `tick redstone` profiler label only covers step 7 |
| 10 | Scripts | `0xc687c10` | See [actors.md](actors.md) |
| 11 | Tick counter goes up | `0xcb90d86` | Everything above sees the same tick number |

## One chunk tick

`LevelChunk::tickImpl` `0xccf1610`. A chunk ticks at most once per tick, however many players cover it. **S**

Order: mob spawning, lightning, rain and snow, random ticks, named ticks, scheduled ticks (at most 100), random queue (at most 100), mark actors for ticking, block actors, redstone results, neighbour updates. **L**

- Chunks per player: a clipped diamond of `2r² + 6r + 1`, so 57, 177 and 361 at `tick-distance` 4, 8 and 12. The value is clamped to 4 to 12. **L**
- Skipping a chunk tick also stops its actors, block actors, scheduled ticks and redstone. **S**
- Random ticks advance one process-wide seed at `0xfe151b0`. **S**
- On generated terrain with 30 players, blocks took 20% of the server thread. Random ticks were 14%, and nobody had built farms or redstone. **R**
- Redstone takes two ticks: evaluated at the end of one, pushed to blocks in the next. Measure it over tick pairs. **L**

## Lag

- At most 2 ticks can come due per pass, because the timer caps elapsed time at 100 ms. After a freeze of 0.15 to 5 s the world caught up 2 ticks and dropped the rest. **L**
- The dropped time is still handed to players as movement credit, so input work rises after a freeze. **L**
- With a fake cost added per tick: at 45 ms the loop made 200 passes per second, at 51 ms it made 9.5. **L** Real load has not been tested.
- **Villages can freeze the server.** A worker building one holds a lock (`0xd5f3720`) that the chunk tick (`0xd5f4790`) and player tick (`0xd5f4a20`) wait for. **S** Freezes of 95 to 315 ms were measured. **R**
- The slow tick warning only times the level tick. Network, callbacks and commands can lag the server without it. **S**

## Startup and shutdown

- `main` does nearly all of the setup: pools, properties, LevelDB, network threads, `Minecraft` and the level. It then starts `MC_SERVER` and waits for level setup. **L**
- Stop only sets a flag. `main` then tells `MC_SERVER` to disconnect players, save and exit. **L**
- Vanilla has no `SIGTERM` handler, so it dies without saving. Endstone handles it. No `fsync` was seen during a normal stop. **L**
