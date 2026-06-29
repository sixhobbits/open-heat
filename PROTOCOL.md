# heat it — reverse-engineered protocol (de.ka.kamedi.heat_it)

Source: APK pulled from Pixel 10 Pro, decompiled with jadx. Driver in `n4/h.java`,
framing in `o4/q.java` + `o4/r.java`, command catalogue in `o4/*.java`,
device matching in `n4/m.java`.

## Transport
- USB-HID. VID `0x10C4` (Silicon Labs). PIDs seen: `0xEA60, 0xFCBA, 0xFCA9, 0x8C9B`.
- Write: interrupt-OUT endpoint if present, else HID SET_REPORT
  `controlTransfer(0x21, 0x09, 0x0200, 0, data, len)` (n4/h.java:731).
- Read: interrupt-IN endpoint if present, else HID GET_REPORT
  `controlTransfer(0xA1, 0x01, 0x0100, 0, buf, len)` (n4/h.java:218).
- Strict request → response state machine; a 3000 ms `heatItSetup` handshake
  runs before heating (n4/h.java:766).

## Frame (12 bytes, zero-padded)
```
[0xFF header][cmd_id?][fields...][checksum?]  -> pad with 0x00 to 12 bytes
```
- `cmd_id` present only when the command's has_id flag is true.
- `checksum` present only when checksum flag is true; value = (cmd_id + Σfields) & 0xFF.
  Header 0xFF is NOT included in the checksum (o4/r.java).
- Field encodings (o4/r.java a()): `u8`=1 byte, `u16`=big-endian 2 bytes,
  `r48/r56/r72/rDataLen`=raw bytes.
- Response: header byte must equal 0xFF, remainder is the payload (o4/q.java b()).

## Command catalogue  (name: id, checksum, has_id)
| name | id | cksum | has_id | notes |
|---|---|---|---|---|
| MSG_STATUS | 0x00 | yes | yes | status read; reply fields s16,u8,u8,u16 |
| GET_STATISTICS | 0x07 | yes | yes | |
| MSG_START_HEATING | 0x08 | yes | yes | fields: u8 temperature_id (0-3), u8 time_id (0-2) |
| SET_LED_SCALE | 0x0A | yes | yes | fields: u8 r,g,b,scale |
| VERSION_INFORMATION | 0x0D | no | no | response-parse only (not a request) |
| INTERNAL_MEMORY | 0x07 | no | no | response-parse only |
| APPROVAL_STATUS | 0x0F | yes | yes | |
| MSG_NEW_HEATING_TIME | 0x18 | yes | yes | |
| IDENTIFY | 0x30 | no | yes | safe read-only handshake probe |
| SETUP | 0x31 | no | yes | precedes heating |
| ACK | 0xF0 | no | yes | |
| NACK | 0xF1 | no | yes | |

(Remaining ids 0x04/0x32/0x34/0x36/0xB0/0xB2/0xB3/0xB4 are bootloader/flash ops.)

## Temperature / time
- The wire carries indices, not raw temperatures. Firmware maps index -> temp and
  regulates the element (DB schema: `temperature_id` 0-3, `time_id` 0-2,
  `temp_max_heat` 0-1000, `preheating_time` 0-30000). So a client sending the same
  indices is no less safe than the official app — the cap is in hardware.
- App-side display table (n4/h.java j()):
  - variant PID 0xFCBA/0xFCA9: levels {48, 50, 51, 53} °C
  - other variants: {47, 48.5, 50, 51.5} °C

## Hardware-verified (Kamedi 0x32F9/0x0001, classic USB-C)
- Transport confirmed: config 2 "USB Interface", claim intf 0, bulk EP 0x02 OUT / 0x82 IN.
- Frame + checksum confirmed: MSG_GET_STATUS `FF 02 02` -> `FF 00 01 65 00 00 00 00 66`
  (id 0x00 MSG_STATUS; s16, u8, u8, u16, checksum 0x66 = (0x00+0x01+0x65)&0xFF). ✓
- Working cold (no handshake): MSG_GET_STATUS(0x02), GET_STATISTICS(0x07), MSG_ADDRESS_LIST(0x0E); ids 0x0B/0x0C ACK.
- NACK cold (need handshake/payload): IDENTIFY 0x30, SETUP 0x31, RUN_APP 0x36, APPROVAL_STATUS 0x0F.
### Full heating sequence — VERIFIED end-to-end (tip held 47.0C at temp_id 0)
1. APPROVAL_STATUS (0x0F) + r56 token (7 bytes) + u8 0x10  -> ACK (0xF0)
   token = bytes of deviceTimestamp.charAt(11,9,7,5,3,1) then [sum & 0xFF]
   deviceTimestamp = first 12 chars of the USB serial (e.g. '250509125844' -> 2025-05-09 12:58:44)
   for serial 250509125844: token = 34 38 32 39 35 35 41
2. ARM (0x0C)                                              -> ACK
3. MSG_START_HEATING (0x08) u8 temperature_id, u8 time_id  -> reply FF 08 .. (accepted; NOT 0xF1)
4. poll MSG_GET_STATUS (0x02): MSG_STATUS s16 = tip temp x10 in degC
5. ARM (0x0C) again ends the cycle.
Observed: temp_id 0 regulated to ~47C; firmware holds target and limits — same as the app.
0x30/0x31/0x36 (IDENTIFY/SETUP/RUN_APP) are bootloader-only and NACK in app mode (not needed).

## Client
`heatit_mac.py` — read-only by default (IDENTIFY, MSG_STATUS). `--heat --temp N --time M`
sends SETUP then MSG_START_HEATING. Run with the dongle in the Mac's USB port:
```
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/opt/hidapi/lib .venv/bin/python heatit_mac.py
```
