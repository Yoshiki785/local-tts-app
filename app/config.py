from pathlib import Path

import yaml


class ConfigError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


def load(path: str = "config.yaml") -> dict:
    p = Path(path)
    if not p.exists():
        raise ConfigError(
            f"config file not found: {path}",
            hint=f"ls {path} ; cp config.yaml.example {path}",
        )
    try:
        with p.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigError(f"failed to parse YAML: {e}", hint=f"yamllint {path}") from e

    if not isinstance(data, dict):
        raise ConfigError(
            f"config root must be a mapping, got {type(data).__name__}",
            hint=f"cat {path}",
        )

    for section in ("stt", "llm", "tts", "audio", "log"):
        if section not in data:
            raise ConfigError(
                f"missing required section '{section}' in {path}",
                hint=f"cat {path}",
            )
    return data
