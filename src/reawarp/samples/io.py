"""Audio sample reader with optional SoundFile and SciPy support."""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np


def _read_pcm_wave(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wav:
        channels = wav.getnchannels()
        sample_width = wav.getsampwidth()
        sample_rate = wav.getframerate()
        frame_count = wav.getnframes()
        compression = wav.getcomptype()
        raw = wav.readframes(frame_count)
    if compression != "NONE":
        raise ValueError(
            f"unsupported WAV compression in {path}: {compression}")
    if channels < 1:
        raise ValueError(f"WAV has no channels: {path}")

    if sample_width == 1:
        values = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
        values = (values - 128.0) / 128.0
    elif sample_width == 2:
        values = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sample_width == 3:
        packed = np.frombuffer(raw, dtype=np.uint8)
        if packed.size % 3:
            raise ValueError(f"malformed 24-bit PCM data in {path}")
        packed = packed.reshape(-1, 3).astype(np.int32)
        integers = packed[:, 0] | (packed[:, 1] << 8) | (packed[:, 2] << 16)
        integers = np.where(integers & 0x800000,
                            integers - 0x1000000, integers)
        values = integers.astype(np.float32) / 8388608.0
    elif sample_width == 4:
        values = np.frombuffer(raw, dtype="<i4").astype(
            np.float32) / 2147483648.0
    else:
        raise ValueError(
            f"unsupported PCM bit depth ({sample_width * 8}) in {path}")

    if values.size % channels:
        raise ValueError(f"malformed channel data in {path}")
    audio = values.reshape(-1, channels).mean(axis=1)
    return np.asarray(audio, dtype=np.float32), sample_rate


def sample_io_backend_identity(
    source_sample_rate: int,
    target_sample_rate: int,
) -> dict[str, object]:
    """Describe the decoder and resampler implementation selected by this runtime."""
    try:
        import soundfile as sf

        decoder = "soundfile"
        decoder_version = str(sf.__version__)
    except ImportError:
        decoder = "wave_pcm"
        decoder_version = None

    if int(source_sample_rate) == int(target_sample_rate):
        resampler = "none"
        resampler_version = None
    else:
        try:
            import scipy

            resampler = "scipy.signal.resample_poly"
            resampler_version = str(scipy.__version__)
        except ImportError:
            resampler = "numpy.interp"
            resampler_version = str(np.__version__)

    return {
        "decoder": decoder,
        "decoder_version": decoder_version,
        "resampler": resampler,
        "resampler_version": resampler_version,
        "source_sample_rate": int(source_sample_rate),
        "target_sample_rate": int(target_sample_rate),
        "channel_mix": "arithmetic_mean_across_channels",
        "decode_dtype": "float32",
        "non_finite_policy": "replace_nan_and_infinities_with_zero",
        "clip_policy": "clip_to_minus1_plus1",
        "target_length_policy": "round_source_frames_times_rate_ratio_minimum_one",
        "scipy_resample_window": ["kaiser", 5.0],
        "scipy_resample_padtype": "constant",
        "scipy_edge_policy": "trim_or_right_zero_pad_to_target_length",
        "numpy_interpolation_policy": "linear_between_endpoint_aligned_linspace_positions",
    }


def read_sample_with_info(
    path: str | Path,
    target_sample_rate: int,
) -> tuple[np.ndarray, dict[str, object]]:
    """Read mono float32 audio and return the exact decoder/resampler provenance."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"sample not found: {source}")
    if target_sample_rate <= 0:
        raise ValueError("target_sample_rate must be positive")

    try:
        import soundfile as sf

        audio, source_rate = sf.read(
            str(source), dtype="float32", always_2d=True
        )
        audio = audio.mean(axis=1)
        decoder = "soundfile"
        decoder_version: str | None = str(sf.__version__)
    except ImportError:
        if source.suffix.lower() != ".wav":
            raise ValueError(
                "non-WAV sample import requires the optional soundfile package"
            )
        audio, source_rate = _read_pcm_wave(source)
        decoder = "wave_pcm"
        decoder_version = None

    if audio.size == 0:
        raise ValueError(f"sample is empty: {source}")
    if not np.all(np.isfinite(audio)):
        audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0)
    audio = np.clip(audio, -1.0, 1.0).astype(np.float32, copy=False)

    resampler = "none"
    resampler_version: str | None = None
    resample_window: object = None
    resample_padtype: str | None = None
    if source_rate != target_sample_rate:
        new_length = max(
            1, int(round(len(audio) * target_sample_rate / source_rate))
        )
        try:
            import scipy
            from scipy.signal import resample_poly

            divisor = math.gcd(int(source_rate), int(target_sample_rate))
            up = int(target_sample_rate) // divisor
            down = int(source_rate) // divisor
            resampled = resample_poly(
                audio,
                up,
                down,
                window=("kaiser", 5.0),
                padtype="constant",
            ).astype(np.float32, copy=False)
            resampler = "scipy.signal.resample_poly"
            resampler_version = str(scipy.__version__)
            resample_window = ["kaiser", 5.0]
            resample_padtype = "constant"
            if len(resampled) >= new_length:
                audio = resampled[:new_length]
            else:
                audio = np.pad(
                    resampled, (0, new_length - len(resampled))
                ).astype(np.float32)
        except ImportError:
            old_positions = np.arange(len(audio), dtype=np.float64)
            new_positions = np.linspace(
                0.0, max(0.0, len(audio) - 1.0), new_length
            )
            audio = np.interp(
                new_positions, old_positions, audio
            ).astype(np.float32)
            resampler = "numpy.interp"
            resampler_version = str(np.__version__)

    io_info: dict[str, object] = {
        "decoder": decoder,
        "decoder_version": decoder_version,
        "resampler": resampler,
        "resampler_version": resampler_version,
        "source_sample_rate": int(source_rate),
        "target_sample_rate": int(target_sample_rate),
        "source_frames": int(len(audio)) if resampler == "none" else None,
        "channel_mix": "arithmetic_mean_across_channels",
        "decode_dtype": "float32",
        "non_finite_policy": "replace_nan_and_infinities_with_zero",
        "clip_policy": "clip_to_minus1_plus1",
        "target_length_policy": "round_source_frames_times_rate_ratio_minimum_one",
        "resample_window": resample_window,
        "resample_padtype": resample_padtype,
        "edge_policy": (
            "trim_or_right_zero_pad_to_target_length"
            if resampler == "scipy.signal.resample_poly"
            else None
        ),
        "numpy_interpolation_policy": (
            "linear_between_endpoint_aligned_linspace_positions"
            if resampler == "numpy.interp"
            else None
        ),
        "output_frames": int(len(audio)),
    }
    return np.asarray(audio, dtype=np.float32), io_info


def read_sample(path: str | Path, target_sample_rate: int) -> np.ndarray:
    """Read audio as mono float32 and linearly/polyphase-resample to target rate."""
    audio, _ = read_sample_with_info(path, target_sample_rate)
    return audio

