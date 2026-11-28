"""Long-audio aggregation, with explicitly non-calibrated scores."""
import numpy as np
from audio_core import audio_stats, windows
from model_engine import spoof_score


def analyze(session, samples, threshold=.5, max_windows=24):
    stats = audio_stats(samples)
    if stats['near_silence']:
        raise ValueError('音訊接近靜音，無法可靠辨識。')
    segments = []
    for start, data in windows(samples, max_windows=max_windows):
        s = spoof_score(session, data)
        segments.append({'start_seconds': start, 'end_seconds': round(min(start + 4.0375, stats['duration_seconds']), 3),
                         'spoof_score': round(s, 6), 'flagged': s >= threshold})
    scores = np.array([a['spoof_score'] for a in segments])
    # Summary is a research-use mean, not a calibrated probability.
    mean = float(np.mean(scores))
    return {'summary': {'mean_spoof_score': round(mean, 6), 'max_spoof_score': round(float(scores.max()), 6),
                        'decision': '偏向 AI 合成' if mean >= threshold else '未達 AI 合成閾值',
                        'threshold': float(threshold), 'segments_analyzed': len(segments)},
            'stats': stats, 'segments': segments}
