# EndThread

An experimental, unstable, pretentious C++ performance plugin that patches the BDS binary for speed and out of scope changes for Endstone

> **Warning:** This possibly definitively WILL crash your server at some point.

## Performance

N/A

## Patches

Format: (Thread) Change: Binaries

- (Main) Village Lock: `0xf909228`, `0xfd2c338`

## One World, Several Servers

Put a `land.txt` in `plugins/endthread` on every server:

```
127.0.0.1 19200
127.0.0.1 19142 127.0.0.1 19201 0 30000000
```

- **First line:** where this server listens for the others. Keep it private
- **Other lines:** another server's address for players, where it listens, and the land it owns from one x to another

Land that isn't listed belongs to this server. Only the overworld is split, and items don't move with the player yet

## Supported Versions

N/A

## Commit Conventions

Use [Conventional Commits](https://www.conventionalcommits.org), and actually explain what your code does.

- **Title:** `type(scope): what it does`. Only add `!` before the colon if it breaks something.
- **First paragraph:** what changed and how.
- **Then:** what you measured, even if it's bad or just noise.
- **Last:** why it was needed, or what it fixes.

## Credits

The fake players in `harness/players.py` are based on the test bot in [Endstone](https://github.com/EndstoneMC/endstone) (`tests/suite`, Apache License 2.0)
