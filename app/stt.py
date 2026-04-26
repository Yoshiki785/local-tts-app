from __future__ import annotations

from typing import Union

import numpy as np


class STTError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


class STT:
    def __init__(
        self,
        model: str = "small",
        language: str = "ja",
        compute_type: str = "int8",
        device: str = "cpu",
    ):
        self.model_name = model
        self.language = language
        self.compute_type = compute_type
        self.device = device
        self._model = None

    def _ensure_model(self):
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel
        except Exception as e:
            raise STTError(
                f"failed to import faster_whisper: {e}",
                hint="pip install -r requirements.txt",
            ) from e

        try:
            self._model = WhisperModel(
                self.model_name,
                device=self.device,
                compute_type=self.compute_type,
            )
        except Exception as e:
            raise STTError(
                f"failed to load Whisper model '{self.model_name}': {e}",
                hint="check ~/.cache/huggingface or set stt.model=tiny in config.yaml",
            ) from e

    def transcribe(
        self,
        audio: Union[np.ndarray, str],
        sample_rate: int = 16000,
    ) -> str:
        self._ensure_model()

        if isinstance(audio, np.ndarray):
            audio_input = audio.astype(np.float32, copy=False)
            audio_input = np.nan_to_num(audio_input, nan=0.0, posinf=0.0, neginf=0.0)
            audio_input = np.clip(audio_input, -1.0, 1.0)
            if audio_input.ndim == 2:
                # mono: take the first channel; flatten otherwise.
                audio_input = audio_input[:, 0] if audio_input.shape[1] >= 1 else audio_input.reshape(-1)
            elif audio_input.ndim > 2:
                audio_input = audio_input.reshape(-1)
            audio_input = np.ascontiguousarray(audio_input, dtype=np.float32)
        else:
            audio_input = audio

        try:
            segments, _info = self._model.transcribe(
                audio_input,
                language=self.language,
                beam_size=1,
                vad_filter=False,
            )
            # segments is a generator; must be consumed to actually run inference.
            segments_list = list(segments)
        except Exception as e:
            raise STTError(
                f"transcription failed: {e}",
                hint="try a shorter recording or stt.model=tiny",
            ) from e

        text = "".join(s.text for s in segments_list).strip()
        return text
