"""Windows WASAPI playback capture with bounded queues and cancellable monitoring."""
from functools import lru_cache
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import monotonic

import numpy as np

from live_audio import AlertRule, PlaybackWindows, level_db, score_speech
from model_engine import load_session

cached_model = lru_cache(maxsize=1)(load_session)


def playback_devices():
    import pyaudiowpatch as pa
    with pa.PyAudio() as audio:
        devices = list(audio.get_loopback_device_info_generator())
        try:
            default = audio.get_default_wasapi_loopback()['index']
        except (OSError, LookupError, RuntimeError):
            default = None
    return sorted(devices, key=lambda d: d['index'] != default)


def put_latest(q, item):
    # Single producer. The consumer can race with removal of the older item.
    try:
        q.put_nowait(item)
    except Full:
        try:
            q.get_nowait()
        except Empty:
            pass
        q.put_nowait(item)


def monitor(device, threshold, events, stop):
    def emit(kind, value):
        events.put((kind, value))
    try:
        import pyaudiowpatch as pa
        import webrtcvad
        emit('state', '正在載入模型，首次使用需要連網下載…')
        session = cached_model()
        if stop.is_set():
            return
        with pa.PyAudio() as api:
            current = api.get_device_info_by_index(device['index'])
            if not current.get('isLoopbackDevice') or current['name'] != device['name']:
                raise RuntimeError('播放裝置已變更，請重新整理裝置。')
            rate = int(current['defaultSampleRate'])
            channels = int(current['maxInputChannels'])
            blocks = Queue(maxsize=12)
            jobs = Queue(maxsize=1)
            block_id = 0
            epoch = 0
            def on_audio(data, frames, timing, flags):
                nonlocal block_id
                block_id += 1
                put_latest(blocks, (block_id, monotonic(), bool(flags), data))
                return None, pa.paComplete if stop.is_set() else pa.paContinue

            def infer():
                rule = AlertRule(threshold)
                try:
                    while not stop.is_set():
                        try:
                            generation, sequence, stamp, window = jobs.get(timeout=.2)
                        except Empty:
                            continue
                        score = score_speech(window, rate, session, webrtcvad.Vad)
                        if generation != epoch or stop.is_set():
                            continue
                        now = monotonic()
                        if now - stamp > 8:
                            score = None
                        alert = rule.update(sequence, score, now)
                        emit('result', (generation, stamp, score, rule.high_count, alert))
                except Exception as exc:
                    emit('error', str(exc))
                    stop.set()

            stream = api.open(format=pa.paFloat32, channels=channels, rate=rate,
                              input=True, input_device_index=current['index'],
                              frames_per_buffer=max(1, rate // 10), stream_callback=on_audio)
            worker = Thread(target=infer, daemon=True)
            worker.start()
            try:
                windows = PlaybackWindows(rate)
                last_id, last_time, sequence = 0, None, 0
                emit('state', '等待播放聲音')
                while not stop.is_set():
                    try:
                        number, stamp, overflow, data = blocks.get(timeout=.25)
                    except Empty:
                        if not stream.is_active() and not stop.is_set():
                            raise RuntimeError('音訊串流已中斷。請確認耳機或喇叭仍連接，再重新整理裝置。')
                        if last_time is not None and monotonic() - last_time > .75:
                            epoch += 1
                            sequence += 1
                            windows = PlaybackWindows(rate)
                            emit('reset', (epoch, '等待播放聲音'))
                            last_time = None
                        continue
                    if overflow or number != last_id + 1 or (last_time and stamp - last_time > .75):
                        epoch += 1
                        sequence += 1
                        windows = PlaybackWindows(rate)
                        emit('reset', (epoch, '音訊中斷，重新累積片段'))
                    last_id, last_time = number, stamp
                    if not data:
                        continue
                    mono = np.frombuffer(data, dtype='<f4').reshape(-1, channels).mean(axis=1)
                    emit('level', level_db(mono))
                    for window in windows.push(mono):
                        sequence += 1
                        put_latest(jobs, (epoch, sequence, stamp, window))
            finally:
                stop.set()
                try:
                    stream.close()
                finally:
                    worker.join()
    except Exception as exc:
        emit('error', str(exc))
    finally:
        stop.set()
        emit('done', None)
