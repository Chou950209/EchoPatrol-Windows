"""Waveform, spectrogram, and segment plots for the analysis page."""
from math import ceil

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator
import numpy as np
from scipy.signal import stft

from audio_core import SR


# Prefer Traditional Chinese labels on Windows, macOS, and Linux.
_FAMILIES = {font.name for font in font_manager.fontManager.ttflist}
_FONT = next((family for family in ('Microsoft JhengHei', 'PingFang TC',
             'Noto Sans CJK TC', 'Noto Sans CJK JP', 'Microsoft YaHei')
             if family in _FAMILIES), None)
_INK = '#334155'
_BLUE = '#24678c'


def _label(zh, en):
    return zh if _FONT else en


def _axes(size, ylabel, xlabel):
    fig, ax = plt.subplots(figsize=size)
    fig.subplots_adjust(left=.14 if size[0] < 8 else .08, bottom=.24, right=.97, top=.94)
    font = {'fontfamily': _FONT} if _FONT else {}
    ax.set_xlabel(xlabel, color=_INK, **font)
    ax.set_ylabel(ylabel, color=_INK, **font)
    ax.tick_params(colors=_INK, labelsize=9, length=3)
    ax.spines[['top', 'right']].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color('#a4b2bd')
    return fig, ax


def waveform_figure(x):
    fig, ax = _axes((6.4, 2.75), _label('振幅', 'Amplitude'), _label('時間（秒）', 'Time (s)'))
    # Keep both peaks in each time bin, even in long recordings.
    step = max(1, ceil(len(x) / 6000))
    starts = np.arange(0, len(x), step)
    if step == 1:
        ax.plot(starts / SR, x, color=_BLUE, linewidth=.85, marker='.' if len(x) == 1 else None)
    else:
        lows = np.minimum.reduceat(x, starts)
        highs = np.maximum.reduceat(x, starts)
        edges = np.append(starts, len(x)) / SR
        ax.fill_between(edges, np.append(lows, lows[-1]), np.append(highs, highs[-1]),
                        step='post', color=_BLUE, linewidth=.55)
    ax.axhline(0, color=_BLUE, linewidth=.45)
    ax.set_xlim(0, len(x) / SR)
    ax.grid(axis='y', alpha=.16)
    return fig


def spectrogram_figure(x):
    fig, ax = _axes((6.4, 2.75), _label('頻率（kHz）', 'Frequency (kHz)'), _label('時間（秒）', 'Time (s)'))
    # Pad very short recordings so the STFT window is valid.
    signal = np.pad(x, (0, max(0, 512 - len(x))))
    freqs, times, bins = stft(signal, fs=SR, nperseg=512, noverlap=384)
    db = 20 * np.log10(np.maximum(np.abs(bins), 1e-7))
    ax.pcolormesh(times, freqs / 1000, db, shading='auto', cmap='magma')
    ax.set(xlim=(0, len(x) / SR), ylim=(0, SR / 2000), yticks=[0, 2, 4, 6, 8])
    return fig


def scores_figure(segments, threshold):
    fig, ax = _axes((10, 2.8), _label('AI 分數', 'AI score'),
                    _label('片段開始時間（秒）', 'Segment start (s)'))
    starts = [s['start_seconds'] for s in segments]
    scores = [s['spoof_score'] for s in segments]
    ax.axhline(threshold, linestyle='--', linewidth=1.3, color='#637381')
    ax.scatter(starts, scores, color=_BLUE, edgecolors='white', linewidth=.75, s=55, zorder=3)
    # Leave space around extreme scores so markers at 0 and 1 remain visible.
    margin = max(.1, max(starts) * .025)
    ax.set(xlim=(-margin, max(starts) + margin), ylim=(-.045, 1.045),
           yticks=[0, .25, .5, .75, 1])
    if len(starts) == 1:
        ax.set_xticks(starts)
    else:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=8, min_n_ticks=2, prune=None))
        ax.set_xticks([t for t in ax.get_xticks() if 0 <= t <= max(starts)])
    ax.grid(axis='y', alpha=.16)
    return fig
