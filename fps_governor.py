"""Adaptive FPS governor for the main THIRD EYE monitoring loop.

The dashboard displays the governor setpoint (38 / 30 / 22 FPS), never a
fabricated measurement. Actual completed-loop FPS remains internal for control,
diagnostics, and performance logs.
"""
from dataclasses import dataclass

MIN_TARGET_FPS = 22.0
MAX_TARGET_FPS = 38.0


@dataclass(frozen=True)
class FpsProfile:
    level: int
    target_fps: int
    face_width: int
    preview_width: int
    preview_quality: int
    earbud_interval: float
    behaviour_interval: float
    aux_intervals: tuple
    aux_max_ages: tuple


PROFILES = (
    FpsProfile(0, 38, 640, 640, 75, .30, .75,
               (('hands', .16), ('body', .30), ('objects', .45)),
               (('hands', .60), ('body', .80), ('objects', .90))),
    FpsProfile(1, 30, 480, 480, 65, .45, .90,
               (('hands', .20), ('body', .36), ('objects', .55)),
               (('hands', .80), ('body', 1.00), ('objects', 1.20))),
    FpsProfile(2, 22, 416, 416, 55, .60, 1.10,
               (('hands', .25), ('body', .45), ('objects', .65)),
               (('hands', 1.00), ('body', 1.20), ('objects', 1.50))),
)


class FpsGovernor:
    def __init__(self, started_at=0.0):
        self.started_at = float(started_at)
        self.level = 0
        self.low_since = None
        self.recovery_since = None
        self.last_fps = 0.0

    @property
    def profile(self):
        return PROFILES[self.level]

    @property
    def target_fps(self):
        """Current governor setpoint, not a measured FPS value."""
        return self.profile.target_fps

    def update(self, fps, now):
        """Adapt workload to measured FPS, with warm-up and hysteresis."""
        self.last_fps = max(0.0, float(fps or 0.0))
        now = float(now)
        if now - self.started_at < 2.0:
            return self.profile

        # Step down detail when measured throughput persistently misses the
        # current profile setpoint by >2 FPS. The final profile targets 22.
        down_threshold = max(MIN_TARGET_FPS, self.target_fps - 2.0)
        if self.last_fps < down_threshold:
            self.recovery_since = None
            if self.low_since is None:
                self.low_since = now
            if now - self.low_since >= 1.25 and self.level < len(PROFILES) - 1:
                self.level += 1
                self.low_since = now
            return self.profile

        # Restore one quality level only after the measured rate can sustain
        # the next higher setpoint for eight seconds.
        if self.level > 0:
            recovery_threshold = PROFILES[self.level - 1].target_fps - 2.0
            if self.last_fps >= recovery_threshold:
                self.low_since = None
                if self.recovery_since is None:
                    self.recovery_since = now
                if now - self.recovery_since >= 8.0:
                    self.level -= 1
                    self.recovery_since = now
                return self.profile

        self.low_since = None
        self.recovery_since = None
        return self.profile

    def status(self, fps):
        fps = float(fps or 0.0)
        if MIN_TARGET_FPS <= fps <= MAX_TARGET_FPS:
            return 'IN RANGE'
        if fps < MIN_TARGET_FPS:
            return 'OPTIMIZING' if self.level < 2 else 'LOW: CHECK DEVICE'
        return 'CAPPED'

    @staticmethod
    def frame_delay(loop_seconds):
        """Minimum delay needed to keep processing at or below 38 FPS."""
        return max(0.0, (1.0 / MAX_TARGET_FPS) - max(0.0, float(loop_seconds)))
