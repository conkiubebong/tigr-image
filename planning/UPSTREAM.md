# PNG verification

Use the [W3C PNG specification](https://www.w3.org/TR/png-3/) for chunk order, scanline filters and Adam7 passes, and [RFC 1950](https://www.rfc-editor.org/rfc/rfc1950.html) for the zlib wrapper. The owned fixture verifies 21 images against Pillow 12.3.0, plus 15 malformed cases and explicit pixel caps on Windows x64 and glibc Linux x64. Tested cases include four color types, empty passes, five filters, split IDAT, final IDAT padding, and Adler-32 failures with a valid chunk CRC. Palette data, transparent keys, other bit depths, animation and streaming remain out of scope.
