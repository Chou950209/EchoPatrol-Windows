import unittest
from queue import Queue
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from audio_core import SR, WINDOW
from live_audio import AlertRule, PlaybackWindows, model_audio, score_speech
from live_monitor import monitor, put_latest


class FakeVad:
    def __init__(self, mode):
        assert mode == 2

    def is_speech(self, pcm, rate):
        assert len(pcm) == 640 and rate == 16000
        return True


class HighSession:
    def run(self, names, feed):
        assert names == ['logits'] and feed['wav'].shape == (1, WINDOW)
        assert feed['wav'].dtype == np.float32
        return [np.array([[3., 0.]])]


class Tests(unittest.TestCase):
    def test_windows_for_device_rates_and_odd_blocks(self):
        for rate in (44100, 48000, 96000, 16000, 8000):
            source = np.arange(9 * rate, dtype=np.float32)
            windows = PlaybackWindows(rate)
            result = [w for offset in range(0, len(source), 1234)
                      for w in windows.push(source[offset:offset + 1234])]
            self.assertEqual(len(result), 3)
            for i, w in enumerate(result):
                self.assertEqual(w[0], i * 2 * rate)
                self.assertEqual(len(model_audio(w, rate)), WINDOW)

    def test_silence_and_non_speech_skip_model(self):
        self.assertIsNone(score_speech(np.zeros(WINDOW), SR, None, None))
        nonvoice = lambda mode: SimpleNamespace(is_speech=lambda frame, rate: False)
        self.assertIsNone(score_speech(np.ones(WINDOW) * .1, SR, None, nonvoice))

    def test_model_contract(self):
        self.assertGreater(score_speech(np.ones(WINDOW) * .1, SR, HighSession(), FakeVad), .9)

    def test_consecutive_alert_cooldown_and_discontinuity(self):
        rule = AlertRule(.8, 20)
        scores = [(1,.9,0),(1,.9,0),(3,.9,2),(4,.8,4),(5,.9,8),
                  (6,None,15),(7,.9,17),(8,.9,19),(9,.9,25),(10,.2,26)]
        self.assertEqual([rule.update(*s) for s in scores],
                         [False,False,False,True,False,False,False,False,True,False])

    def test_latest_only_queue(self):
        q = Queue(maxsize=1)
        put_latest(q, 1)
        put_latest(q, 2)
        self.assertEqual(q.get_nowait(), 2)

    def test_monitor_capture_to_alert_and_stop(self):
        # Fake only the hardware, VAD and model. Exercise the capture callback,
        # stereo mix, windowing, inference thread, notification and shutdown.
        callbacks = Queue()
        released = Event()
        closed = Event()
        device = dict(index=7, name='Headphones', isLoopbackDevice=True,
                      defaultSampleRate=48000, maxInputChannels=2)

        class Api:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                released.set()

            def get_device_info_by_index(self, index):
                return device

            def open(self, **args):
                callbacks.put(args['stream_callback'])
                return SimpleNamespace(close=closed.set, is_active=lambda: True)

        packages = {'pyaudiowpatch': SimpleNamespace(PyAudio=Api, paFloat32=1, paContinue=0, paComplete=1),
                    'webrtcvad': SimpleNamespace(Vad=FakeVad)}
        stop = Event()
        events = Queue()
        stereo = np.tile([.1, .2], 4800).astype('<f4').tobytes()
        with patch.dict('sys.modules', packages), patch('live_monitor.cached_model', return_value=HighSession()):
            runner = Thread(target=monitor, args=(device, .8, events, stop), daemon=True)
            runner.start()
            try:
                callback = callbacks.get(timeout=3)
                alerts = []
                for i in range(61):
                    callback(stereo, 4800, {}, 0)
                    while True:
                        kind, value = events.get(timeout=3)
                        self.assertNotEqual(kind, 'error', value)
                        if kind == 'level':
                            break
                    if i in (40, 60):
                        kind, value = events.get(timeout=3)
                        self.assertEqual(kind, 'result', value)
                        alerts.append(value[-1])
                self.assertEqual(alerts, [False, True])
            finally:
                stop.set()
                runner.join(timeout=3)
            self.assertTrue(closed.is_set() and released.is_set())
            self.assertFalse(runner.is_alive())

if __name__ == '__main__':
    unittest.main()
