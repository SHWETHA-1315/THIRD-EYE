"""Experimental local haze cue, not a trained or certified smoke detector.

Sample a small driver-area image at 5 Hz. Look for persistent, localized,
translucent gray/white brightening with reduced background contrast. Suppress
global lighting changes and large pose/camera changes. No frame leaves device.
"""
import numpy as np


class SmokeVisual:
    def __init__(self, full_frame=False):
        self.full_frame=full_frame
        self.reset()

    def reset(self):
        self.base = None
        self.last = None
        self.center = None
        self.warm = 0
        self.hits = 0
        self.clear = 0
        self.result = None

    @staticmethod
    def tiles(array):
        return array.reshape(9, 8, 12, 8).transpose(0, 2, 1, 3).reshape(9, 12, 64)

    def update(self, seconds, frame, landmarks):
        if (not landmarks and not self.full_frame) or frame is None or frame.ndim != 3:
            self.reset()
            return None
        if self.last is not None and seconds - self.last < .19:
            return self.result
        if self.last is not None and seconds - self.last > 1:
            self.reset()
        self.last = seconds
        pts = np.asarray([(0.05,.05),(.95,.95)] if self.full_frame else [(p.x, p.y) for p in landmarks], dtype=np.float32)
        if not np.isfinite(pts).all():
            self.reset()
            return None
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        size = hi - lo
        center = (hi + lo) / 2
        if min(size) < .045 or max(size) > .95:
            self.reset()
            return None
        ys = np.linspace(0, frame.shape[0]-1, 72).astype(int)
        xs = np.linspace(0, frame.shape[1]-1, 96).astype(int)
        img = frame[ys[:, None], xs[None, :], :3].astype(np.float32)
        gray = img.mean(axis=2)
        if not 25 <= gray.mean() <= 235:
            self.reset()
            return None
        shifted = self.center is not None and np.linalg.norm(center-self.center) > .075
        self.center = center
        if self.base is None or shifted:
            self.base = img
            self.warm = self.hits = self.clear = 0
            self.result = None
            return None

        # Accumulate the reference during the first second after a stable face.
        if self.warm < 5:
            self.base = .8*self.base + .2*img
            self.warm += 1
            self.result = None
            return None

        base_gray = self.base.mean(axis=2)
        delta = gray - base_gray
        if (abs(float(delta.mean())) > 22 or
                np.mean(delta > 8) > .65 or np.mean(np.abs(delta) > 35) > .45):
            self.base = img
            self.warm = self.hits = self.clear = 0
            self.result = None
            return None
        gy, gx = np.meshgrid((np.arange(9)+.5)/9, (np.arange(12)+.5)/12, indexing='ij')
        roi = ((gx >= lo[0]-.8*size[0]) & (gx <= hi[0]+.8*size[0]) &
               (gy >= lo[1]-.55*size[1]) & (gy <= hi[1]+.9*size[1]))
        a, b = self.tiles(base_gray), self.tiles(gray)
        lift = (b-a).mean(axis=-1)
        sa, sb = a.std(axis=-1), b.std(axis=-1)
        correlation = ((a-a.mean(axis=-1,keepdims=True)) *
                       (b-b.mean(axis=-1,keepdims=True))).mean(axis=-1) / (sa*sb+1e-5)
        chroma = self.tiles(np.ptp(img,axis=2)).mean(axis=-1)
        base_chroma = self.tiles(np.ptp(self.base,axis=2)).mean(axis=-1)
        candidate = (roi & (lift > 7) & (lift < 85) & (sa >= 5) &
                     (sb < .91*sa) & (correlation > .72) &
                     ((chroma < 32) | (chroma < .75*base_chroma)))
        count = int(candidate.sum())
        # Require at least two affected neighbouring tiles, but not the whole ROI.
        adjacent = (np.any(candidate[:,1:] & candidate[:,:-1]) or
                    np.any(candidate[1:,:] & candidate[:-1,:]))
        possible = count >= 2 and adjacent and count <= max(2, .85*roi.sum())
        if possible:
            self.hits += 1
            self.clear = 0
            if self.hits >= 3:
                self.result = True
            elif self.result is None:
                self.result = False
        else:
            self.hits = 0
            self.clear += 1
            if self.clear >= 5 or self.result is None:
                self.result = False
        # Do not learn the candidate plume into the clean background.
        mask = np.repeat(np.repeat(candidate, 8, axis=0), 8, axis=1)
        self.base[~mask] = .94*self.base[~mask] + .06*img[~mask]
        return self.result
