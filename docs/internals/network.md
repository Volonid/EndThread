# Network

Clients connect over NetherNet (WebRTC). All players share one UDP port, and `server-port` itself is a TCP port for signalling. **L** BDS's own packet encryption is never turned on, because DTLS already encrypts. **L**

## Inbound

Every 5 ms pass, `0x8731490` reads all waiting packets on the server thread with no time limit: decompress, split, decode, handle. **L**

- `PlayerAuthInput` is only queued, up to about 1,000. Movement catch-up uses it about 5 ms later. **L**

## Outbound

Batched, then compressed, then sent. The server thread builds the batches and the REST worker compresses them. **L**

- Every pass flushes, so 3 players got about 2.5 small batches each per tick (median 59 bytes). **L**
- Vanilla uses zlib level 7 on every batch. Endstone uses libdeflate level 6. **C**
- `sendToClients` `0x871c030` builds a packet once for everyone. `sendToClient` `0x871bc20` builds it again for each player. **S**
- Each recipient costs a search through all connections and all players. Endstone's next release fixes the player search. **S**

## Entity motion

`ActorMotionSyncSystem` (622, `0x68c4980`) checks every mob against every player, then builds the packet **once per player who sees the mob**. **S** This was about 18% of samples with 25 players and 400 mobs, level with mob AI. **L**

- Those packets differ only in a `Ticks` value from 0 to 7 (and the sub-client id), so 8 versions per mob would be enough. **S** Farther players get a higher value and fewer updates. **L**
- Player movement (614) is built once per moving player. **S**

Outgoing work was 51% of the server thread with 100 players and 200 mobs. An EndThread plugin that builds packets once made the tick time 1.39x ±0.03 better there on Endstone 0.11.18. Endstone's next release covers part of it. On an imitation of that release, one run gained 1.26x in the same crowded scene, and a similar patch gained 1.06x with 25 players and 300 mobs and nothing without mobs. **R**

Tracking who sees which mob is the next cost. It visits every loaded chunk once per player (`0xcc85720`), about 2,090 visits a tick with 40 players, then updates each player (`0x9be91e0`). One prototype with a faster lookup gained 1.08x to 1.29x. Another only handles changes and matched BDS in 12 million checks, but was never timed. **R**
