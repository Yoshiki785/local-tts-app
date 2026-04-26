from __future__ import annotations

import shutil
import subprocess


class TTSError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


def speak(text: str, voice: str = "Kyoko", rate: int = 200) -> None:
    text = (text or "").strip()
    if not text:
        return

    if shutil.which("say") is None:
        raise TTSError(
            "`say` command not found",
            hint="this MVP targets macOS; on Linux/RPi swap to espeak-ng or open_jtalk",
        )

    cmd = ["say", "-v", voice, "-r", str(rate), text]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except Exception as e:
        raise TTSError(
            f"failed to invoke `say`: {e}",
            hint="say -v '?' | grep -i japanese",
        ) from e

    if result.returncode != 0:
        raise TTSError(
            f"`say` exited with code {result.returncode}: {result.stderr.strip()}",
            hint="say -v '?' | grep -i japanese  # confirm the voice exists",
        )
