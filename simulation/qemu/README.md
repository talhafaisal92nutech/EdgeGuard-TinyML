# EdgeGuard TinyML — QEMU ESP32 simulation (exact heavy model)

Signature: EG-MT-2026-001, Muhammad Talha, NUTECH Islamabad.

This is the simulation that runs the **exact heavy trained model**:
`firmware/edgeguard_esp32/model.h`, 500-tree HistGradientBoosting,
30,392 nodes, 883 KB header, trained on UCI AI4I 2020. No distilled
model, no threshold substitute.

## How it was run (30 Dec 2026, verified)

1. PlatformIO compiled `src/main.cpp` for `esp32dev` (Arduino
   framework). Result: Flash 696,831 bytes (53.2%), RAM 23,404 bytes.
2. `esptool merge-bin` merged bootloader (0x1000), partitions
   (0x8000) and firmware (0x10000) into `flash_image.bin`, padded
   to exactly 4 MB.
3. Espressif QEMU fork (`qemu-system-xtensa`, esp-develop-9.2.2)
   booted it as an ESP32:

   ```
   qemu-system-xtensa -nographic -machine esp32 \
     -drive file=flash_image.bin,if=mtd,format=raw
   ```

4. Serial output is saved in `qemu-serial-output.txt`.
   `qemu-simulation-screenshot.png` is a real screenshot of that
   QEMU terminal (Xvfb + xterm + scrot), not a render.

## Verified serial results

- Normal scenarios: `failure=0.0000 ok`, green LED ON.
- Fault scenario (38C, vibration 0.90g, full load, wear 240 min):
  `failure=1.0000 ALERT`, green OFF, red LED ON, buzzer ON (2000 Hz).
- Inference time printed by firmware in QEMU: about 95-220 us
  per reading after the first. QEMU timing is host-dependent and
  is not a hardware timing claim.

## Honest limits

- QEMU emulates the ESP32 chip, flash, UART and GPIO writes. It has
  no DHT22, MPU6050 or ACS712 attached, so sensor scenarios are fed
  in firmware using the same documented mapping as `../sketch.ino`.
  LED/buzzer state is printed on serial because QEMU shows no LEDs.
- The Wokwi circuit (`../diagram.json`, `../sketch.ino`) remains the
  visual circuit simulation. This QEMU run is the proof that the
  exact 500-tree model itself boots and infers on emulated ESP32.
- Dataset is the UCI AI4I 2020 synthetic public benchmark, as
  documented in the main README.

## Rebuild

```
pio run -e esp32dev
python -m esptool --chip esp32 merge-bin -o flash_image.bin \
  --flash-mode dio --flash-freq 40m --flash-size 4MB \
  0x1000 .pio/build/esp32dev/bootloader.bin \
  0x8000 .pio/build/esp32dev/partitions.bin \
  0x10000 .pio/build/esp32dev/firmware.bin
truncate -s 4M flash_image.bin
./run-qemu.sh
```

`run-qemu.sh` expects Espressif QEMU at
`~/workspace/tools/esp32-qemu/qemu/bin/qemu-system-xtensa`.
Adjust the path for another machine.

Copyright (c) 2026 Muhammad Talha. All rights reserved. EG-MT-2026-001
