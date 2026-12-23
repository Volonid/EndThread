# BDS internals

How the Bedrock Dedicated Server works inside, for choosing and designing patches. Everything here is about one build: **Linux 1.26.71.1**, SHA-256 `e8acca93e468e523677c2958c9c93c1aab8e26e85c38a7cced9aa1c85514c765`. Addresses are offsets from the image base and are wrong for any other build.

| File | Covers |
|---|---|
| [tick.md](tick.md) | Server loop, order of one update and one level tick, lag, startup, shutdown |
| [ecs.md](ecs.md) | Entity systems: how they run, categories, declared access, run order |
| [actors.md](actors.md) | What makes a mob tick, mob AI, scripting, and what threading AI has to deal with |
| [threads.md](threads.md) | Every thread, worker pools, handing work between threads, shared data |
| [chunks.md](chunks.md) | Chunk generation, loading, saving and sending |
| [network.md](network.md) | Transport, inbound and outbound packets, entity motion |
| [research.md](research.md) | Leads, dead ends, open questions, how to measure, sources |

## How sure each fact is

| Tag | Meaning |
|---|---|
| **L** | Seen in the running server |
| **S** | Read from this binary's code or data |
| **C** | Fits this binary, but part of it (often a name) comes from an outside source |
| **I** | Reasoning. Not proven |
| **R** | Reported by Endstone or earlier EndThread tests. Not repeated here |

The binary is stripped and has no type information for game classes, so **treat every class and function name as C** unless it says otherwise. The address is the fact, the name is a label.

248 claims were collected, then a second pass tried to disprove them: 194 held, 29 were corrected, 1 was weakened, 2 were wrong and 22 were not rechecked. Facts that were not rechecked are marked with `?`.

## What to know first

1. The server loop runs every 5 ms, not every 50. A level tick runs on about one pass in ten. **L**
2. All game simulation runs on one thread, `MC_SERVER`. No entity system runs in parallel. **L**
3. At 50 ms per tick there is a cliff, not a slope. Above it the loop runs two ticks back to back and reads the network once per two ticks. **L**
4. The heaviest entity systems declare nothing about the data they touch, so BDS gives no safe way to thread them. **L**
5. Players' movement mostly runs outside the level tick, so tick timings miss it. **L**
6. A baseline taken on Endstone is not vanilla. Endstone 0.11.18 changes worker wake-ups, autosave, chunk queues, compression and the allocator. **C**

## Common beliefs that are wrong here

- **"Heavy even ticks come from the variable tick rate table."** That code (table `0x1112c00`) never runs on a server, because its controller is null. **L** Redstone evaluation on every second tick is one real cause. The rest is unknown.
- **"BDS uses RakNet."** Clients connect over NetherNet (WebRTC) only. **S**
- **"`max-threads` limits the server's threads."** It only sizes the Streaming Pool. **L**
