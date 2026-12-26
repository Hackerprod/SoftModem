# RRC fixture capacity check

This bench compiles two unmodified definitions from the local NoModem
checkout c47d28d62d4e1b0a96826e987c8fd857d81acecb, AGPL-3.0-or-later:
components/lte_ue/s3_lte_dl.h (write_bits) and s3_lte_nas.c
(s3_lte_rrc_ul_information_transfer). Temporary generated source and DLL
stay in build/. The production firmware does not link this bench.

Run probar.cmd with MSVC and Python. Then run python -B schema_check.py
with pycrate 0.8.1 available. MSVC emitted three C4267 conversion warnings
on the source under test. No original files changed.

| NAS fixture bytes | UPER bytes | With 5 bytes reserved |
|---:|---:|---:|
|11|14|19|
|19|22|27|
|31|34|39|
|13|16|21|
|21|24|29|

The first four are replies. The last is local detach. Initial attach uses a
different envelope and the final empty output is excluded. The profile in
s3_lte_nas.h sets a 40-byte envelope. 32-byte and 33-byte model inputs need
35 and 36 UPER bytes. With the current non-empty APN sizing in nas_ue.c
these correspond to lengths 8 and 9. This is a size model only.

All seven exact capacities, seven one-byte-short rejections and seven
profile decisions matched with undamaged guards. Pycrate also agreed for
all five outputs and 129 synthetic lengths (1..129), encoding and decoding.
This checks neither PDCP security nor the air interface.

## Initial message

Run initial.cmd with MSVC and pycrate 0.8.1 in the Python environment.
The separate temporary DLL includes the request structure and the
s3_lte_attach_setup_complete serializer from the same NoModem checkout
(components/lte_ue/s3_lte_attach.h and .c). MSVC reported C4267 on a
size conversion. The original source is unchanged.

All 24 combinations of transaction (0..3) and PLMN index (1..6)
matched the independent schema and recovered the exact synthetic
22-byte NAS request from 25 bytes. The alternate PCO branch yielded 27
bytes in a 30-byte envelope in 24/24 cases. In that branch the schema
re-encodes the decoded NAS payload. This verifies transport and length
only, not its meaning. These are offline cases, not network attempts.
