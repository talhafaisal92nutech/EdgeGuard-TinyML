# EdgeGuard TinyML — Wokwi simulation

Signature: EG-MT-2026-001, Muhammad Talha, NUTECH Islamabad.

## How to run it live in Wokwi

1. Open https://wokwi.com/projects/new/esp32
2. Replace `diagram.json` with the `diagram.json` in this folder.
3. Replace `sketch.ino` with the `sketch.ino` in this folder.
4. Add a new file named `model.h` and paste this folder's `model.h`
   into it (883 KB, the exact 500-tree model from the repo firmware).
5. Press the green play button. Serial Monitor (115200) prints one
   line per second.
6. Normal state: green LED on. Turn the potentiometer fully up
   (full current/load), or click the DHT22 and raise its temperature,
   and the model raises ALERT: red LED on, buzzer sounds, green off.

No external Arduino libraries are needed: DHT22 is read with a
hand-written single-wire routine and the MPU6050 with raw I2C
(`Wire` is built in).

## Honest sensor table

| Circuit role | Wokwi part | Real or substitute |
|---|---|---|
| Temperature + humidity | `wokwi-dht22` | Real Wokwi part (repo hardware uses BME280; DHT22 is the Wokwi equivalent) |
| Vibration | `wokwi-mpu6050` | Real Wokwi part, I2C 0x68, accel magnitude deviation in g |
| Current sensor | `wokwi-potentiometer` | **Substitute** — Wokwi does not model the ACS712. Knob position = motor current/load, mapped to torque 20–75 Nm |
| Buzzer | `wokwi-buzzer` | Real Wokwi part, 2000 Hz tone on fault |
| Red / green LED | `wokwi-led` + 330 ohm | Real Wokwi parts |
| Board | `wokwi-esp32-devkit-v1` | Real Wokwi part (repo hardware is ESP32-S3; same sketch logic) |

Tool wear is a software counter in firmware (grows while vibration
is high), exactly as documented in the main README. Process
temperature, rpm and torque are derived from the simulated sensors
with the documented mapping in `sketch.ino`; they are estimates,
not extra sensors.

## What was verified here, and what was not

- The exact simulation logic (sensor mapping + `model.h`) was
  compiled and run on a host PC, sweeping normal to fault inputs.
  Output is in `serial-output-host-run.txt`: normal readings give
  failure probability 0.0000 with green LED on; the overheated,
  worn, overloaded case gives 1.0000, ALERT, red LED and buzzer on.
  A sweep also confirmed full potentiometer load alone triggers
  ALERT, so the fault state is easy to reach in Wokwi.
- `circuit-layout-render.png` is a layout render drawn from
  `diagram.json`. It is **not** a Wokwi screenshot.
- The live Wokwi web simulation itself was not run from this
  environment: Wokwi CLI needs a `WOKWI_CLI_TOKEN` (not available
  here) and the web simulator needs an interactive browser session.
  `wokwi.toml` is included for CLI/VS Code use once a token and a
  compiled firmware binary exist. Run steps above to see it live
  and take the real screenshot.

Copyright (c) 2026 Muhammad Talha. All rights reserved. EG-MT-2026-001

## Update 30 Dec 2026 — distilled model for Wokwi web (asal sach)

Wokwi CLI asal mein try kiya gaya (v0.29.1): baghair
`WOKWI_CLI_TOKEN` ke nahi chalta, token Wokwi account se milta hai.
Is liye Wokwi web ke liye distilled model banaya gaya hai:

- `model_distilled.h` — 40-tree HistGradientBoosting, 34 KB.
  Ye heavy 500-tree model (883 KB, `model.h`) NAHI hai.
- `sketch_wokwi_web.ino` — single file, distilled model inline,
  kul 39 KB. Wokwi web par sirf diagram.json + ye ek file paste
  karni hai, alag model.h paste nahi karna.
- Distilled test numbers (2,000-row test set): accuracy 99.30%,
  precision 96.55%, recall 82.35%, F1 0.889. Heavy model se label
  agreement 99.95%.
- Host C compile verify: normal load failure=0.0009 ok, full load
  failure=0.9836 ALERT, hot+worn+full load failure=0.9382 ALERT.
- Torque mapping 30-75 Nm rakhi hai taake normal haal dataset ki
  range ke andar rahe.

Asal heavy model repo firmware mein hi hai. Jab Wokwi token mil
jaye to wokwi-cli/VS Code local files se wahi 883 KB model.h
chala sakta hai.

## Update 30 Dec 2026 — QEMU mein asal heavy model chal gaya

Wokwi token ke baghair bhi asal simulation ho gayi hai. Espressif
QEMU fork mein ESP32 emulate karke exact 500-tree heavy model
(883 KB `model.h`) chalaya gaya hai, distilled ya threshold wala
nahi. PlatformIO se firmware compile hua (Flash 696,831 bytes),
esptool se 4 MB flash image bani, QEMU boot hua aur serial par
normal par failure=0.0000 ok, fault par failure=1.0000 ALERT,
red LED ON, buzzer ON aaya. Saboot `qemu/` folder mein hai:
`qemu-serial-output.txt` aur asal terminal screenshot
`qemu-simulation-screenshot.png`. QEMU mein sensors attached nahi,
is liye scenarios firmware mein documented mapping se diye gaye
hain, ye baat `qemu/README.md` mein saaf likhi hai.
