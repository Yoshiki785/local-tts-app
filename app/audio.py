from __future__ import annotations

import numpy as np


class AudioError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


def _sanitize(data: np.ndarray, channels: int = 1) -> np.ndarray:
    data = data.astype(np.float32, copy=False)
    data = np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0)
    data = np.clip(data, -1.0, 1.0)
    if channels == 1 and data.ndim == 2 and data.shape[1] >= 1:
        data = data[:, 0]
    return data


def debug_audio_stats(data: np.ndarray) -> dict:
    """Return summary statistics of a recorded audio buffer for diagnostics."""
    if data is None or data.size == 0:
        return {
            "dtype": None if data is None else str(data.dtype),
            "shape": None if data is None else tuple(data.shape),
            "min": None,
            "max": None,
            "mean": None,
            "has_nan": False,
            "has_inf": False,
        }
    return {
        "dtype": str(data.dtype),
        "shape": tuple(data.shape),
        "min": float(np.min(data)),
        "max": float(np.max(data)),
        "mean": float(np.mean(data)),
        "has_nan": bool(np.isnan(data).any()),
        "has_inf": bool(np.isinf(data).any()),
    }


def record(
    duration: float,
    sample_rate: int,
    channels: int = 1,
    device: int | None = None,
) -> np.ndarray:
    try:
        import sounddevice as sd
    except OSError as e:
        raise AudioError(
            f"failed to load PortAudio shared library: {e}",
            hint="brew install portaudio  # macOS / apt install libportaudio2  # Linux",
        ) from e
    except Exception as e:
        raise AudioError(
            f"failed to import sounddevice: {e}",
            hint="pip install -r requirements.txt",
        ) from e

    frames = int(round(duration * sample_rate))
    try:
        data = sd.rec(
            frames,
            samplerate=sample_rate,
            channels=channels,
            dtype="float32",
            device=device,
        )
        sd.wait()
    except Exception as e:
        raise AudioError(
            f"recording failed: {e}",
            hint="python -m sounddevice  # list input devices, then set audio.input_device",
        ) from e

    if data is None or len(data) == 0:
        raise AudioError(
            "recording produced no samples",
            hint="python -m sounddevice  # check default input device",
        )

    data = _sanitize(data, channels)
    return data


def save_wav(path: str, data: np.ndarray, sample_rate: int) -> None:
    try:
        import soundfile as sf
    except Exception as e:
        raise AudioError(
            f"failed to import soundfile: {e}",
            hint="pip install -r requirements.txt",
        ) from e

    try:
        sf.write(path, data, sample_rate, subtype="PCM_16")
    except Exception as e:
        raise AudioError(
            f"failed to write wav '{path}': {e}",
            hint=f"ls -l $(dirname {path})",
        ) from e
