// EdgeGuard v2 on ESP32: gradient-boosting machine-failure detection,
// fully on-device, no internet needed. Model in model.h (written by
// src/train.py from the UCI AI4I 2020 dataset, CC BY 4.0).
// Replace readSensors() with real drivers (temperature, tachometer,
// torque/current sensing, tool-wear counter).
// Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
#include <math.h>
#include "model.h"

static const int ALERT_LED = 2;
static const unsigned long SAMPLE_MS = 1000;

struct Reading {
  float air_temp_k, process_temp_k, rpm, torque_nm, tool_wear_min;
  char product_type;  // 'L', 'M' or 'H'
};

// Demo values alternate healthy / worn-overloaded every 10 seconds so the
// alert path can be checked on a bare board.
Reading readSensors() {
  bool faulty = (millis() / 10000) % 2 == 1;
  if (faulty) return {302.0f, 310.0f, 1200.0f, 65.0f, 240.0f, 'L'};
  return {298.1f, 308.6f, 1551.0f, 42.8f, 0.0f, 'M'};
}

void setup() {
  Serial.begin(115200);
  pinMode(ALERT_LED, OUTPUT);
  Serial.println("EdgeGuard v2 running. Watching machine...");
}

void loop() {
  Reading r = readSensors();
  float x[10] = {r.air_temp_k, r.process_temp_k,
                 r.process_temp_k - r.air_temp_k, r.rpm, r.torque_nm,
                 r.tool_wear_min,
                 r.torque_nm * r.rpm * 2.0f * 3.14159265f / 60.0f,
                 r.product_type == 'L' ? 1.0f : 0.0f,
                 r.product_type == 'M' ? 1.0f : 0.0f,
                 r.tool_wear_min * r.torque_nm};
  uint32_t t0 = micros();
  float p = edgeguard_predict(x);
  uint32_t dt = micros() - t0;
  bool alert = p >= EG_THRESHOLD;
  digitalWrite(ALERT_LED, alert ? HIGH : LOW);
  Serial.printf("air=%.1fK proc=%.1fK rpm=%.0f torque=%.1fNm wear=%.0fmin "
                "failure=%.4f inference=%luus %s\n",
                r.air_temp_k, r.process_temp_k, r.rpm, r.torque_nm,
                r.tool_wear_min, p, (unsigned long)dt,
                alert ? "ALERT" : "ok");
  delay(SAMPLE_MS);
}
