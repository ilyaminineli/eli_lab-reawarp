"""Dependency-light audio descriptors for the searchable Reawarp library."""

from __future__ import annotations

import hashlib
import json
import math
import wave
from dataclasses import asdict, dataclass
from importlib import metadata as package_metadata
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.samples.io import read_sample
from reawarp.transforms.analysis import detect_transients

@dataclass(frozen=True, slots=True)
class AudioAnalysisConfig:
    """Versioned, serialisable contract for every deterministic descriptor setting.

    The optional librosa stage is an annotation backend. NumPy descriptors remain
    authoritative and indexing continues when librosa is absent or fails.
    """

    schema_version: int = 1
    extractor_id: str = "reawarp.numpy"
    extractor_version: str = "2"
    analysis_sample_rate: int = 22_050
    spectral_frame_length: int = 2_048
    spectral_hop_length: int = 1_024
    spectral_max_frames: int = 512
    spectral_window: str = "numpy.hanning_symmetric"
    spectral_rolloff_fraction: float = 0.85
    spectral_epsilon: float = 1e-15
    transient_threshold: float = 0.20
    transient_min_interval_ms: float = 40.0
    rhythm_histogram_bins: int = 16
    rhythm_cycle_beats: int = 4
    tempo_min_bpm: float = 60.0
    tempo_max_bpm: float = 180.0
    non_finite_audio_policy: str = "replace_nan_and_infinities_with_zero"
    optional_librosa_enabled: bool = True
    librosa_min_frames: int = 2_048
    librosa_hpss_kernel_size: int = 31
    librosa_hpss_power: float = 2.0
    librosa_hpss_margin: float = 1.0
    librosa_onset_fft_size: int = 2_048
    librosa_onset_hop_length: int = 512
    librosa_onset_backtrack: bool = False
    optional_backend_failure_policy: str = "keep_numpy_descriptors"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def fingerprint(self) -> str:
        payload = json.dumps(
            self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


DEFAULT_ANALYSIS_CONFIG = AudioAnalysisConfig()
ANALYSIS_SAMPLE_RATE = DEFAULT_ANALYSIS_CONFIG.analysis_sample_rate
ANALYSIS_PROVENANCE_SCHEMA_VERSION = 1
SUPPORTED_AUDIO_SUFFIXES = {".wav", ".flac", ".aif", ".aiff", ".ogg"}


def analysis_provenance_for(
    source_sha256: str,
    analysis_backends: tuple[str, ...] | list[str] = ("numpy",),
) -> dict[str, Any]:
    """Build the exact cache identity and backend-version record for one analysis."""
    backend_versions: dict[str, str | None] = {}
    for backend in analysis_backends:
        if backend == "numpy":
            backend_versions[backend] = str(np.__version__)
        elif backend == "librosa_hpss_onset":
            try:
                backend_versions[backend] = package_metadata.version("librosa")
            except package_metadata.PackageNotFoundError:
                backend_versions[backend] = None
    return {
        "schema_version": ANALYSIS_PROVENANCE_SCHEMA_VERSION,
        "extractor": DEFAULT_ANALYSIS_CONFIG.extractor_id,
        "extractor_version": DEFAULT_ANALYSIS_CONFIG.extractor_version,
        "source_sha256": str(source_sha256).casefold(),
        "analysis_sample_rate": DEFAULT_ANALYSIS_CONFIG.analysis_sample_rate,
        "analysis_config": DEFAULT_ANALYSIS_CONFIG.to_dict(),
        "analysis_config_sha256": DEFAULT_ANALYSIS_CONFIG.fingerprint,
        "analysis_backends": list(analysis_backends),
        "backend_versions": backend_versions,
        "limitations": {
            "numpy_descriptors": "deterministic for a fixed config and NumPy/runtime contract",
            "librosa_descriptors": (
                "optional; absent or failed backend leaves these descriptors unset"
            ),
            "tempo": "heuristic onset-interval estimate clamped to configured BPM range",
            "similarity": "weighted descriptor proximity, not semantic similarity or artistic quality",
        },
    }


@dataclass(frozen=True, slots=True)
class AudioFeatures:
    """Compact timbral and rhythmic description of an audio asset."""

    analysis_sample_rate: int
    frames: int
    duration_seconds: float
    peak: float
    rms: float
    rms_dbfs: float
    crest_factor_db: float
    zero_crossing_rate: float
    spectral_centroid_hz: float
    spectral_rolloff85_hz: float
    spectral_flatness: float
    onset_count: int
    onset_density_per_second: float
    onset_interval_cv: float
    tempo_bpm: float | None
    rhythm_histogram: tuple[float, ...]
    harmonic_rms: float | None = None
    percussive_rms: float | None = None
    librosa_onset_density: float | None = None
    analysis_backends: tuple[str, ...] = ("numpy",)

    def to_dict(self) -> dict[str, Any]:
        return _finite_json_value(asdict(self))


def _finite_optional(value: Any) -> float | None:
    """Return a finite JSON-safe float, or None for undefined analysis output."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _finite_json_value(value: Any) -> Any:
    """Recursively replace non-finite numeric values before persistence/export."""
    if isinstance(value, dict):
        return {str(key): _finite_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite_json_value(item) for item in value]
    if isinstance(value, (float, np.floating)):
        return _finite_optional(value)
    if isinstance(value, (int, np.integer)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def source_audio_info(path: str | Path) -> tuple[int, int]:
    """Return original sample rate and channel count without decoding the file."""
    source = Path(path)
    try:
        import soundfile as sf
    except ImportError:
        if source.suffix.lower() != ".wav":
            raise ValueError(
                "non-WAV library indexing requires the optional soundfile package"
            )
        with wave.open(str(source), "rb") as wav:
            return int(wav.getframerate()), int(wav.getnchannels())
    info = sf.info(str(source))
    return int(info.samplerate), int(info.channels)


def _spectral_descriptors(
    audio: np.ndarray,
    sample_rate: int,
    config: AudioAnalysisConfig = DEFAULT_ANALYSIS_CONFIG,
) -> tuple[float, float, float]:
    frame_length = config.spectral_frame_length
    hop_length = config.spectral_hop_length
    if audio.size <= frame_length:
        starts = [0]
    else:
        starts_array = np.arange(0, audio.size - frame_length + 1, hop_length)
        if starts_array.size > config.spectral_max_frames:
            selected = np.linspace(
                0, starts_array.size - 1, config.spectral_max_frames
            ).round().astype(int)
            starts_array = starts_array[np.unique(selected)]
        starts = starts_array.tolist()

    window = np.hanning(frame_length).astype(np.float64)
    frames = np.zeros((len(starts), frame_length), dtype=np.float64)
    for index, start in enumerate(starts):
        chunk = audio[start: start + frame_length]
        frames[index, : len(chunk)] = chunk
    power = np.abs(np.fft.rfft(frames * window[None, :], axis=1)) ** 2
    frequencies = np.fft.rfftfreq(frame_length, 1.0 / float(sample_rate))
    totals = np.sum(power, axis=1) + config.spectral_epsilon

    centroid = np.sum(power * frequencies[None, :], axis=1) / totals
    cumulative = np.cumsum(power, axis=1)
    rolloff_indices = np.argmax(
        cumulative >= (totals[:, None] * config.spectral_rolloff_fraction), axis=1
    )
    rolloff = frequencies[rolloff_indices]

    positive_power = np.maximum(power[:, 1:], config.spectral_epsilon)
    flatness = np.exp(np.mean(np.log(positive_power), axis=1)) / (
        np.mean(positive_power, axis=1) + config.spectral_epsilon
    )
    return (
        float(np.mean(centroid)),
        float(np.mean(rolloff)),
        float(np.clip(np.mean(flatness), 0.0, 1.0)),
    )


def _rhythm_descriptors(
    onsets: list[int],
    sample_rate: int,
    duration_seconds: float,
    config: AudioAnalysisConfig = DEFAULT_ANALYSIS_CONFIG,
) -> tuple[float, float, float | None, tuple[float, ...]]:
    if len(onsets) >= 2:
        intervals = np.diff(np.asarray(
            onsets, dtype=np.float64)) / float(sample_rate)
        median_interval = float(np.median(intervals))
        interval_cv = float(np.std(intervals) / (np.mean(intervals) + 1e-12))
        tempo = 60.0 / max(median_interval, 1e-9)
        while tempo < config.tempo_min_bpm:
            tempo *= 2.0
        while tempo > config.tempo_max_bpm:
            tempo /= 2.0
        tempo_bpm: float | None = float(tempo) if (
            config.tempo_min_bpm <= tempo <= config.tempo_max_bpm
        ) else None
    else:
        interval_cv = 0.0
        tempo_bpm = None

    histogram = np.zeros(config.rhythm_histogram_bins, dtype=np.float64)
    if onsets:
        if tempo_bpm is not None:
            cycle_seconds = (60.0 * config.rhythm_cycle_beats) / tempo_bpm
        else:
            cycle_seconds = max(duration_seconds, 1e-9)
        onset_seconds = np.asarray(
            onsets, dtype=np.float64) / float(sample_rate)
        phase = np.mod(onset_seconds, cycle_seconds) / cycle_seconds
        bins = np.minimum(
            config.rhythm_histogram_bins - 1,
            np.floor(phase * config.rhythm_histogram_bins).astype(int),
        )
        np.add.at(histogram, bins, 1.0)
        histogram /= max(1.0, float(np.sum(histogram)))

    density = float(len(onsets) / max(duration_seconds, 1e-9))
    return density, interval_cv, tempo_bpm, tuple(float(value) for value in histogram)


def analyze_audio_file(
    path: str | Path,
    config: AudioAnalysisConfig = DEFAULT_ANALYSIS_CONFIG,
) -> tuple[dict[str, int], AudioFeatures]:
    """Load and analyse one file under an explicit, versioned config contract."""
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    source_rate, channels = source_audio_info(source)
    audio = read_sample(source, config.analysis_sample_rate)
    if audio.size == 0:
        raise ValueError(f"audio asset is empty: {source}")
    audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    frames = int(audio.size)
    duration = frames / float(config.analysis_sample_rate)
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    rms_dbfs = float(20.0 * math.log10(max(rms, 1e-12)))
    crest_db = float(20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12)))
    zero_crossing = (
        float(np.mean(np.not_equal(audio[1:] < 0.0, audio[:-1] < 0.0)))
        if frames > 1
        else 0.0
    )
    centroid, rolloff, flatness = _spectral_descriptors(
        audio, config.analysis_sample_rate, config
    )
    onsets = detect_transients(
        audio,
        config.analysis_sample_rate,
        threshold=config.transient_threshold,
        min_interval_ms=config.transient_min_interval_ms,
    )
    density, interval_cv, tempo, histogram = _rhythm_descriptors(
        onsets, config.analysis_sample_rate, duration, config
    )
    harmonic_rms: float | None = None
    percussive_rms: float | None = None
    librosa_onset_density: float | None = None
    analysis_backends = ["numpy"]
    # Librosa's default 2048-point STFT pads short one-shots and emits a
    # warning for every tiny asset. HPSS/onset estimates are not meaningful
    # below one analysis window, so leave these optional descriptors unset.
    # The NumPy descriptors above remain available for every non-empty file.
    if config.optional_librosa_enabled and frames >= config.librosa_min_frames:
        try:
            import librosa

            harmonic, percussive = librosa.effects.hpss(
                audio,
                kernel_size=config.librosa_hpss_kernel_size,
                power=config.librosa_hpss_power,
                margin=config.librosa_hpss_margin,
            )
            harmonic_rms = _finite_optional(
                np.sqrt(np.mean(np.square(harmonic, dtype=np.float64)))
            )
            percussive_rms = _finite_optional(
                np.sqrt(np.mean(np.square(percussive, dtype=np.float64)))
            )
            onset_envelope = librosa.onset.onset_strength(
                y=audio,
                sr=config.analysis_sample_rate,
                n_fft=config.librosa_onset_fft_size,
                hop_length=config.librosa_onset_hop_length,
            )
            onset_frames = librosa.onset.onset_detect(
                onset_envelope=onset_envelope,
                sr=config.analysis_sample_rate,
                hop_length=config.librosa_onset_hop_length,
                backtrack=config.librosa_onset_backtrack,
            )
            librosa_onset_density = _finite_optional(
                len(onset_frames) / max(duration, 1e-9)
            )
            analysis_backends.append("librosa_hpss_onset")
        except Exception:
            # Analysis must remain available on NumPy-only installs and when
            # the optional librosa backend cannot initialise on a target.
            pass
    info = {
        "source_sample_rate": int(source_rate),
        "channels": int(channels),
        "analysis_sample_rate": config.analysis_sample_rate,
        "frames": frames,
    }
    features = AudioFeatures(
        analysis_sample_rate=config.analysis_sample_rate,
        frames=frames,
        duration_seconds=float(duration),
        peak=peak,
        rms=rms,
        rms_dbfs=rms_dbfs,
        crest_factor_db=crest_db,
        zero_crossing_rate=zero_crossing,
        spectral_centroid_hz=centroid,
        spectral_rolloff85_hz=rolloff,
        spectral_flatness=flatness,
        onset_count=len(onsets),
        onset_density_per_second=density,
        onset_interval_cv=interval_cv,
        tempo_bpm=tempo,
        rhythm_histogram=histogram,
        harmonic_rms=harmonic_rms,
        percussive_rms=percussive_rms,
        librosa_onset_density=librosa_onset_density,
        analysis_backends=tuple(analysis_backends),
    )
    return info, features
