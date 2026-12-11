# PNG raster decoding

Derive the filtered byte count from IHDR and the actual nonempty Adam7 passes. Start the raw DEFLATE decoder after the zlib header with that exact cap. Check the Adler-32 trailer at the returned byte offset. Unfilter each Adam7 pass independently on its packed bytes. Expand samples after filtering, apply palette or keyed transparency, and scatter the pixels into the row-major image. Keep both bytes of each 16-bit sample in big-endian order and match keyed transparency at full source precision. Verify raw channels and RGBA accessors against an independent decoder.

For static encoding, accept integer samples in source channel order and validate palette indices and transparency ranges before writing bytes. Pack low-bit samples per row. Store one zlib stream across consecutive IDAT chunks, with one bounded DEFLATE block per chunk. Compute separate chunk CRC and stream Adler-32.
