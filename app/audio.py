from __future__ import annotations

import numpy as np


class AudioError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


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

    if channels == 1 and data.ndim == 2:
        data = data[:, 0]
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
