# Chunks

Each dimension has a chain: `MainChunkSource` (vtable `0xfcc9b98`), `DBChunkStorage` (`0xfd276a0`), then the generator. **L**

## Generation

| Task | State | Runs on |
|---|---|---|
| Chunk Gen `0xcd6b9f0` | 0 to 2 | Streaming |
| Structures `0xcd6c060` | 2 to 4 | Streaming |
| Decoration `0xcd6c2d0` | 4 to 6 | Streaming |
| Saved or blended data `0xcd6c600` | 6 to 8 | Streaming |
| Lighting `0xcd6ca40` | 8 to 10 | Streaming |
| Chunk Done `0xcd6ce70` | 10 to 11 | Server thread |

All **L**. The state is the byte at `LevelChunk+0xb8`.

- States 2, 6 and 8 wait for all 8 neighbours. Decoration uses a four-colour order, so neighbours never decorate together. One 10x10 ticking area creates 575 chunks, and only 225 finish. **L**
- The dispatcher `0xcd33ec0` starts below 2 tasks per worker and fills up to 6. Every pass scores and sorts the whole waiting list. **L**

### Retries

Every step after Chunk Gen tries to lock the 3x3 around its chunk (`0xccad300`). If a neighbour holds a lock, the step gives up and is queued again at once. Decoration even falls back to state 2, so structures run again. **L**

One 10x10 area needs 1,953 useful tasks. One run wasted 447 more, another 4,648. **L** It looks bad but is cheap: about 0.06 s over a whole run, on Endstone 0.11.18. **R** Generation is not what limits the tick either. **R**

## Loading and saving

- A saved chunk skips the generator only if all 8 neighbours are saved too, its metadata record exists and it needs no upgrade. Otherwise it is generated again and the saved data goes on top. **L**
- Generated chunks that nothing changed are never saved, so they are generated again on every visit. **L**
- Autosave tries up to 20 random chunks per tick, saves at most one, and writes it out on the server thread. **L** It pauses while any player is loading. **S**
- Unloaded dirty chunks are written out on the IO thread instead, and LevelDB itself is written every 5 s off the server thread. **L**

## Sending

- Vanilla sends `max(1, B / players)` chunks per player per call, with `B` = 40, 20 or 8 by network load. That is 1 from 21 players up. Each call copies and sorts the player's whole queue. **S**
- A chunk can only be sent once Chunk Done has finished. **S**

Endstone 0.11.18 replaces the build order, autosave picker and send loop, and queues generation itself. Its next release adds a new chunk map and send queue. **C**
