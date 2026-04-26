from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from app import config as cfg
from app.audio import AudioError, debug_audio_stats, record, save_wav
from app.date_answer import answer_local_date_question
from app.llm import LLM, LLMError
from app.stt import STT, STTError
from app.tts import TTSError, speak

_WEEKDAYS_JA = ["月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日", "日曜日"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _build_system_prompt(base: str) -> str:
    now = datetime.now()
    weekday = _WEEKDAYS_JA[now.weekday()]
    dt_str = now.strftime(f"%Y年%m月%d日 {weekday} %H:%M")
    injection = (
        f"\n現在日時は {dt_str} です。"
        "日付や曜日を聞かれた場合は、この現在日時だけを根拠に答えてください。推測は禁止です。"
    )
    return base + injection


def _print_error(kind: str, err: Exception) -> None:
    hint = getattr(err, "hint", "") or "(no hint)"
    print(f"\n[{kind}] cause: {err}", file=sys.stderr)
    print(f"[{kind}] next:  {hint}", file=sys.stderr)


def _record_and_transcribe(
    stt: STT,
    audio_cfg: dict,
    debug_audio: bool = False,
) -> tuple[str, float]:
    duration = float(audio_cfg.get("duration_sec", 5))
    sr = int(audio_cfg.get("sample_rate", 16000))
    channels = int(audio_cfg.get("channels", 1))
    device = audio_cfg.get("input_device")

    print(f"  recording {duration:.1f}s ...", flush=True)
    audio = record(duration, sr, channels=channels, device=device)

    if debug_audio:
        stats = debug_audio_stats(audio)
        print(f"  audio stats (post-sanitize): {json.dumps(stats, ensure_ascii=False)}")

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    try:
        save_wav(tmp.name, audio, sr)
        t0 = time.perf_counter()
        text = stt.transcribe(tmp.name, sample_rate=sr)
        stt_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    return text, stt_ms


def _log_turn(log_path: Path, record_obj: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record_obj, ensure_ascii=False) + "\n")


def run_turn(
    *,
    user_text: str | None,
    stt: STT | None,
    llm: LLM,
    audio_cfg: dict,
    tts_cfg: dict,
    log_path: Path,
    history: list[dict],
    no_tts: bool,
    debug_audio: bool = False,
) -> bool:
    """Run one full turn. Returns True on success, False on handled error."""
    stt_ms = 0.0
    try:
        if user_text is None:
            assert stt is not None
            user_text, stt_ms = _record_and_transcribe(
                stt, audio_cfg, debug_audio=debug_audio
            )
            print(f"  you: {user_text!r}")
            if not user_text.strip():
                print("  (empty transcription, skipping)")
                return True
    except AudioError as e:
        _print_error("AUDIO", e)
        return False
    except STTError as e:
        _print_error("STT", e)
        return False

    local_answer = answer_local_date_question(user_text)
    if local_answer is not None:
        reply = local_answer
        llm_ms = 0.0
        print(f"  bot: {reply}  (local)")
    else:
        try:
            t0 = time.perf_counter()
            reply = llm.chat(user_text, history)
            llm_ms = (time.perf_counter() - t0) * 1000.0
        except LLMError as e:
            _print_error("LLM", e)
            return False
        print(f"  bot: {reply}")

    tts_ms = 0.0
    if not no_tts:
        try:
            t0 = time.perf_counter()
            speak(reply, voice=tts_cfg.get("voice", "Kyoko"), rate=int(tts_cfg.get("rate", 200)))
            tts_ms = (time.perf_counter() - t0) * 1000.0
        except TTSError as e:
            _print_error("TTS", e)
            # Still log the turn even if speech failed.

    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": reply})

    _log_turn(
        log_path,
        {
            "ts": _now_iso(),
            "user": user_text,
            "assistant": reply,
            "latency_ms": {
                "stt": round(stt_ms, 1),
                "llm": round(llm_ms, 1),
                "tts": round(tts_ms, 1),
            },
        },
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Local push-to-talk voice assistant (macOS).")
    parser.add_argument("--config", default="config.yaml", help="path to config.yaml")
    parser.add_argument("--once", action="store_true", help="run a single turn and exit")
    parser.add_argument(
        "--text",
        default=None,
        help="skip mic+STT and send this text straight to the LLM (debug / no-mic mode)",
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="skip the `say` step; only print the reply",
    )
    parser.add_argument(
        "--debug-audio",
        action="store_true",
        help="print recorded audio statistics (dtype/shape/min/max/mean/has_nan/has_inf) after sanitize",
    )
    args = parser.parse_args()

    try:
        conf = cfg.load(args.config)
    except cfg.ConfigError as e:
        _print_error("CONFIG", e)
        return 2

    log_path = Path(conf["log"]["path"])
    history: list[dict] = []

    llm = LLM(
        endpoint=conf["llm"]["endpoint"],
        model=conf["llm"]["model"],
        system_prompt=_build_system_prompt(conf["llm"]["system_prompt"]),
        num_predict=int(conf["llm"].get("num_predict", 120)),
        temperature=float(conf["llm"].get("temperature", 0.7)),
        request_timeout_sec=int(conf["llm"].get("request_timeout_sec", 120)),
    )

    # STT is only needed when we actually record audio.
    stt: STT | None = None
    if args.text is None:
        stt = STT(
            model=conf["stt"].get("model", "small"),
            language=conf["stt"].get("language", "ja"),
            compute_type=conf["stt"].get("compute_type", "int8"),
            device=conf["stt"].get("device", "cpu"),
        )

    print("local-tts-app ready. Press Ctrl-C to quit.")
    if args.text is not None:
        ok = run_turn(
            user_text=args.text,
            stt=None,
            llm=llm,
            audio_cfg=conf["audio"],
            tts_cfg=conf["tts"],
            log_path=log_path,
            history=history,
            no_tts=args.no_tts,
            debug_audio=args.debug_audio,
        )
        return 0 if ok else 1

    try:
        while True:
            try:
                input("Press Enter to talk> ")
            except EOFError:
                print()
                break
            run_turn(
                user_text=None,
                stt=stt,
                llm=llm,
                audio_cfg=conf["audio"],
                tts_cfg=conf["tts"],
                log_path=log_path,
                history=history,
                no_tts=args.no_tts,
                debug_audio=args.debug_audio,
            )
            if args.once:
                break
    except KeyboardInterrupt:
        print("\nBye.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
