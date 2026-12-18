"""Chest-only emergency timer; forward slump never requests remote actions."""
from emergency_escalation import SlumpEscalation

class EmergencyCues:
    def __init__(self):
        self.chest=SlumpEscalation(10.0)
        self.last=None
        self.notified=False

    def reset(self):
        self.chest.reset();self.last=None;self.notified=False

    def update(self, now, chest, slump, armed):
        # Slump argument intentionally ignored. Local slump detection is unchanged.
        if not armed:
            self.reset();return ()
        if self.last is not None and (now-self.last>.5 or now<self.last):
            self.chest.reset()
        self.last=now
        if chest is False:self.notified=False
        due=self.chest.update(now,chest is True)
        if due and not self.notified:
            self.notified=True;return ('CHEST',)
        return ()
