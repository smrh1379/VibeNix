# Vibenix patches

These patches record the differences from the [pinned Vibenix revision](https://github.com/infragov-project/vibenix/tree/9f5bac88d5e80166cbcfb9b0f24555110e845624). [SHA256SUMS](SHA256SUMS) lists the full fingerprints of the patch files, checked against the recorded experiment manifests.

| Condition | Recorded patch |
|---|---|
| Initial Sol and Luna runs | [`luna-environment.patch`](luna-environment.patch) |
| Luna recovery | [`luna-recovery.patch`](luna-recovery.patch) |
| Sol recovery | [`sol-recovery.patch`](sol-recovery.patch) |
| Initial nano cohort | [`nano-all50.patch`](nano-all50.patch) |
| Nano 32,768-token follow-up | [`nano-budget32k.patch`](nano-budget32k.patch) |

Each patch is a complete recorded tracked diff against the base revision, not an incremental patch to apply on top of another row. The Sol and Luna recovery diffs are byte-identical; so are the two nano diffs. The nano response cap was supplied as a run setting, not a source change. Copied helper modules that are not in the tracked diffs are available separately: [`recovery_process.py`](../scripts/recovery_process.py) and [`nano_chat_compat.py`](../scripts/nano_chat_compat.py).
