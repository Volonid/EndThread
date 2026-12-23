# Research guide

## Leads

| Lead | Area | Vanilla? | Before starting |
|---|---|---|---|
| Fast player lookup by id | [actors.md](actors.md) | Same answers | Handle removal and dimension changes |
| Spear check before the path find | [actors.md](actors.md) | Same result, if the side effects are | Read `0x45b3a20` fully |
| Cheaper target search | [actors.md](actors.md) | Same, if order and random draws are | Measure how it grows with mobs |
| Group motion packets by `Ticks` | [network.md](network.md) | Same bytes | A prototype exists, see [network.md](network.md) |
| Release the village lock while building | [tick.md](tick.md) | Same boxes and pieces in 212 villages | Compare blocks, test the Nether and End |
| Faster mob tracking | [network.md](network.md) | Same in 12 million checks | Pick one of the two prototypes, test with the packet patch |
| Thread mob systems | [actors.md](actors.md) | Movement yes, combat unproven | Soak test, then try to break it |
| Skip random ticks that cannot react | [tick.md](tick.md) | Same, if the seed still advances | Measured 1.07x once, needs a recheck |
| Correct idle flag on workers | [threads.md](threads.md) | Same | Measure on 8 or more cores |
| Fewer catch-up runs | [ecs.md](ecs.md) | Adds input delay | Test with real clients |

## Dead ends

- Threading by declared access: at most 1.09x. **R**
- Fewer chunk generation retries: they cost almost nothing. **R**
- Huge pages, compiler flags, allocator settings, chunk packet caching: 1.02x at best. **R**
- One thread per dimension: only 6.5% of the tick is per-dimension work. **R**

## Open questions

- Which goals change other mobs. Seen so far: melee, ranged, creepers, item pickup and sharing, trading. **R**
- Where every random draw happens in a tick, and what else makes even ticks heavier.
- What a world with real farms and redstone costs.
- Anything on more than 4 cores, on Windows, or with real clients, including how many catch-up runs they cause.

## Measuring

- The tick time misses the network, catch-up, callbacks and commands. With 60 players, 11 to 13 ms of work per tick was outside a 6 to 7 ms tick time. **R** Also count passes per second at `0xffb96e0`.
- Compare three baselines: vanilla, current Endstone, and Endstone's next branch. Measure an even number of ticks.
- Harness players share processes and stay in step, which hides catch-up. Run them in separate processes for movement work.
- Endstone's hooks cut call stacks, so shares under `Level::tick` in these profiles are too low. It is at least 82% of samples, not 70%.

Checks the harness still needs for AI patches: a compare mode that runs vanilla and the patch side by side and counts differences (Endstone did this in `94b93ed62`), movement and combat statistics that can fail a run, a world with walls, water and doors, and long runs with many seeds and random thread delays.

## Repeating this on another build

1. `.eh_frame_hdr` lists every function start. A linear disassembly gives calls and data references.
2. Names come from function signature strings, profiler labels and Endstone's symbol table.
3. The entity system list, its order and declared access can be read from a live server through the collection in [ecs.md](ecs.md).
4. Use `perf` with DWARF call stacks. The binary has no frame pointers.

## Sources

| Source | Use | Limits |
|---|---|---|
| [Endstone](https://github.com/EndstoneMC/endstone) | Best source. All 84 function offsets are valid here | Its benchmarks are from older builds |
| [LeviLamina](https://github.com/LiteLDev/LeviLamina) | Names and member order | Windows, two updates behind |
| [LeviOptimize](https://github.com/LiteLDev/LeviOptimize) | Ideas | Mostly ports of Endstone, no measurements |
| Microsoft creator docs, protocol docs | Script order, input rules | Almost nothing on threads |
| Earlier EndThread tests | Measurements marked **R** | Shared machines, so trust order over milliseconds |

minecraft.wiki, mojira.dev and wiki.bedrock.dev could not be opened, so they were not checked.
