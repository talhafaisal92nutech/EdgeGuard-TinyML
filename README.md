# EdgeGuard TinyML v2

Heavy on-device machine-failure detection for ESP32. A 500-tree
gradient-boosting model watches air/process temperature, rotational
speed, torque and tool wear, and raises an alert the moment a machine
drifts toward failure — entirely on the microcontroller, no internet,
no cloud.

Built by Muhammad Talha, Computer Engineering, NUTECH Islamabad.
Signature: EG-MT-2026-001

## Dataset (honest note)

**AI4I 2020 Predictive Maintenance Dataset**, UCI Machine Learning
Repository, DOI [10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C),
licensed **CC BY 4.0**. 10,000 machining cycles, 339 machine failures
(3.39%). The CSV is included in `data/` with its SHA-256 recorded in
`model.json`; `src/train.py` re-downloads it from UCI if missing.

AI4I 2020 is a **synthetic public benchmark that reflects real industrial
predictive-maintenance data** — it is not logged data from a real machine.
Real fault data is rarely published, which is why this benchmark exists.
Retrain on logged sensor data before trusting alerts in the field.

The five failure-mode columns (TWF, HDF, PWF, OSF, RNF) are excluded from
the features because they encode the answer (target leakage). Ten
features are used, including engineered temperature difference,
mechanical power (torque x speed) and wear x torque.

## Model selection

Four heavy models compared with 5-fold cross-validation on the training
part (80/20 stratified split, seed 42), then judged once on the held-out
test set of 2,000 cycles (68 failures):

| Model | CV F1 | Test accuracy | Precision | Recall | Test F1 | ROC-AUC |
|---|---|---|---|---|---|---|
| **HistGradientBoosting (500 trees)** | **0.881 ± 0.021** | **99.35%** | **96.61%** | **83.82%** | **0.898** | 0.975 |
| Random Forest (300 trees) | 0.848 ± 0.040 | 99.10% | 96.30% | 76.47% | 0.853 | 0.972 |
| Extra Trees (300 trees) | 0.728 ± 0.030 | 98.40% | 95.00% | 55.88% | 0.704 | 0.973 |
| MLP (128-64) | 0.691 ± 0.040 | 98.15% | 82.98% | 57.35% | 0.678 | 0.971 |

Selected model confusion matrix on the test set:
TN 1930, FP 2, FN 11, TP 57. Only 2 false alarms in 2,000 cycles, while
catching 57 of 68 failures. Full numbers in `docs/results.json`.

Class imbalance (3.39% failures) is handled with balanced class weights;
accuracy alone would be misleading here, so F1 drives model choice.

## ESP32 deployment

The trained ensemble is exported to compact static C arrays in
`firmware/edgeguard_esp32/model.h`: 500 trees, 30,392 nodes, about
**397 KB of flash** — comfortable on a 4 MB ESP32. Inference is 500 short
tree walks (roughly 3,000 comparisons); measured at 11.5 µs per reading
in compiled C on a host PC, and the sketch prints real inference time in
microseconds on the board. Expected well under 1 ms on ESP32 at 240 MHz
(estimate, not yet measured on hardware).

Python and C were verified to give identical probabilities on the same
readings (e.g. 0.323895 and 0.014363 for two borderline cycles), because
`src/predict.py` parses the exact same `model.h` arrays the firmware
runs. No TFLite Micro runtime is needed; plain C is smaller and faster
for tree ensembles.

## Circuit diagram

Full wiring is in `docs/circuit-diagram.png` (also `docs/circuit-diagram.pdf`,
A3). ESP32-S3-DevKitC-1 with BME280 temperature/humidity and MPU-6050
vibration on a shared I2C bus (SDA GPIO8, SCL GPIO9), DS18B20 process
temperature probe on GPIO4 (1-Wire, 4.7 kOhm pull-up), ACS712-20A current
sensor through a 10k/20k divider into GPIO1 (ADC1), A3144 Hall sensor for
RPM on GPIO5, active buzzer driven by a 2N2222 from GPIO6, and red/green
alert LEDs on GPIO7/GPIO10 through 330 Ohm. Power: 12 V adapter, 1 A fuse,
LM2596 buck set to 5.0 V for the board, ACS712 and buzzer; the board's
3.3 V rail feeds the I2C/1-Wire/Hall sensors. Common ground everywhere.
Torque is estimated from motor current and tool wear is a software counter
in firmware, matching the model inputs. Signature: EG-MT-2026-001

![EdgeGuard circuit diagram](docs/circuit-diagram.png)

## Simulations and combined report

Everything is combined in one representable package:

- **Combined report:** `docs/EdgeGuard-TinyML-Report.pdf` — dataset,
  model selection, testing results, circuit diagram, Wokwi simulation
  and QEMU exact-model run in one document, with honest limits.
- **Presentation:** `docs/EdgeGuard-TinyML-Presentation.pptx` — 8 slides
  with speaker notes, ready to show.
- **Wokwi circuit simulation:** `simulation/` — ESP32, DHT22 and
  MPU6050 real Wokwi parts, potentiometer substitutes the ACS712
  current sensor, buzzer and red/green LEDs. The live Wokwi run used a
  simplified threshold sketch with the same pins/logic because the
  883 KB `model.h` cannot be pasted into the web editor; a distilled
  40-tree model (99.30% test accuracy, 99.95% label agreement with the
  heavy model) is in `simulation/sketch_wokwi_web.ino` for web use.
  `simulation/circuit-layout-render.png` is a layout render from
  `diagram.json`, not a Wokwi screenshot.
- **QEMU exact-model simulation:** `simulation/qemu/` — the exact
  500-tree heavy model compiled with PlatformIO (flash 696,831 bytes)
  and booted in the Espressif QEMU ESP32 emulator. Normal:
  `failure=0.0000 ok`, green LED ON. Fault: `failure=1.0000 ALERT`,
  red LED ON, buzzer ON. Serial output and a real terminal screenshot
  are in that folder. QEMU has no sensors attached, so scenarios are
  fed in firmware with the documented mapping.

## Honest limits, in one place

- Dataset is a synthetic public benchmark, not logged real-machine data.
- Circuit is designed and documented, not yet tested on a physical board.
- Live Wokwi run used a simplified sketch; the distilled model is not
  the heavy model. The exact heavy model ran in QEMU.
- QEMU sensor scenarios are firmware-fed; no attached sensors.
- ESP32 inference under 1 ms is an estimate until measured on hardware.

## Layout

- `data/ai4i2020.csv` — UCI dataset (CC BY 4.0, attribution above)
- `src/train.py` — downloads data, compares models, exports `model.h`
- `src/predict.py` — same model on a PC, no scikit-learn needed
- `firmware/edgeguard_esp32/` — Arduino sketch; replace `readSensors()`
  with real drivers (temperature, tachometer, torque/current, wear counter)
- `docs/results.json` — full metrics, dataset hash, export size
- `docs/circuit-diagram.png` / `.pdf` — full wiring diagram with pin numbers
- `tests/test_predict.py` — sanity tests
- `simulation/` — Wokwi project (diagram.json, sketch.ino, model.h,
  distilled web sketch): DHT22 + MPU6050 real Wokwi parts,
  potentiometer substitutes the ACS712 current sensor; see
  `simulation/README-simulation.md`
- `simulation/qemu/` — QEMU ESP32 run of the exact heavy model:
  serial output, real terminal screenshot, flash image, rebuild steps
- `docs/EdgeGuard-TinyML-Report.pdf` — combined project report
- `docs/EdgeGuard-TinyML-Presentation.pptx` — 8-slide presentation

## Run it

```bash
pip install numpy pandas scikit-learn
python3 src/train.py        # retrain + regenerate model.h (a few minutes)
python3 src/predict.py      # healthy vs worn/overloaded demo
python3 tests/test_predict.py
```

For the board: open `firmware/edgeguard_esp32/edgeguard_esp32.ino` in the
Arduino IDE, select your ESP32 board, upload, Serial Monitor at 115200.
Demo readings alternate healthy / worn-overloaded every 10 seconds so the
alert LED path can be checked on a bare board.

## Roadmap

- Log real machine data and retrain on it
- Per-failure-mode output (heat, power, overstrain, tool wear)
- MQTT / LoRa uplink for alerts beyond the room
- Quantized int16 thresholds to halve flash use

Copyright (c) 2026 Muhammad Talha. All rights reserved. EG-MT-2026-001
Dataset: Matzka, S. (2020). AI4I 2020 Predictive Maintenance Dataset.
UCI Machine Learning Repository. CC BY 4.0.
