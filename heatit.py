#!/usr/bin/env python3
"""
heat it — macOS client (reverse-engineered from de.ka.kamedi.heat_it),
verified end-to-end against a "heat it Dongle classic USB-C" (VID 0x32F9/PID 1).

Confirmed working sequence:
  1. APPROVAL_STATUS (0x0F) + 7-byte r56 token + u8 0x10   -> ACK (0xF0)
       token = bytes of deviceTimestamp.charAt(11,9,7,5,3,1) + their sum & 0xFF
       deviceTimestamp = first 12 chars of the USB serial string
  2. ARM (0x0C)                                             -> ACK
  3. MSG_START_HEATING (0x08) u8 temperature_id, u8 time_id -> accepted; heats
  4. MSG_GET_STATUS (0x02) -> MSG_STATUS (0x00); s16 field = tip temp x10 (degC)
  5. ARM (0x0C) again ends the cycle.

Transport: vendor-specific USB, config "USB Interface", bulk EP 0x02 OUT / 0x82 IN,
12-byte frames: [0xFF] [id] [fields] [checksum]; checksum=(id+Σfields)&0xFF; u16 big-endian.

temperature_id 0-3 / time_id 0-2 are the same indices the official app sends; the
dongle firmware owns temperature regulation (observed: it holds the target and
auto-limits), so this is no less safe than the official app.

  DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/python heatit_mac.py            # status only
  ... heatit_mac.py --heat --temp 0 --time 0 --seconds 6                                 # run a cycle
"""
import argparse, sys, time
import usb.core, usb.util

VID, PID = 0x32F9, 0x0001
EP_OUT, EP_IN = 0x02, 0x82
ID_APPROVAL, ID_ARM, ID_HEAT, ID_STATUS = 0x0F, 0x0C, 0x08, 0x02
ACK, NACK = 0xF0, 0xF1

def ck(body): return body + [sum(body) & 0xFF]
def hexs(b): return " ".join(f"{x:02X}" for x in bytes(b))

class Dongle:
    def __init__(self):
        d = usb.core.find(idVendor=VID, idProduct=PID)
        if d is None:
            sys.exit("heat it dongle not found on the Mac.")
        self.d = d
        self.serial = usb.util.get_string(d, d.iSerialNumber)
        for cfg in d:
            for intf in cfg:
                nm = usb.util.get_string(d, intf.iInterface) if intf.iInterface else ""
                if nm == "USB Interface":
                    d.set_configuration(cfg.bConfigurationValue)
        usb.util.claim_interface(d, 0)

    def token(self):
        ts = self.serial[:12]
        if len(ts) != 12:
            sys.exit(f"unexpected serial {self.serial!r}")
        t = [ord(ts[11 - i * 2]) & 0xFF for i in range(6)]
        t.append(sum(t) & 0xFF)
        return t

    def tx(self, body, wait=0.1):
        rep = [0xFF] + body
        rep += [0] * (12 - len(rep))
        self.d.write(EP_OUT, bytes(rep), timeout=400)
        time.sleep(wait)
        try:
            return bytes(self.d.read(EP_IN, 64, timeout=500))
        except usb.core.USBError:
            return None

    def status_temp(self):
        r = self.tx(ck([ID_STATUS]))
        return ((r[2] << 8) | r[3]) / 10.0 if r and r[1] == 0x00 else None

    def approve(self):
        r = self.tx(ck([ID_APPROVAL] + self.token() + [0x10]))
        return bool(r and r[1] == ACK)

    def arm(self):
        r = self.tx(ck([ID_ARM]))
        return bool(r and r[1] == ACK)

    def start_heating(self, temp_id, time_id):
        r = self.tx(ck([ID_HEAT, temp_id & 0xFF, time_id & 0xFF]))
        return r, bool(r and r[1] != NACK)

    def close(self):
        usb.util.dispose_resources(self.d)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heat", action="store_true")
    ap.add_argument("--temp", type=int, default=0, choices=range(0, 4), help="temperature_id 0-3")
    ap.add_argument("--time", type=int, default=0, choices=range(0, 3), help="time_id 0-2")
    ap.add_argument("--seconds", type=float, default=6.0, help="status-poll duration")
    args = ap.parse_args()

    g = Dongle()
    print(f"Dongle serial {g.serial!r}  idle tip {g.status_temp():.1f}C")
    if not args.heat:
        g.close(); return

    if not g.approve(): sys.exit("approval rejected")
    if not g.arm():     sys.exit("arm rejected")
    r, ok = g.start_heating(args.temp, args.time)
    print(f"START_HEATING temp_id={args.temp} time_id={args.time}: {hexs(r)} "
          f"-> {'accepted' if ok else 'NACK'}")
    if not ok: g.close(); sys.exit(1)

    print("Do not hold the tip. Tip temperature:")
    t0 = 0.0
    while t0 <= args.seconds:
        print(f"  +{t0:4.1f}s  {g.status_temp():.1f}C")
        time.sleep(0.5); t0 += 0.5
    g.arm()  # end the cycle
    print(f"ended; tip {g.status_temp():.1f}C")
    g.close()

if __name__ == "__main__":
    main()
