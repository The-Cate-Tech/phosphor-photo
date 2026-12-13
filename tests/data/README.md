# Test data

`synthetic.dng` is a 96x64 RGGB Bayer DNG generated for these tests (a horizontal
brightness ramp, 12-bit, black level 64, white level 4095, no camera data). It exists so
the RAW path is exercised on every machine without shipping anyone's photos.

Real-camera check: set `PHOSPHOR_TEST_RAW=/path/to/file.RW2` (or any RAW) and
`pytest tests/test_loader.py -k real` will decode it. Public-domain Lumix S5IIX samples
are at https://raw.pixls.us/data/Panasonic/DC-S5M2X/ .
