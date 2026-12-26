# SIGN · Repeated signs versus post-equalization dispersion

A distinct diagnostic experiment. No nomination or promotion of PORTS
or LATE, no substitution of missed observations. Public SI and physical
ESP32-S3 only. No recording of bits, messages, signals or identifiers,
no credentials, operator access or transmission. The internal startup
fixture is never evidence. Use the same radio, gating, negative controls,
timing, TRACKED frequency/phase and pairing logic. Keep the full PROBE,
RUSE and SI checks.

## Two predictions on identical symbols

Both methods smooth the original pilots and update the estimates for
ports 0/1 at symbol 4 as in LATE. Method A (10) keeps the early smoothed
ports 2/3 while method B (11) also refreshes them starting at symbol 8.
Both must use the SAME estimates and component values before symbol 8.
Always compute the original out-of-fit measurements T01 against symbol
7 and T23 for A and B on reserved symbol-8 pilots. No new FFT and only
one decoder per grant. The assigned method alone enters the quantizer.
The eight calibration positions keep their original raw decisions and
diagnostics, and no SIGN measurements. After calibration the serialized
QUAL.d0,d1 refer to A and SMT.d0,d1 refer to B. The D0 values must be
identical. QUAL keeps the original raw phase, F01, F23 and T01 for
TRACKED. SMT.t01 measures the refreshed 0/1 prediction against symbol 7.
SMT.b=1 after calibration in both arms, SMT.applied reflects a grant
after calibration, SMT.zero counts quantizer zeros of the selected method.
Do not interpret these D fields as the older raw-versus-smoothed pair.

## Actual repeated components

At each jp after bypassing dummy positions, measure before quantization
and before combining. Use the same scrambling factor already generated.
Define L=3(K+4), R=E−L, E=n0+n1. Count the observed component index B8
when symbol 8 starts. Require B8=n0+16*nr. Require 0<R<=B8<=L, first
visit ordinal+1 monotone, exactly L distinct visited indices, R second
visits with ordinal L plus the original index in order, and no third
visit. If the geometry does not fit, preserve the failed measurement
as unevaluable and invalidate the series, never assert it was zero error.
Use a transient table by jp sized from the actual Ncb, bounded and erased
before the arena rewinds. Carry only the initial ordinal and its ternary
sign. No raw bits or component values leave the receiver.

D8 measures the magnitudes of all components from symbol 8 through the
end of the grant. Drep uses exactly the later copies of the R double
visits. Include zeros in both dispersions. Each of the two normalized
dispersions is computed for 10 and 11 with the same formula as QUALITY.
The three signs for comparison are the shared first and the two possible
second values after reversing the scrambling sign. Count z when any of
the three is zero. Otherwise count both (both methods contradict the
first), new (only B contradicts), fix (only A contradicts); the remaining
R−z−both−new−fix terms agree for both. Require that R−z>0. A has
(both+fix)/(R−z) disagreements and B has (both+new)/(R−z). Equal sign
does not imply a correct bit. No known ideal reference for payload EVM.

## Balanced plan and fixed interpretation

Eight resets in mode order 23232323 and inversion 00111100. For the 96
scheduled slots per reset reserve eight calibration positions. Then
p=(i−8)//2, g,k=divmod(p,4), b=(0,1,1,0)[k] XOR inv, parity=(k>>1)
XOR (g&1) XOR (mode−2). A corresponds to b=0 and B to b=1. Every block
contains the four combinations of method and fitting parity. Each reset
schedules 11 pairs per combination, 22 per method. Retain each missing
observation. Scheduled denominator for first slots and pairs is 176 per
arm, for all slots 352 per arm. The first is never combined.

All postcalibration trusted measurements, including failed CRCs, vote.
Define paired changes B−A per grant and ΔO=(new−fix)/(R−z).
The primary sign conflict requires in the SAME at least five of eight
resets strictly positive median ΔT23, negative median ΔD1, ΔD8 and ΔDrep,
and positive median ΔO. Require those same signs in pooled medians and
sum(new)>sum(fix). The concordant alternative uses the same T23 and
dispersion signs with negative median ΔO and sum(new)<sum(fix). Null or
mixed changes and missing resets never count in favor. If D8 and Drep
differ do not claim the same components improved.

Separately require the predicted direction of first-slot strict successes
in at least five resets and in total (lower B with positive ΔO, higher
B with negative ΔO), with no reverse effect on total strict pairs. Show
both modes, both fitting parities and individual reset direction. All
768 opportunities and inspections, 760 positive two-step intervals,
full integrity and prior control requirements apply. A failed condition
leaves a descriptive result only. No nomination or promotion.

## Implementation interface

Use make_sign.py over make_late.late and sign_phy.transform over
make_late.downlink. sign_phy.DECL is shared by both staged files in
place of late_phy.DECL. Its exact C interface follows.

    struct late_row {
        uint16_t flags, n4, n8, n23, t23a, t23b, d8a, d8b, dra, drb;
    };
    struct sign_counts {
        uint16_t n, z, both, add, fix;
    };
    extern struct late_row *late_current;
    extern struct sign_counts *sign_current;

n is measured doubles R, add is new, dra and drb are Drep. Flags
bits 0..4 are b, applied (B used), parity, err, done in that order.
The application sets b and parity only, passes both pointers together
after calibration during inspection and clears them immediately after.
No-grant rows retain only b and parity. For all calibration rows all 15
fields are zero. PHY sets err before processing, marks done and clears
err only on complete consistent measurements, including negative CRC.
For a complete grant applied must equal b. Check all values, alignment
and ranges. Store 96 late_row entries after JOIN in g_x0 and 96 extra
sign_counts entries inside anchor_sweep of g_x1. Zero both ends of use.
No allocation of another radio buffer. Keep all base control reports.

## S1 transport of summary fields only

After the last capture replace printed PH, JOIN, QUAL, ANCH, SMT and
late reports with two rounds ordered by index. End before RUSE, clear
storage only after both rounds. Each line is ASCII "S1 " followed by
152 canonical base64 characters and newline. Binary payload is 114 bytes
little-endian with format <BHBibbqhqB13hhBh10H15HI, first 110 bytes
protected by final IEEE CRC32 (zlib.crc32). First byte 1 in the first
round and 129 in the second. Remaining content is identical excluding
that tag and the consequent CRC. Fields up to SMT use the order and
types of ENDURANCE_PROTOCOL.md E1. Add the 15 uint16 fields in the two
structs in the order above immediately before the checksum. Print
"S1END count=N err=E" once including when N=0. E must be zero.
No other firmware algorithm change for the transport.

The host stores valid original base64 packets with their CRC, detects
missing/corrupt copies, verifies indices, canonical decoding, order,
counts, reconstructed fields and original controls. At least one intact
copy per index is mandatory. Two valid copies must agree. A duplicate
in a round, invalid ranges, unknown version, missing index or conflicting
valid copies invalidate evidence. Report all missing and damaged copies.
Never infer a missing measure, never combine slots from separate sweeps.
Do not save malformed lines. In JSON rebuild the usual PH, JOIN, QUAL,
ANCH and SMT fields. Group sign holds rows i, b, applied, parity, err,
done, n4, n8, n23, t23a, t23b, d8a, d8b, dra, drb, n, z, both, add, fix.
Tabulate jointly the three-by-three signs of changes Drep and ΔO.
