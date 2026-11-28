import unittest

import numpy as np

from audio_core import preemphasis


class AudioCoreTests(unittest.TestCase):
    def test_preemphasis(self):
        samples = np.array([1, 2, 3], dtype=np.float32)
        np.testing.assert_allclose(
            preemphasis(samples), [1, 1.03, 1.06], atol=1e-6
        )