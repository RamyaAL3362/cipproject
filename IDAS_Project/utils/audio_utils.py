"""
audio_utils.py - Utility functions for audio signal processing.
"""

import numpy as np
from scipy.signal import butter, lfilter


def normalize_signal(signal, min_peak=0.01):
    """
    Normalize audio to [-1, 1].
    If peak is below min_peak the signal is silent — return zeros.
    This prevents background noise being amplified and breaking silence detection.
    """
    peak = np.max(np.abs(signal))
    if peak < min_peak:
        return np.zeros_like(signal)
    return signal / peak


def apply_preemphasis(signal, coeff=0.97):
    return np.append(signal[0], signal[1:] - coeff * signal[:-1])


def butter_bandpass_filter(signal, lowcut, highcut, sample_rate, order=4):
    nyq  = 0.5 * sample_rate
    b, a = butter(order, [lowcut / nyq, highcut / nyq], btype="band")
    return lfilter(b, a, signal)


def frame_signal(signal, frame_length, hop_length):
    num_frames = 1 + (len(signal) - frame_length) // hop_length
    frames = np.zeros((num_frames, frame_length), dtype=signal.dtype)
    for i in range(num_frames):
        frames[i] = signal[i * hop_length: i * hop_length + frame_length]
    return frames


def apply_hamming_window(frames):
    return frames * np.hamming(frames.shape[1])


def compute_rms_energy(signal):
    return float(np.sqrt(np.mean(signal ** 2)))


def is_silent(signal, threshold=0.01):
    return compute_rms_energy(signal) < threshold


def compute_zero_crossing_rate(signal):
    crossings = np.sum(np.abs(np.diff(np.sign(signal)))) / 2
    return float(crossings / len(signal))


def samples_to_seconds(num_samples, sample_rate):
    return num_samples / sample_rate


def seconds_to_samples(seconds, sample_rate):
    return int(seconds * sample_rate)