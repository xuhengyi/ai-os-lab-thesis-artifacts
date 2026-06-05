# Runtime Assets

This source artifact keeps lightweight validation metadata and the small
`app.asm` chapter manifests. Large binary runtime files are intentionally not
stored in this repository:

- `common/rustsbi-qemu.bin`
- `fs/fs.img`
- compiled user programs under `runtime-assets/user/ch*/`

Regenerate these files from the Phase C toolchain or attach them as release
assets for a fixed thesis tag.

