// EdgeGuard TinyML - Wokwi simulation sketch (ESP32 DevKit V1)
// Same anomaly model as the repo firmware: model.h is the exact
// 500-tree HistGradientBoosting export trained on UCI AI4I 2020.
// Sensors in Wokwi:
//   DHT22  (real Wokwi part)  - temperature + humidity, GPIO15
//   MPU6050 (real Wokwi part) - vibration (accel magnitude), I2C 21/22
//   Potentiometer (SUBSTITUTE) - stands in for the ACS712 current
//     sensor, which Wokwi does not model. Turning it up = more
//     motor current = more torque/load. GPIO34 (ADC1)
// Outputs: green LED GPIO27 (normal), red LED GPIO26 + buzzer
// GPIO25 (fault). Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
#include <Wire.h>
#include <math.h>
#include "model.h"

static const int DHT_PIN = 15;
static const int POT_PIN = 34;      // current-sensor substitute
static const int BUZZER_PIN = 25;
static const int RED_LED = 26;
static const int GREEN_LED = 27;
static const uint8_t MPU_ADDR = 0x68;

// ---- DHT22 single-wire read (no external library needed) ----
bool readDHT22(float &tempC, float &humidity) {
  uint8_t data[5] = {0, 0, 0, 0, 0};
  pinMode(DHT_PIN, OUTPUT);
  digitalWrite(DHT_PIN, LOW);
  delay(2);                          // start signal >= 1 ms
  digitalWrite(DHT_PIN, HIGH);
  delayMicroseconds(30);
  pinMode(DHT_PIN, INPUT_PULLUP);
  auto waitLevel = [](int level, int timeoutUs) {
    int t = 0;
    while (digitalRead(DHT_PIN) != level) {
      if (++t > timeoutUs) return false;
      delayMicroseconds(1);
    }
    return true;
  };
  if (!waitLevel(LOW, 100)) return false;    // sensor response
  if (!waitLevel(HIGH, 100)) return false;
  if (!waitLevel(LOW, 100)) return false;
  for (int i = 0; i < 40; i++) {
    if (!waitLevel(HIGH, 70)) return false;
    delayMicroseconds(40);                    // >28us high means '1'
    data[i / 8] = (data[i / 8] << 1) | (digitalRead(DHT_PIN) == HIGH);
    if (!waitLevel(LOW, 70)) return false;
  }
  if (((data[0] + data[1] + data[2] + data[3]) & 0xFF) != data[4])
    return false;
  humidity = ((data[0] << 8) | data[1]) / 10.0f;
  int16_t rawT = ((data[2] & 0x7F) << 8) | data[3];
  tempC = (data[2] & 0x80) ? -rawT / 10.0f : rawT / 10.0f;
  return true;
}

// ---- MPU6050 raw I2C: vibration = accel magnitude deviation ----
bool readVibrationG(float &vibG) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);                            // ACCEL_XOUT_H
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)MPU_ADDR, 6) != 6) return false;
  int16_t ax = (Wire.read() << 8) | Wire.read();
  int16_t ay = (Wire.read() << 8) | Wire.read();
  int16_t az = (Wire.read() << 8) | Wire.read();
  float gx = ax / 16384.0f, gy = ay / 16384.0f, gz = az / 16384.0f;
  float mag = sqrtf(gx * gx + gy * gy + gz * gz);
  vibG = fabsf(mag - 1.0f);                    // 0 g when still
  return true;
}

float toolWearMin = 0.0f;  // software wear counter, as in repo firmware

void setup() {
  Serial.begin(115200);
  pinMode(RED_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  Wire.begin(21, 22);
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x6B);                            // PWR_MGMT_1
  Wire.write(0);                               // wake up
  Wire.endTransmission();
  Serial.println("EdgeGuard TinyML Wokwi simulation - EG-MT-2026-001");
  Serial.println("Turn the potentiometer up (current/load) or raise "
                 "DHT22 temperature to trigger a fault.");
}

void loop() {
  float tempC = 25.0f, humidity = 50.0f, vibG = 0.0f;
  bool dhtOk = readDHT22(tempC, humidity);
  bool mpuOk = readVibrationG(vibG);
  float load = analogRead(POT_PIN) / 4095.0f;  // 0..1 current substitute
  if (vibG > 0.3f) toolWearMin += 1.0f;        // wear grows under vibration
  if (toolWearMin > 260.0f) toolWearMin = 260.0f;

  // Map simulated sensors onto the model features (documented mapping):
  float airK = tempC + 273.15f;
  float procK = airK + 10.5f + vibG * 4.0f + load * 2.0f;
  float rpm = 1550.0f - load * 350.0f;
  float torque = 20.0f + load * 55.0f;         // current -> torque estimate
  float x[10] = {airK, procK, procK - airK, rpm, torque, toolWearMin,
                 torque * rpm * 2.0f * 3.14159265f / 60.0f,
                 0.0f, 1.0f, toolWearMin * torque};  // product type M
  uint32_t t0 = micros();
  float p = edgeguard_predict(x);
  uint32_t dt = micros() - t0;
  bool alert = p >= EG_THRESHOLD;

  digitalWrite(GREEN_LED, alert ? LOW : HIGH);
  digitalWrite(RED_LED, alert ? HIGH : LOW);
  if (alert) tone(BUZZER_PIN, 2000); else noTone(BUZZER_PIN);

  Serial.printf("temp=%.1fC hum=%.0f%% vib=%.2fg load=%.2f torque=%.1fNm "
                "rpm=%.0f wear=%.0fmin failure=%.4f inference=%luus %s%s%s\n",
                tempC, humidity, vibG, load, torque, rpm, toolWearMin, p,
                (unsigned long)dt, alert ? "ALERT" : "ok",
                dhtOk ? "" : " [DHT read failed, defaults used]",
                mpuOk ? "" : " [MPU read failed]");
  delay(1000);
}
