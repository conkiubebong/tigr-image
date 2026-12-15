# Getting started

## Published release

The v0.1.6 release ships one import, [`png_decoder`](png-decoder.md). Install it with its pinned dependencies:

```sh
daomai install tigr-bytesutil-0.1.5 tigr-checksums-0.1.5 tigr-deflate-0.1.5 tigr-image-0.1.6
```

## Source checkout

The `image` imports ([PNG](png.md), [APNG](apng.md), [GIF](gif.md), [TIFF](tiff.md)) are newer than v0.1.6. Use them from a checkout of this repository.

Put these directories on the module search path with `--path`. The layout below assumes the checkouts sit next to each other:

| Directory | Needed for |
| --- | --- |
| `tigr_image` | `image` and `png_decoder` |
| `tigr_deflate` | PNG, APNG and TIFF |
| `tigr_checksums` and `tigr_checksums/checksums` | PNG, APNG and TIFF |
| `tigr_bytesutil` and `tigr_bytesutil/bytes_utils/exports` | Dependency and hex helper imports |

`image.gif` needs only `tigr_image`.

Save a program as `app.tg` and run it from the directory that holds the checkouts:

```sh
daomai run app.tg --path tigr_image --path tigr_deflate --path tigr_checksums \
  --path tigr_checksums/checksums --path tigr_bytesutil --path tigr_bytesutil/bytes_utils/exports
```

The [conformance workflow](../../.github/workflows/gif.yml) pins the compiler and dependency revisions it builds with.
