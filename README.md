# open-heat

Use your "heat it" insect-bite dongle straight from a computer or Android phone —
no app store, no account. Open a web page, plug in the dongle, press to heat.

This is an independent, community project. It is not made by or endorsed by Kamedi /
heat it. It works with the "heat it Dongle classic USB-C".

---

## The easy way (most people) — just a web page

You need: Google Chrome or Microsoft Edge (Safari and Firefox will not work),
on a Windows PC, Mac, Chromebook, Linux PC, or an Android phone.

1. Open this page in Chrome or Edge:
   https://sixhobbits.github.io/open-heat/
2. Plug the heat it dongle into your USB-C port.
   (On an Android phone you may need a USB-C "OTG" adapter.)
3. Click "Connect dongle". A little window pops up — choose
   "heat it Dongle classic USB-C" and click Connect.
4. Pick a strength (temp 0 is mildest, 3 is warmest) and a time.
5. Put the small metal tip on the insect bite, then press and hold "Hold to heat".
   Let go to stop. The number on screen is how hot the tip is.

That is the whole thing. Nothing gets installed.

If "Connect dongle" shows no device: unplug and replug, make sure you are using
Chrome or Edge, and close the official heat it app and any other tab using the dongle
(only one program can use it at a time).

---

## The advanced way — run it from the command line (Python)

For Windows, Mac, or Linux. You need Python 3 and libusb.

```bash
# Mac:    brew install libusb
# Ubuntu: sudo apt install libusb-1.0-0
# Windows: install libusb via Zadig, or use the web page above instead

pip install pyusb
python heatit.py                       # show the tip temperature
python heatit.py --heat --temp 0 --time 0 --seconds 6   # run one heat cycle
```

---

## How to feel safe about this

- The dongle's own chip controls the temperature and limits it — exactly as it does
  with the official app. This project only sends the same "start" instructions the
  app sends; it cannot make the tip hotter than the device allows.
- In testing, the mildest setting settled around 47 °C, the same as the real app.
- Still, this is heat against skin. Do not use it on broken skin, on very young
  children, or anywhere the official instructions warn against. If it feels too hot,
  let go — heating stops immediately.

## How it works (for the curious)

The dongle is a normal USB device. The page/script talks to it with small 12-byte
messages: it proves it is allowed to talk (a code derived from the dongle's serial
number), tells it to get ready, then tells it to heat at a chosen strength, while
reading the temperature back. Full details are in [PROTOCOL.md](PROTOCOL.md).

## Licence

MIT — see [LICENSE](LICENSE). Use at your own risk.
