"""Run the EdgeGuard v2 model on a PC.

Parses the exact same tree arrays the ESP32 firmware uses
(firmware/edgeguard_esp32/model.h), so PC and board maths are identical
by construction. No scikit-learn needed at inference time.

Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
"""
import math
import re
from pathlib import Path

HEADER = (Path(__file__).resolve().parent.parent
          / "firmware" / "edgeguard_esp32" / "model.h").read_text()


def _array(name):
    body = re.search(name + r"\[\d+\] = \{([^}]*)\}", HEADER).group(1)
    return [float(v.rstrip("f")) for v in body.split(",")]


BASELINE = float(re.search(r"EG_BASELINE = ([\-0-9.]+)f", HEADER).group(1))
STARTS = [int(v) for v in _array("EG_TREE_START")]
FEATURE = [int(v) for v in _array("EG_FEATURE")]
THRESHOLD_V = _array("EG_THRESHOLD_V")
LEFT = [int(v) for v in _array("EG_LEFT")]
RIGHT = [int(v) for v in _array("EG_RIGHT")]
VALUE = _array("EG_VALUE")


def features(air_temp_k, process_temp_k, rpm, torque_nm, tool_wear_min,
             product_type="M"):
    return [air_temp_k, process_temp_k, process_temp_k - air_temp_k, rpm,
            torque_nm, tool_wear_min, torque_nm * rpm * 2 * math.pi / 60.0,
            1.0 if product_type == "L" else 0.0,
            1.0 if product_type == "M" else 0.0,
            tool_wear_min * torque_nm]


def predict(air_temp_k, process_temp_k, rpm, torque_nm, tool_wear_min,
            product_type="M"):
    """Return machine-failure probability between 0 and 1."""
    x = features(air_temp_k, process_temp_k, rpm, torque_nm, tool_wear_min,
                 product_type)
    raw = BASELINE
    for base in STARTS:
        i = 0
        while FEATURE[base + i] >= 0:
            i = (LEFT[base + i] if x[FEATURE[base + i]] <= THRESHOLD_V[base + i]
                 else RIGHT[base + i])
        raw += VALUE[base + i]
    return 1.0 / (1.0 + math.exp(-raw))


if __name__ == "__main__":
    healthy = predict(298.1, 308.6, 1551, 42.8, 0, "M")
    faulty = predict(302.0, 310.0, 1200, 65.0, 240, "L")
    print(f"healthy reading -> failure probability {healthy:.4f}")
    print(f"worn, overloaded -> failure probability {faulty:.4f}")
