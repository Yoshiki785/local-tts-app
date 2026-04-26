from __future__ import annotations

import re

import requests


class LLMError(Exception):
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_SENT_SPLIT_RE = re.compile(r"([^。．！？!?]*[。．！？!?])")


class LLM:
    def __init__(
        self,
        endpoint: str,
        model: str,
        system_prompt: str,
        num_predict: int = 120,
        temperature: float = 0.7,
        request_timeout_sec: int = 120,
    ):
        self.endpoint = endpoint
        self.model = model
        self.system_prompt = system_prompt
        self.num_predict = num_predict
        self.temperature = temperature
        self.timeout = request_timeout_sec

    def chat(self, user_text: str, history: list[dict]) -> str:
        messages: list[dict] = [{"role": "system", "content": self.system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_text})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "num_predict": self.num_predict,
                "temperature": self.temperature,
            },
        }

        try:
            resp = requests.post(self.endpoint, json=payload, timeout=self.timeout)
        except requests.ConnectionError as e:
            raise LLMError(
                f"could not reach Ollama at {self.endpoint}: {e}",
                hint="ollama serve  # in another terminal, then: curl http://localhost:11434/api/tags",
            ) from e
        except requests.Timeout as e:
            raise LLMError(
                f"Ollama request timed out after {self.timeout}s: {e}",
                hint=f"ollama run {self.model} 'hello'  # warm up the model",
            ) from e
        except requests.RequestException as e:
            raise LLMError(
                f"Ollama request failed: {e}",
                hint="curl http://localhost:11434/api/tags",
            ) from e

        if resp.status_code != 200:
            raise LLMError(
                f"Ollama returned HTTP {resp.status_code}: {resp.text[:200]}",
                hint=f"ollama pull {self.model}",
            )

        try:
            data = resp.json()
        except ValueError as e:
            raise LLMError(
                f"Ollama returned non-JSON response: {e}",
                hint="curl -s http://localhost:11434/api/tags",
            ) from e

        msg = data.get("message") or {}
        content = (msg.get("content") or "").strip()
        if not content:
            raise LLMError(
                "Ollama returned empty content",
                hint=f"ollama run {self.model} 'こんにちは'",
            )

        content = self._strip_think(content)
        content = self._trim_two_sentences(content)
        return content.strip()

    @staticmethod
    def _strip_think(text: str) -> str:
        return _THINK_RE.sub("", text).strip()

    @staticmethod
    def _trim_two_sentences(text: str) -> str:
        text = text.strip()
        if not text:
            return text
        sentences = [s.strip() for s in _SENT_SPLIT_RE.findall(text) if s.strip()]
        if not sentences:
            return text
        return "".join(sentences[:2]).strip()
