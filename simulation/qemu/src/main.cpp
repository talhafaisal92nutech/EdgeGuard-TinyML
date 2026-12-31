// EdgeGuard TinyML - ESP32 QEMU simulation (Espressif QEMU fork)
// Runs the EXACT heavy trained model: firmware/edgeguard_esp32/model.h
// (500-tree HistGradientBoosting, 883 KB header, UCI AI4I 2020).
// QEMU has no DHT22/MPU6050/ACS712 attached, so sensor scenarios are
// fed in firmware using the same documented mapping as sketch.ino
// (temp/humidity/vibration/load -> model features). GPIO writes for
// green LED (27), red LED (26) and buzzer (25) are real firmware
// writes; their state is also printed on serial because QEMU has no
// visible LEDs. Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
#include <Arduino.h>
#include <math.h>
#include "../../../firmware/edgeguard_esp32/model.h"

static const int BUZZER_PIN = 25;
static const int RED_LED = 26;
static const int GREEN_LED = 27;

struct Scenario {
  float tempC, humidity, vibG, load, wearMin;
  const char *label;
};

// Same sweep verified earlier on host with the same model.h.
static const Scenario SCENARIOS[] = {
    {25.0f, 55.0f, 0.02f, 0.10f, 0.0f,   "normal, light load"},
    {28.0f, 55.0f, 0.05f, 0.30f, 20.0f,  "normal, medium load"},
    {30.0f, 60.0f, 0.15f, 0.55f, 60.0f,  "warm, load rising"},
    {34.0f, 62.0f, 0.45f, 0.80f, 140.0f, "hot, vibration, heavy load"},
    {38.0f, 65.0f, 0.90f, 1.00f, 240.0f, "fault: overheated, worn, overloaded"},
    {26.0f, 52.0f, 0.03f, 0.15f, 240.0f, "load removed again"},
};
static const int N_SCENARIOS = sizeof(SCENARIOS) / sizeof(SCENARIOS[0]);
static int idx = 0;

void setup() {
  Serial.begin(115200);
  pinMode(RED_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  Serial.println();
  Serial.println("EdgeGuard TinyML QEMU ESP32 simulation - EG-MT-2026-001");
  Serial.printf("Model: %d trees, %d nodes (exact heavy model.h)\n",
                EG_TREES, EG_NODES);
}

void loop() {
  const Scenario &s = SCENARIOS[idx % N_SCENARIOS];
  idx++;

  float airK = s.tempC + 273.15f;
  float procK = airK + 10.5f + s.vibG * 4.0f + s.load * 2.0f;
  float rpm = 1550.0f - s.load * 350.0f;
  float torque = 20.0f + s.load * 55.0f;
  float x[10] = {airK, procK, procK - airK, rpm, torque, s.wearMin,
                 torque * rpm * 2.0f * 3.14159265f / 60.0f,
                 0.0f, 1.0f, s.wearMin * torque};
  uint32_t t0 = micros();
  float p = edgeguard_predict(x);
  uint32_t dt = micros() - t0;
  bool alert = p >= EG_THRESHOLD;

  digitalWrite(GREEN_LED, alert ? LOW : HIGH);
  digitalWrite(RED_LED, alert ? HIGH : LOW);
  if (alert) tone(BUZZER_PIN, 2000); else noTone(BUZZER_PIN);

  Serial.printf("temp=%.1fC hum=%.0f%% vib=%.2fg load=%.2f torque=%.1fNm "
                "rpm=%.0f wear=%.0fmin failure=%.4f inference=%luus %s | "
                "greenLED=%s redLED=%s buzzer=%s | %s\n",
                s.tempC, s.humidity, s.vibG, s.load, torque, rpm,
                s.wearMin, p, (unsigned long)dt, alert ? "ALERT" : "ok",
                alert ? "OFF" : "ON", alert ? "ON" : "OFF",
                alert ? "ON(2000Hz)" : "OFF", s.label);
  delay(1000);
}
