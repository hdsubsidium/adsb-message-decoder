# adsb-message-decoder

An educational, **offline** decoder for Mode S and ADS-B (1090 MHz extended squitter) messages,
in plain Python with no runtime dependencies.

You give it hex frames as text; it validates the 24-bit CRC and decodes the payload: aircraft
identity and category, barometric altitude, GNSS height, globally and locally unambiguous
positions from the Compact Position Reporting (CPR) encoding, ground speed / airspeed / vertical
rate, surface movement and track, and the older Mode S surveillance replies (altitude, squawk).
No radio hardware, no network access, no live feed — just the protocol.

The bundled sample is a dozen public example frames from *The 1090 MHz Riddle* (Junzi Sun,
2nd ed., TU Delft OPEN, 2021), so every number below can be checked against the published
worked examples.

## Sample output

`uv run adsb-decode` (no arguments decodes the bundled sample):

```
ADS-B / Mode S decode report  (bundled sample (data/sample_messages.txt))

[ 1] t=  1457996398.0 8D4840D6202CC371C32CE0576098
     DF 17  extended squitter (ADS-B)  CA 5  ICAO 4840D6  parity ok
     aircraft identification (TC 4): callsign KLM1023; category 0 (no category information)
[ 2] t=  1457996400.0 8D40621D58C386435CC412692AD6
     DF 17  extended squitter (ADS-B)  CA 5  ICAO 40621D  parity ok
     airborne position, barometric altitude (TC 11): 38000 ft, CPR odd (lat 74158, lon 50194)
[ 3] t=  1457996402.0 8D40621D58C382D690C8AC2863A7
     DF 17  extended squitter (ADS-B)  CA 5  ICAO 40621D  parity ok
     airborne position, barometric altitude (TC 11): 38000 ft, CPR even (lat 93000, lon 51372)
[ 4] t=  1457996404.0 8D485020994409940838175B284F
     DF 17  extended squitter (ADS-B)  CA 5  ICAO 485020  parity ok
     airborne velocity (TC 19, subtype 1): 159.2 kt GS, track 182.88 deg, vertical rate -832 ft/min (source: GNSS)
[ 5] t=  1457996406.0 8DA05F219B06B6AF189400CBC33F
     DF 17  extended squitter (ADS-B)  CA 5  ICAO A05F21  parity ok
     airborne velocity (TC 19, subtype 3): 375 kt TAS, heading 243.98 deg, vertical rate -2304 ft/min (source: barometric)
[ 6] t=  1457996408.0 8C4841753AAB238733C8CD4020B1
     DF 17  extended squitter (ADS-B)  CA 4  ICAO 484175  parity ok
     surface position (TC 7): 18.0 kt, track 140.6 deg
[ 7] t=  1457996410.0 8C4841753A8A35323FAEBDAC702D
     DF 17  extended squitter (ADS-B)  CA 4  ICAO 484175  parity ok
     surface position (TC 7): 16.0 kt, track 98.4 deg
[ 8] t=  1457996412.0 8C4841753A9A153237AEF0F275BE
     DF 17  extended squitter (ADS-B)  CA 4  ICAO 484175  parity ok
     surface position (TC 7): 17.0 kt, track 92.8 deg
[ 9] t=             - 2000171806A983
     DF  4  surveillance, altitude reply  CA -  ICAO 4CA7E8  parity not verifiable
     surveillance altitude reply (DF 4): airborne, no alert, altitude 36000 ft
     note: ICAO address recovered from the parity field (address parity)
[10] t=             - 2A00516D492B80
     DF  5  surveillance, identity reply  CA -  ICAO 510AF9  parity not verifiable
     surveillance identity reply (DF 5): airborne, alert, squawk 0356
     note: ICAO address recovered from the parity field (address parity)
[11] t=             - A0001838CA380031440000F24177
     DF 20  Comm-B, altitude reply  CA -  ICAO 3C6DD0  parity not verifiable
     Comm-B reply (DF 20/21): BDS payload not decoded
     note: ICAO address recovered from the parity field (address parity)
     note: Comm-B payload (BDS register) is not decoded
[12] t=             - 5D4840D6F8740F
     DF 11  all-call reply  CA 5  ICAO 4840D6  parity ok
     all-call reply (DF 11): transponder capability 5

Positions (1)
  40621D  global airborne 52.25720 N, 3.91937 E  from 8D40621D58C382D690C8AC2863A7 + 8D40621D58C386435CC412692AD6
  distinct positions: 1

Summary: 12 frame(s), 12 decoded, 0 corrupt, 3 parity not verifiable, 0 line(s) rejected, 1 position fix(es), 0 problem(s)
```

The even/odd position pair decodes to **52.2572 N, 3.91937 E at 38 000 ft**, the value published
for those two frames. Note the last two digits of the latitude: the even frame is the newer one,
so its latitude is reported, which is exactly what the CPR rules say to do.

Passing a reference position adds locally unambiguous fixes and resolves surface positions
(which repeat every quarter of the globe):

```
$ uv run adsb-decode --ref 51.990,4.375 | tail -11
Positions (7)
  40621D  global airborne 52.25720 N, 3.91937 E  from 8D40621D58C382D690C8AC2863A7 + 8D40621D58C386435CC412692AD6
  484175  global surface  52.32061 N, 4.73473 E  from 8C4841753A8A35323FAEBDAC702D + 8C4841753AAB238733C8CD4020B1
  40621D  local  airborne 52.26578 N, 3.93891 E  from 8D40621D58C386435CC412692AD6
  40621D  local  airborne 52.25720 N, 3.91937 E  from 8D40621D58C382D690C8AC2863A7
  484175  local  surface  52.32304 N, 4.73047 E  from 8C4841753AAB238733C8CD4020B1
  484175  local  surface  52.32061 N, 4.73473 E  from 8C4841753A8A35323FAEBDAC702D
  484175  local  surface  52.32056 N, 4.73574 E  from 8C4841753A9A153237AEF0F275BE
  distinct positions: 5

Summary: 12 frame(s), 12 decoded, 0 corrupt, 3 parity not verifiable, 0 line(s) rejected, 7 position fix(es), 0 problem(s)
```

The global surface fix (52.320607, 4.734735) and the local surface fix of the last frame
(52.320561, 4.735735) match the two worked examples in the book.

## What is decoded

| Downlink format / type code | Content | Output |
|---|---|---|
| DF 17; DF 18 CF 0–1 | ADS-B extended squitter | type code, address (ICAO for DF 17 and CF 0, non-ICAO for CF 1), CRC check |
| DF 18 CF 2–7 | TIS-B or ADS-B rebroadcast | control field and raw address field only; payload not decoded |
| TC 1–4 | aircraft identification | callsign, emitter category |
| TC 5–8 | surface position | movement (kt), ground track (deg), CPR fields |
| TC 9–18 | airborne position | barometric altitude (ft), CPR odd/even and encoded lat/lon |
| TC 20–22 | airborne position | GNSS height (m), CPR fields |
| TC 19 | airborne velocity | ground speed + track, or airspeed + heading; vertical rate; GNSS−baro difference |
| DF 4 | surveillance altitude reply | flight status, altitude (25 ft, metric, or "Gillham: unsupported") |
| DF 5 | surveillance identity reply | flight status, four-digit squawk |
| DF 11 | all-call reply | transponder capability, ICAO address |
| DF 20 / 21 | Comm-B reply | format and recovered address only (payload not decoded) |

Positions are produced in a second pass: even and odd frames of one aircraft within the CPR
window (10 s airborne, 25 s surface) are combined into a globally unambiguous fix. Frames are
only paired when their address and address namespace match, so a DF 18 CF 1 non-ICAO address is
never paired with an ICAO address that happens to have the same 24-bit value. With `--ref`
every position frame is also decoded locally against that reference.

## Install and run

Requires Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). There are no runtime
dependencies — everything is the standard library.

```bash
git clone <this repository>
cd adsb-message-decoder
uv sync
uv run adsb-decode                        # bundled sample, report
uv run adsb-decode --ref 51.990,4.375     # + local and surface decoding
uv run adsb-decode my_messages.txt        # your own list
uv run adsb-decode my_messages.txt --json # machine-readable output
uv run adsb-decode my_messages.txt --strict   # exit 1 on any bad frame
uv run adsb-decode --quiet                # summary line only
uv run pytest                             # test suite
```

`python -m adsb_decoder` works too. The console script is installed by `uv sync`.

### Input format

One frame per line, `#` starts a comment, blank lines are ignored. An optional Unix timestamp
before the frame is used only to decide which half of a CPR pair is the most recent:

```
# optional timestamp, then 14 or 28 hex digits
1457996402.0 8D40621D58C382D690C8AC2863A7   # even frame, newer
8D4840D6202CC371C32CE0576098
*8D485020994409940838175B284F;              # dump1090-style markers are stripped
```

A line that cannot be parsed becomes an error entry in the report instead of aborting the run;
`--strict` turns those (and failed CRC checks) into a non-zero exit status. The bundled
`data/malformed_messages.txt` exercises exactly that path:

```
[ 3] t=             - 8D4CA251204994B1C36E60A5343D
     DF 17  extended squitter (ADS-B)  CA 5  ICAO 4CA251  parity FAILED
     aircraft identification (TC 4): callsign RYR1069; category 0 (no category information)
     note: parity check failed: CRC remainder is non-zero: bit error
```

That frame is a single flipped bit of a valid identification message. The payload still parses
into a plausible callsign — which is precisely why the CRC, not the payload, decides validity.

## How it works

### Frame layout and CRC

A long frame is 112 bits: `DF(5) CA(3) ICAO(24) ME(56) PI(24)`; short surveillance replies are
56 bits: `DF(5) FS(3) DR(5) UM(6) AC-or-ID(13) AP(24)`. DF 18 replaces the 3-bit capability field
with a control field (CF), and its 24-bit address field is not always an ICAO address. The decoder
keeps the frame as a bit string and every field is read by 1-based bit position, the way the
protocol tables are written.

Parity uses the Mode S generator polynomial
`x²⁴+x²³+x²²+x²¹+x²⁰+x¹⁹+x¹⁸+x¹⁷+x¹⁶+x¹⁵+x¹⁴+x¹³+x¹²+x¹⁰+x³+1` (`0x1FFF409`). Dividing a plain
extended squitter by it must leave zero. DF 4/5/20/21 instead overlay the 24-bit ICAO address on
the parity field, so their remainder is not zero; the address is recovered by XORing the received
parity with the parity recomputed from the payload, and is reported as unverified (a Comm-B
data-parity overlay can change it). DF 11 is different again: its parity is overlaid with the
7-bit interrogator identifier (II/SI code), so a remainder in 0–127 is valid, and the aircraft
address comes from the AA field rather than from the parity. The conventions are implemented and
tested against the book's examples: `8D406B902015A678D4D220AA4BDA` → remainder 0,
`8D4CA251204994B1C36E60A5343D` → remainder `0x10`, `5D4840D6F8741A` → remainder `0x15`
(a valid 7-bit interrogator overlay), and `A0001838CA380031440000F24177` → recovered address
`3C6DD0`.

### Altitude

In a position message the 12-bit altitude field carries a Q bit at `0x10`:

```
altitude_ft = 25 × N − 1000,  N = bits[11:5] shifted down, plus bits[3:0]
```

For `0xC38`: `N = 1560`, so 38 000 ft. Q=0 is Gillham coding at 100 ft steps, which is not
implemented (reported as such, never guessed). The 13-bit altitude code of DF 4 uses the same
idea with an M bit: M=1 means metres, M=0/Q=1 means 25 ft steps, M=0/Q=0 means Gillham.
TC 20–22 carry GNSS height and are read as metres, per the protocol description.

### CPR

CPR sends a position as a fraction of a grid cell; even and odd frames use grids of slightly
different size. `NL(lat)` gives the number of longitude zones. From a pair:

```
j  = floor(59·lat_cpr_even − 60·lat_cpr_odd + 0.5)
lat_even = (360/60)·(j mod 60 + lat_cpr_even)
lat_odd  = (360/59)·(j mod 59 + lat_cpr_odd)
m  = floor(lon_cpr_even·(NL−1) − lon_cpr_odd·NL + 0.5)
```

The pair is rejected if `NL(lat_even) ≠ NL(lat_odd)` (frames straddling a zone boundary), and the
latitude/longitude of the **newer** frame is reported. Surface frames use a 90° span instead of
360°, so each latitude has a northern and a southern candidate; both frames' hemispheres are
resolved against the reference *before* the NL zones are compared, and the longitude candidate
nearest the reference wins. Local decoding replaces the global `j`/`m` search with a reference
position and needs one frame only.

### Velocity

Subtype 1/2 carry east–west and north–south components with sign bits (subtype 2 = supersonic,
×4), giving ground speed `hypot(vx, vy)` and track `atan2(vx, vy)`. Subtype 3/4 carry heading and
airspeed instead. Vertical rate is `64 × (raw − 1)` ft/min with its own sign and source bit; the
7-bit GNSS−baro difference is `25 × (raw − 1)` ft, with all-zeros and all-ones meaning "unknown".

## Tests

144 tests, run with `uv run pytest` (no network, no fixtures on disk):

- CRC vectors from the book, plus a bit-flip test and address recovery.
- Callsign, category table, altitude arithmetic (12-bit and 13-bit codes, metric, Gillham refusal).
- CPR: `NL` values, the published airborne and surface pairs, a rejected zone-mismatch pair,
  southern-hemisphere and western-longitude round trips (built with an independent CPR encoder),
  a southern surface pair whose zones only mismatch after hemisphere resolution, local decoding
  for airborne and surface frames.
- Velocity for both subtypes and the supersonic factor; surface movement quantisation and track.
- DF 5 squawk triplets, including one-hot inputs that make a reversed 4-2-1 weight visible.
- DF 18 control fields: CF 0/1 payloads, non-ICAO addresses, unsupported CF 2–7, and pairing
  that respects the address namespace.
- Malformed input: wrong length, non-hex, DF/length mismatch, unknown type code, missing fields,
  non-finite timestamps.
- Pairing rules: time window, aircraft separation, timestamp-free files, unusable pairs, and
  retaining an incoming frame after a failed pair.
- CLI: default run, `--json`, `--ref`, `--strict`, `--quiet`, usage errors.

Expected values are the published worked examples, not values copied out of this implementation;
the constructed frames used for the round-trip tests are produced by a small encoder that lives in
`tests/conftest.py`, so the decoder has to invert an independent implementation.

## Protocol sources

- ICAO, *Annex 10 to the Convention on International Civil Aviation, Volume IV (Aeronautical
  Telecommunications)*, Chapter 3 (Mode S formats) and Appendix C.
- RTCA DO-260B / EUROCAE ED-102A, *1090 MHz Extended Squitter ADS-B*.
- Junzi Sun, *The 1090 Megahertz Riddle: A Guide to Decoding Mode S and ADS-B Signals*, 2nd ed.,
  TU Delft OPEN Publishing, 2021, ISBN 978-94-6366-402-8, doi:10.34641/mg.11 —
  <https://mode-s.org/1090mhz/> (chapters 2–5, 8, 10, 12).
- The bit-level checks in this README follow the book's worked examples; the generator polynomial
  and the address-recovery method are from Gertz (1984) as summarised there.

## Limitations

- **No receiver.** The decoder consumes hex text; it does not demodulate 1090 MHz, talk to
  dump1090/readsb, or stream from a device. That is deliberate: the point is the protocol.
- **Detection, not correction.** A frame that fails the CRC is reported and its payload is still
  shown for teaching purposes; no error correction is attempted, and no single-bit repair.
- **Gillham altitude is not implemented** (both the 12-bit and 13-bit codes). Such frames report
  "not implemented" rather than a guessed altitude.
- **Comm-B (BDS) payloads are not decoded** (DF 20/21), and neither are DF 0/16/24, TC 23/28/29/31.
  For DF 20/21 a data-parity overlay can also make the recovered address wrong.
- **DF 18 control fields 2–7 are not decoded.** CF 0 and CF 1 are ordinary ADS-B extended
  squitter, with an ICAO and a non-ICAO address respectively. CF 2–5 are TIS-B formats, CF 6 is
  an ADS-B rebroadcast and CF 7 is reserved; their payload semantics differ, so the report names
  the control field and the raw address field and stops instead of guessing. Non-ICAO and ICAO
  address namespaces are never paired with each other; a self-assigned non-ICAO address is also
  not guaranteed to be unique, so two emitters sharing one value cannot be told apart.
- **Surface positions need a reference position** within about 45 NM; airborne local decoding
  needs one within about 180 NM. No plausibility check against receiver range is performed.
- **No uncertainty decoding** (NIC/NACp/NUC), no time synchronisation, no velocity-based position
  validation, no trajectory tracking. One frame in, one record out.
- TC 20–22 GNSS height is read as metres because that is what the protocol description says;
  some fielded receivers encode it with the 25 ft AC12 rule instead.

## License

MIT © 2026 Cem C. See [LICENSE](LICENSE).
