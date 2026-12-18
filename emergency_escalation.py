"""Debounced, one-shot 5-second driver-slump escalation timer."""

class SlumpEscalation:
    def __init__(self, delay_seconds=5.0):
        self.delay_seconds=float(delay_seconds)
        if self.delay_seconds<=0:
            raise ValueError('delay_seconds must be positive')
        self.started_at=None
        self.sent=False

    def reset(self):
        self.started_at=None
        self.sent=False

    def update(self, elapsed, active):
        """Return True once when an observed slump persists for the delay."""
        if not active:
            self.reset()
            return False
        elapsed=float(elapsed)
        if self.started_at is None:
            self.started_at=elapsed
            self.sent=False
            return False
        if not self.sent and elapsed-self.started_at>=self.delay_seconds:
            self.sent=True
            return True
        return False

    def elapsed(self, now):
        return max(0.0,float(now)-self.started_at) if self.started_at is not None else 0.0
