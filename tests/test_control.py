import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "com.streamdeckdreo.fan.sdPlugin")
)
import control
import session


class Controls(unittest.TestCase):
    def setUp(self):
        self.state = {
            "power_switch": True,
            "mode": "Normal",
            "speed": 9,
            "oscmode": "vertical",
            "fixed_angle": {"H": "10", "V": "5"},
            "oscrange": {"L": "-35", "R": "40", "D": "-15", "U": "25"},
            "childlock_switch": True,
        }
        fan = {
            "speed_range": [1, 9],
            "preset_modes": ["Normal", "Auto"],
            "fixed_angle": {"horizontal": {"range": [-60, 60], "step": 5}},
            "oscrange": {"horizontal_spacing": 30, "vertical_spacing": 30},
        }
        self.info = control.editor(
            {
                "config": {
                    "fan_entity_config": fan,
                    "toggle_entity_config": {"lock": {"field": "childlock_switch"}},
                }
            },
            self.state,
        )

    def plan(self, **values):
        return control.plan(self.info, values, self.state)

    def test_preserve_other_axis(self):
        self.assertEqual(self.plan(H="20"), {"fixed_angle": {"H": 20, "V": 5}})

    def test_limits_and_inputs(self):
        for v in [
            {"H": 61},
            {"H": 11},
            {"speed": 10},
            {"D": 10, "U": 20},
            {"unexpected": "on"},
            {},
        ]:
            with self.assertRaises(ValueError):
                self.plan(**v)

    def test_relative_controls(self):
        self.assertEqual(
            self.plan(speed="+1", power_switch="Toggle"),
            {"speed": 9, "power_switch": False},
        )

    def test_direction_capture(self):
        self.assertEqual(
            control.snapshot(self.info, self.state, True),
            {"H": "10", "D": "-15", "U": "25", "oscmode": "vertical"},
        )

    def test_snapshot_skips_lock(self):
        self.assertNotIn("childlock_switch", control.snapshot(self.info, self.state))

    def test_aim_before_swing(self):
        steps = list(
            control.sequence(self.plan(oscmode="vertical", H="25"), self.state)
        )
        self.assertEqual(
            steps,
            [
                {"oscmode": "fixed"},
                {"fixed_angle": {"H": 25, "V": 5}},
                {"oscmode": "vertical"},
            ],
        )

    def test_encrypted_storage(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "test.bin"
            session.save(path, {"sample": "temporary-value"})
            self.assertNotIn(b"temporary-value", path.read_bytes())
            self.assertEqual(session.read(path), {"sample": "temporary-value"})


if __name__ == "__main__":
    unittest.main()
