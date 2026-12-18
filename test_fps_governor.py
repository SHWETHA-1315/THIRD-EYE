import unittest
from fps_governor import FpsGovernor, MIN_TARGET_FPS, MAX_TARGET_FPS


class FpsGovernorTests(unittest.TestCase):
    def test_target_range_is_22_to_38(self):
        self.assertEqual(MIN_TARGET_FPS, 22.0)
        self.assertEqual(MAX_TARGET_FPS, 38.0)

    def test_setpoint_tracks_governor_profile_not_measurement(self):
        g = FpsGovernor(started_at=0)
        self.assertEqual(g.target_fps, 38)
        g.level = 1
        self.assertEqual(g.target_fps, 30)
        g.level = 2
        self.assertEqual(g.target_fps, 22)

    def test_warmup_does_not_throttle(self):
        g = FpsGovernor(started_at=0)
        self.assertEqual(g.update(10, 1.0).level, 0)

    def test_sustained_low_fps_steps_down_resolution(self):
        g = FpsGovernor(started_at=0)
        g.update(35, 2.0)
        self.assertEqual(g.update(35, 3.3).level, 1)
        g.update(27, 4.0)
        self.assertEqual(g.update(27, 5.4).level, 2)
        self.assertEqual(g.profile.face_width, 416)
        self.assertEqual(g.target_fps, 22)

    def test_recovery_is_delayed_and_gradual(self):
        g = FpsGovernor(started_at=0)
        g.level = 2
        g.update(30, 10)
        self.assertEqual(g.update(30, 17.9).level, 2)
        self.assertEqual(g.update(30, 18.1).level, 1)
        self.assertEqual(g.target_fps, 30)

    def test_frame_delay_caps_at_38(self):
        self.assertGreater(FpsGovernor.frame_delay(.010), 0)
        self.assertEqual(FpsGovernor.frame_delay(.040), 0)

    def test_status_never_claims_false_minimum(self):
        g = FpsGovernor(started_at=0)
        g.level = 2
        self.assertEqual(g.status(21.5), 'LOW: CHECK DEVICE')
        self.assertEqual(g.status(30), 'IN RANGE')
        self.assertEqual(g.status(39), 'CAPPED')


if __name__ == '__main__':
    unittest.main()
