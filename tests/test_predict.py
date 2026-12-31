"""Tests for EdgeGuard v2 predictor. Run: python3 tests/test_predict.py
Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from predict import predict  # noqa: E402


def test_healthy_reading_is_not_failure():
    assert predict(298.1, 308.6, 1551, 42.8, 0, "M") < 0.5


def test_worn_overloaded_machine_alerts():
    assert predict(302.0, 310.0, 1200, 65.0, 240, "L") > 0.5


def test_probability_stays_in_range():
    for args in [(290, 300, 1000, 10, 0, "H"), (310, 320, 3000, 80, 260, "L"),
                 (295, 305, 1400, 40, 100, "M")]:
        p = predict(*args)
        assert 0.0 <= p <= 1.0


if __name__ == "__main__":
    test_healthy_reading_is_not_failure()
    test_worn_overloaded_machine_alerts()
    test_probability_stays_in_range()
    print("all 3 tests passed")
