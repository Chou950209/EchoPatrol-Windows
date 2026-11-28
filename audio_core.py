"""FFmpeg decoding and window-based audio handling."""
import hashlib
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np

SR = 16000
WINDOW = 64600
ALLOWED = {'.wav', '.mp3', '.m4a', '.flac', '.ogg', '.mp4', '.mov', '.webm', '.aac'}
MAX_BYTES = 40 * 1024 * 1024
MAX_SECONDS = 120


def decode_bytes(contents: bytes, filename: str) -> np.ndarray:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise ValueError('不支援的檔案格式。')
    if not contents or len(contents) > MAX_BYTES:
        raise ValueError('檔案必須介於 1 byte 到 40 MB 之間。')
    with tempfile.TemporaryDirectory(prefix='voice_v2_') as tmp:
        file = Path(tmp) / ('upload' + suffix)
        file.write_bytes(contents)
        args = ['ffmpeg', '-hide_banner', '-v', 'error', '-nostdin', '-i', str(file),
                '-map', '0:a:0', '-vn', '-t', str(MAX_SECONDS), '-ac', '1', '-ar', str(SR),
                '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1']
        try:
            proc = subprocess.run(args, capture_output=True, timeout=100, check=False)
        except FileNotFoundError as exc:
            raise RuntimeError('找不到 FFmpeg，請先安裝並加入 PATH。') from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('解碼逾時。請使用較短的音訊。') from exc
        if proc.returncode != 0:
            raise ValueError('音訊解碼失敗：' + proc.stderr.decode('utf8', 'replace')[-350:])
        arr = np.frombuffer(proc.stdout, dtype='<f4').copy()
    if not arr.size or not np.isfinite(arr).all():
        raise ValueError('音檔沒有有效音訊。')
    return arr


def preemphasis(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if samples.size == 0:
        raise ValueError('音訊為空。')
    out = np.empty_like(samples)
    out[0] = samples[0]
    out[1:] = samples[1:] - np.float32(0.97) * samples[:-1]
    return out


def windows(samples: np.ndarray, hop_seconds: float = 3.0, max_windows: int = 24):
    """Apply full-waveform pre-emphasis, then return (start_seconds, float32[1,64600])."""
    p = preemphasis(samples)
    hop = int(SR * hop_seconds)
    if hop <= 0:
        raise ValueError('hop_seconds 必須大於 0。')
    starts = list(range(0, max(1, p.size - WINDOW + 1), hop))
    if p.size > WINDOW and starts[-1] + WINDOW < p.size:
        starts.append(max(0, p.size - WINDOW))
    # Cover long recordings evenly if the requested segment count is limited.
    if len(starts) > max_windows:
        idxs = np.unique(np.linspace(0, len(starts) - 1, max_windows, dtype=int))
        starts = [starts[i] for i in idxs]
    for start in starts:
        segment = p[start:start + WINDOW]
        if segment.size < WINDOW:
            segment = np.resize(segment, WINDOW)  # repeat, not zero padding
        yield round(start / SR, 3), np.ascontiguousarray(segment[None, :], dtype=np.float32)


def audio_stats(samples: np.ndarray) -> dict:
    samples = np.asarray(samples, dtype=np.float32)
    rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    peak = float(np.max(np.abs(samples)))
    return {'duration_seconds': round(len(samples) / SR, 3), 'rms': round(rms, 6),
            'peak': round(peak, 6), 'possible_clipping_percent': round(float((np.abs(samples) >= .999).mean() * 100), 3),
            'near_silence': bool(rms < .00001)}


def add_noise(samples: np.ndarray, snr_db: float, seed: int = 7) -> np.ndarray:
    x = np.asarray(samples, dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 1.0, x.size).astype(np.float32)
    rms = float(np.sqrt(np.mean(x.astype(np.float64)**2)))
    noise_rms = float(np.sqrt(np.mean(noise.astype(np.float64)**2)))
    if rms < 1e-8 or noise_rms == 0:
        return x.copy()
    return x + noise * np.float32(rms / (10**(snr_db / 20) * noise_rms))


def mp3_roundtrip(samples: np.ndarray, bitrate: str = '64k') -> np.ndarray:
    """Measure MP3 codec effects using FFmpeg installed independently."""
    x = np.asarray(samples, dtype='<f4')
    with tempfile.TemporaryDirectory(prefix='voice_codec_') as tmp:
        path = Path(tmp) / 'test.mp3'
        enc = subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-nostdin', '-y',
                              '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', 'pipe:0',
                              '-codec:a', 'libmp3lame', '-b:a', bitrate, str(path)],
                             input=x.tobytes(), capture_output=True, timeout=90)
        if enc.returncode:
            raise RuntimeError('MP3 編碼失敗；請確認 FFmpeg 支援 libmp3lame。')
        dec = subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-nostdin', '-i', str(path),
                              '-ac', '1', '-ar', str(SR), '-f', 'f32le', 'pipe:1'],
                             capture_output=True, timeout=90)
        if dec.returncode:
            raise RuntimeError('MP3 解碼失敗。')
        y = np.frombuffer(dec.stdout, dtype='<f4').copy()
    if not y.size:
        raise RuntimeError('壓縮測試沒有音訊輸出。')
    return y


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
