# PNG raster decoding

Derive the filtered byte count from IHDR and the actual nonempty Adam7 passes. Start the raw DEFLATE decoder after the zlib header with that exact cap. Check the Adler-32 trailer at the returned byte offset. Unfilter each Adam7 pass independently and scatter its pixels into the row-major image. Verify raw channels and RGBA accessors against an independent decoder.
