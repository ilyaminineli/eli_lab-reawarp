"""Dependency-light audio descriptors for the searchable Reawarp library."""

from __future__ import annotations

import hashlib
import json
import math
import wave
from dataclasses import asdict, dataclass, field
from importlib import metadata as package_metadata
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.samples.io import (
    read_sample_with_info,
    sample_io_backend_identity,
)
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
    audio_reader_preference: str = "soundfile_then_wave_pcm"
    audio_decode_dtype: str = "float32"
    audio_channel_mix: str = "arithmetic_mean_across_channels"
    audio_non_finite_policy: str = "replace_nan_and_infinities_with_zero"
    audio_clip_policy: str = "clip_to_minus1_plus1"
    audio_resampler_preference: str = "scipy_polyphase_then_numpy_linear"
    audio_target_length_policy: str = "round_source_frames_times_rate_ratio_minimum_one"
    scipy_resample_window: str = "kaiser_5"
    scipy_resample_padtype: str = "constant"
    scipy_edge_policy: str = "trim_or_right_zero_pad_to_target_length"
    numpy_interpolation_policy: str = "linear_between_endpoint_aligned_linspace_positions"
    spectral_frame_length: int = 2_048
    spectral_hop_length: int = 1_024
    spectral_max_frames: int = 512
    spectral_window: str = "numpy.hanning_symmetric"
    spectral_transform: str = "numpy.fft.rfft"
    spectral_power_exponent: float = 2.0
    spectral_rolloff_fraction: float = 0.85
    spectral_epsilon: float = 1e-15
    spectral_short_clip_policy: str = "zero_pad_to_frame_length"
    spectral_frame_selection: str = "evenly_spaced_inclusive_max_frames"
    spectral_flatness_excludes_dc: bool = True
    energy_accumulation_dtype: str = "float64"
    zero_crossing_definition: str = "adjacent_sign_changes_negative_is_below_zero"
    amplitude_floor: float = 1e-12
    rhythm_interval_epsilon: float = 1e-12
    rhythm_min_interval_seconds: float = 1e-9
    rhythm_min_duration_seconds: float = 1e-9
    transient_algorithm: str = "positive_short_time_rms_energy_flux_local_peaks"
    transient_window_shape: str = "rectangular"
    transient_frame_count_policy: str = "ceil_cover_end_with_zero_padding"
    transient_peak_policy: str = "strongest_local_peak_within_minimum_gap"
    transient_threshold: float = 0.20
    transient_min_interval_ms: float = 40.0
    transient_window_ms: float = 12.0
    transient_hop_ms: float = 3.0
    transient_silence_threshold: float = 1e-8
    transient_rms_epsilon: float = 1e-15
    transient_minimum_flux: float = 1e-10
    transient_minimum_window_samples: int = 8
    transient_minimum_hop_samples: int = 1
    tempo_octave_fold: bool = True
    tempo_estimator: str = "median_inter_onset_interval"
    interval_cv_definition: str = "standard_deviation_divided_by_mean"
    rhythm_phase_reference: str = "absolute_audio_time_mod_configured_beat_cycle"
    rhythm_histogram_normalization: str = "probability_sum_to_one"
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
    librosa_hpss_mask: bool = False
    librosa_hpss_n_fft: int = 2_048
    librosa_hpss_hop_length: int = 512
    librosa_hpss_win_length: int | None = None
    librosa_hpss_window: str = "hann"
    librosa_hpss_center: bool = True
    librosa_hpss_pad_mode: str = "constant"
    librosa_onset_fft_size: int = 2_048
    librosa_onset_hop_length: int = 512
    librosa_onset_lag: int = 1
    librosa_onset_max_size: int = 3
    librosa_onset_detrend: bool = False
    librosa_onset_center: bool = True
    librosa_onset_reference: str = "local_max_filter"
    librosa_onset_aggregate: str = "numpy.mean"
    librosa_onset_top_db: float = 80.0
    librosa_mel_n_mels: int = 128
    librosa_mel_fmin_hz: float = 0.0
    librosa_mel_fmax_hz: float | None = None
    librosa_mel_power: float = 2.0
    librosa_mel_htk: bool = False
    librosa_mel_norm: str = "slaney"
    librosa_detect_wait: int = 1
    librosa_detect_pre_max: int = 1
    librosa_detect_post_max: int = 1
    librosa_detect_pre_avg: int = 4
    librosa_detect_post_avg: int = 5
    librosa_detect_delta: float = 0.07
    librosa_detect_sparse: bool = True
    librosa_detect_normalize: bool = True
    librosa_onset_backtrack: bool = False
    optional_backend_failure_policy: str = "keep_numpy_descriptors"

    def __post_init__(self) -> None:
        if self.analysis_sample_rate <= 0:
            raise ValueError("analysis_sample_rate must be positive")
        if self.spectral_frame_length < 2 or self.spectral_hop_length < 1:
            raise ValueError("spectral frame length and hop must be positive")
        if self.spectral_max_frames < 1:
            raise ValueError("spectral_max_frames must be positive")
        if min(
            self.spectral_epsilon,
            self.amplitude_floor,
            self.rhythm_interval_epsilon,
            self.rhythm_min_interval_seconds,
            self.rhythm_min_duration_seconds,
        ) <= 0:
            raise ValueError("descriptor numerical floors must be positive")
        if (
            self.transient_min_interval_ms < 0
            or self.transient_window_ms <= 0
            or self.transient_hop_ms <= 0
            or self.transient_minimum_flux < 0
        ):
            raise ValueError("transient timing and flux settings are invalid")
        if not 0.0 < self.spectral_rolloff_fraction <= 1.0:
            raise ValueError("spectral_rolloff_fraction must be in (0, 1]")
        if self.spectral_power_exponent <= 0:
            raise ValueError("spectral_power_exponent must be positive")
        if self.spectral_short_clip_policy != "zero_pad_to_frame_length":
            raise ValueError("unsupported spectral short-clip policy")
        if self.spectral_frame_selection != "evenly_spaced_inclusive_max_frames":
            raise ValueError("unsupported spectral frame-selection policy")
        if self.energy_accumulation_dtype != "float64":
            raise ValueError("only float64 accumulation is currently supported")
        if self.tempo_estimator != "median_inter_onset_interval":
            raise ValueError("unsupported tempo estimator")
        if self.rhythm_histogram_bins < 1 or self.rhythm_cycle_beats < 1:
            raise ValueError("rhythm histogram bins and cycle beats must be positive")
        if not 0.0 < self.tempo_min_bpm <= self.tempo_max_bpm:
            raise ValueError("tempo range must be positive and ordered")
        if not 0.0 < self.transient_threshold <= 1.0:
            raise ValueError("transient_threshold must be in (0, 1]")
        if self.librosa_onset_reference != "local_max_filter":
            raise ValueError("unsupported librosa onset reference")
        if self.librosa_onset_aggregate != "numpy.mean":
            raise ValueError("unsupported librosa onset aggregation")
        if self.librosa_onset_top_db != 80.0:
            raise ValueError(
                "librosa 0.10 compatibility currently requires the default 80 dB onset floor"
            )
        fixed_policies = {
            "audio_reader_preference": "soundfile_then_wave_pcm",
            "audio_decode_dtype": "float32",
            "audio_channel_mix": "arithmetic_mean_across_channels",
            "audio_non_finite_policy": "replace_nan_and_infinities_with_zero",
            "audio_clip_policy": "clip_to_minus1_plus1",
            "audio_resampler_preference": "scipy_polyphase_then_numpy_linear",
            "audio_target_length_policy": "round_source_frames_times_rate_ratio_minimum_one",
            "scipy_resample_window": "kaiser_5",
            "scipy_resample_padtype": "constant",
            "scipy_edge_policy": "trim_or_right_zero_pad_to_target_length",
            "numpy_interpolation_policy": "linear_between_endpoint_aligned_linspace_positions",
            "spectral_window": "numpy.hanning_symmetric",
            "spectral_transform": "numpy.fft.rfft",
            "zero_crossing_definition": "adjacent_sign_changes_negative_is_below_zero",
            "transient_algorithm": "positive_short_time_rms_energy_flux_local_peaks",
            "transient_window_shape": "rectangular",
            "transient_frame_count_policy": "ceil_cover_end_with_zero_padding",
            "transient_peak_policy": "strongest_local_peak_within_minimum_gap",
            "interval_cv_definition": "standard_deviation_divided_by_mean",
            "rhythm_phase_reference": "absolute_audio_time_mod_configured_beat_cycle",
            "rhythm_histogram_normalization": "probability_sum_to_one",
            "non_finite_audio_policy": "replace_nan_and_infinities_with_zero",
            "optional_backend_failure_policy": "keep_numpy_descriptors",
        }
        for field_name, supported_value in fixed_policies.items():
            if getattr(self, field_name) != supported_value:
                raise ValueError(
                    f"unsupported {field_name}: {getattr(self, field_name)!r}"
                )
        if self.transient_minimum_window_samples < 1 or self.transient_minimum_hop_samples < 1:
            raise ValueError("transient minimum sample counts must be positive")
        if (
            self.librosa_min_frames < 1
            or self.librosa_hpss_kernel_size < 1
            or self.librosa_hpss_power <= 0
            or self.librosa_hpss_margin <= 0
            or self.librosa_hpss_n_fft < 2
            or self.librosa_hpss_hop_length < 1
            or (self.librosa_hpss_win_length is not None and self.librosa_hpss_win_length < 1)
            or self.librosa_mel_n_mels < 1
            or self.librosa_mel_fmin_hz < 0
            or self.librosa_mel_power <= 0
            or self.librosa_onset_top_db < 0
            or self.librosa_onset_fft_size < 2
            or self.librosa_onset_hop_length < 1
            or self.librosa_onset_lag < 1
            or self.librosa_onset_max_size < 1
            or self.librosa_detect_wait < 0
            or self.librosa_detect_pre_max < 1
            or self.librosa_detect_post_max < 1
            or self.librosa_detect_pre_avg < 1
            or self.librosa_detect_post_avg < 1
            or self.librosa_detect_delta < 0
        ):
            raise ValueError("optional librosa analysis settings are invalid")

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
    config: AudioAnalysisConfig = DEFAULT_ANALYSIS_CONFIG,
    source_sample_rate: int | None = None,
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
    available_backends: dict[str, str | None] = {"numpy": str(np.__version__)}
    for optional_backend in ("soundfile", "scipy", "librosa"):
        try:
            available_backends[optional_backend] = package_metadata.version(
                optional_backend
            )
        except package_metadata.PackageNotFoundError:
            available_backends[optional_backend] = None
    io_backend_identity = (
        sample_io_backend_identity(source_sample_rate, config.analysis_sample_rate)
        if source_sample_rate is not None
        else None
    )
    return {
        "schema_version": ANALYSIS_PROVENANCE_SCHEMA_VERSION,
        "extractor": config.extractor_id,
        "extractor_version": config.extractor_version,
        "source_sha256": str(source_sha256).casefold(),
        "analysis_sample_rate": config.analysis_sample_rate,
        "analysis_config": config.to_dict(),
        "analysis_config_sha256": config.fingerprint,
        "analysis_backends": list(analysis_backends),
        "backend_versions": backend_versions,
        "available_backends": available_backends,
        "analysis_io_backends": io_backend_identity,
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
    analysis_io: dict[str, Any] = field(default_factory=dict)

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

    accumulation_dtype = np.dtype(config.energy_accumulation_dtype)
    window = np.hanning(frame_length).astype(accumulation_dtype)
    frames = np.zeros((len(starts), frame_length), dtype=accumulation_dtype)
    for index, start in enumerate(starts):
        chunk = audio[start: start + frame_length]
        frames[index, : len(chunk)] = chunk
    power = np.abs(np.fft.rfft(frames * window[None, :], axis=1)) ** (
        config.spectral_power_exponent
    )
    frequencies = np.fft.rfftfreq(frame_length, 1.0 / float(sample_rate))
    totals = np.sum(power, axis=1) + config.spectral_epsilon

    centroid = np.sum(power * frequencies[None, :], axis=1) / totals
    cumulative = np.cumsum(power, axis=1)
    rolloff_indices = np.argmax(
        cumulative >= (totals[:, None] * config.spectral_rolloff_fraction), axis=1
    )
    rolloff = frequencies[rolloff_indices]

    flatness_power = power[:, 1:] if config.spectral_flatness_excludes_dc else power
    positive_power = np.maximum(flatness_power, config.spectral_epsilon)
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
            onsets, dtype=np.dtype(config.energy_accumulation_dtype)
        )) / float(sample_rate)
        median_interval = float(np.median(intervals))
        interval_cv = float(
            np.std(intervals) / (np.mean(intervals) + config.rhythm_interval_epsilon)
        )
        tempo = 60.0 / max(median_interval, config.rhythm_min_interval_seconds)
        if config.tempo_octave_fold:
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

    histogram = np.zeros(
        config.rhythm_histogram_bins,
        dtype=np.dtype(config.energy_accumulation_dtype),
    )
    if onsets:
        if tempo_bpm is not None:
            cycle_seconds = (60.0 * config.rhythm_cycle_beats) / tempo_bpm
        else:
            cycle_seconds = max(
                duration_seconds, config.rhythm_min_duration_seconds
            )
        onset_seconds = np.asarray(
            onsets, dtype=np.dtype(config.energy_accumulation_dtype)
        ) / float(sample_rate)
        phase = np.mod(onset_seconds, cycle_seconds) / cycle_seconds
        bins = np.minimum(
            config.rhythm_histogram_bins - 1,
            np.floor(phase * config.rhythm_histogram_bins).astype(int),
        )
        np.add.at(histogram, bins, 1.0)
        histogram /= max(1.0, float(np.sum(histogram)))

    density = float(
        len(onsets) / max(duration_seconds, config.rhythm_min_duration_seconds)
    )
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
    audio, analysis_io = read_sample_with_info(source, config.analysis_sample_rate)
    if audio.size == 0:
        raise ValueError(f"audio asset is empty: {source}")
    audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    frames = int(audio.size)
    duration = frames / float(config.analysis_sample_rate)
    peak = float(np.max(np.abs(audio)))
    accumulation_dtype = np.dtype(config.energy_accumulation_dtype)
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=accumulation_dtype))))
    rms_dbfs = float(20.0 * math.log10(max(rms, config.amplitude_floor)))
    crest_db = float(
        20.0 * math.log10(max(peak, config.amplitude_floor) / max(rms, config.amplitude_floor))
    )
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
        window_ms=config.transient_window_ms,
        hop_ms=config.transient_hop_ms,
        silence_threshold=config.transient_silence_threshold,
        rms_epsilon=config.transient_rms_epsilon,
        minimum_flux=config.transient_minimum_flux,
        minimum_window_samples=config.transient_minimum_window_samples,
        minimum_hop_samples=config.transient_minimum_hop_samples,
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
                mask=config.librosa_hpss_mask,
                n_fft=config.librosa_hpss_n_fft,
                hop_length=config.librosa_hpss_hop_length,
                win_length=config.librosa_hpss_win_length,
                window=config.librosa_hpss_window,
                center=config.librosa_hpss_center,
                pad_mode=config.librosa_hpss_pad_mode,
            )
            harmonic_rms = _finite_optional(
                np.sqrt(np.mean(np.square(harmonic, dtype=accumulation_dtype)))
            )
            percussive_rms = _finite_optional(
                np.sqrt(np.mean(np.square(percussive, dtype=accumulation_dtype)))
            )
            onset_envelope = librosa.onset.onset_strength(
                y=audio,
                sr=config.analysis_sample_rate,
                n_fft=config.librosa_onset_fft_size,
                hop_length=config.librosa_onset_hop_length,
                lag=config.librosa_onset_lag,
                max_size=config.librosa_onset_max_size,
                ref={"local_max_filter": None}[config.librosa_onset_reference],
                detrend=config.librosa_onset_detrend,
                center=config.librosa_onset_center,
                aggregate={"numpy.mean": np.mean}[config.librosa_onset_aggregate],
                n_mels=config.librosa_mel_n_mels,
                fmin=config.librosa_mel_fmin_hz,
                fmax=config.librosa_mel_fmax_hz,
                power=config.librosa_mel_power,
                htk=config.librosa_mel_htk,
                norm=config.librosa_mel_norm,
            )
            onset_frames = librosa.onset.onset_detect(
                onset_envelope=onset_envelope,
                sr=config.analysis_sample_rate,
                hop_length=config.librosa_onset_hop_length,
                backtrack=config.librosa_onset_backtrack,
                wait=config.librosa_detect_wait,
                pre_max=config.librosa_detect_pre_max,
                post_max=config.librosa_detect_post_max,
                pre_avg=config.librosa_detect_pre_avg,
                post_avg=config.librosa_detect_post_avg,
                delta=config.librosa_detect_delta,
                sparse=config.librosa_detect_sparse,
                units="frames",
                normalize=config.librosa_detect_normalize,
            )
            librosa_onset_density = _finite_optional(
                len(onset_frames) / max(duration, config.rhythm_min_duration_seconds)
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
        analysis_io=analysis_io,
    )
    return info, features
