# EndThread

An experimental, unstable, pretentious C++ performance plugin that patches the BDS binary for speed and out of scope changes for Endstone

> **Warning:** This possibly definitively WILL crash your server at some point.

## Performance

N/A

## Patches

Format: (Thread) Change: Binaries

- (Main) Village Lock: `0xf909228`, `0xfd2c338`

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
