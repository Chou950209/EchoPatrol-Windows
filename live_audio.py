"""Analysis of continuous playback. Device I/O and the UI live outside this module."""
from math import ceil, gcd, log10

import numpy as np
from scipy.signal import resample_poly

from audio_core import SR, WINDOW, preemphasis
from model_engine import spoof_score

HOP_SECONDS = 2


def level_db(samples):
    rms = np.sqrt(np.mean(np.square(samples, dtype=np.float64)))
    return max(-80.0, 20 * log10(max(float(rms), 1e-8)))


class PlaybackWindows:
    def __init__(self, rate):
        self.rate = rate
        self.length = ceil(WINDOW * rate / SR)
        self.hop = HOP_SECONDS * rate
        self.samples = np.empty(0, dtype=np.float32)

    def push(self, block):
        self.samples = np.concatenate((self.samples, block))
        while len(self.samples) >= self.length:
            window = self.samples[:self.length].copy()
            self.samples = self.samples[self.hop:]
            yield window


def model_audio(samples, rate):
    divisor = gcd(SR, rate)
    return np.asarray(resample_poly(samples, SR // divisor, rate // divisor)[:WINDOW],
                      dtype=np.float32)


def score_speech(samples, rate, session, vad_factory):
    audio = model_audio(samples, rate)
    if level_db(audio) < -55:
        return None
    # Each window is evaluated independently because adjacent windows overlap.
    vad = vad_factory(2)
    pcm = (np.clip(audio, -1, 1) * 32767).astype('<i2')
    frame = SR // 50
    frames = pcm[:len(pcm) // frame * frame].reshape(-1, frame)
    voiced = sum(vad.is_speech(row.tobytes(), SR) for row in frames)
    if voiced < .35 * len(frames):
        return None
    return spoof_score(session, preemphasis(audio).reshape(1, WINDOW))


class AlertRule:
    """Require adjacent high windows. Notify once per episode with a cooldown."""
    def __init__(self, threshold=.8, cooldown=20):
        self.threshold = threshold
        self.cooldown = cooldown
        self.previous = None
        self.high_count = 0
        self.notified = False
        self.last_alert = float('-inf')

    def update(self, sequence, score, now):
        if sequence == self.previous:
            return False
        if self.previous is None or sequence != self.previous + 1:
            self.high_count = 0
            self.notified = False
        self.previous = sequence
        if score is None or score < self.threshold:
            self.high_count = 0
            self.notified = False
            return False
        self.high_count += 1
        if self.high_count >= 2 and not self.notified and now - self.last_alert >= self.cooldown:
            self.last_alert = now
            self.notified = True
            return True
        return False
