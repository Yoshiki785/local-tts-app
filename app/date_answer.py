from __future__ import annotations

from datetime import datetime

_WEEKDAYS_JA = ["月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日", "日曜日"]
_WEEKDAY_TRIGGERS = ("何曜日", "曜日")
_DATE_TRIGGERS = ("今日は何日", "今日の日付", "日付")


def answer_local_date_question(user_text: str, now: datetime | None = None) -> str | None:
    """Return a deterministic Japanese answer for date/weekday questions.

    Returns None if the input does not match any date/weekday trigger,
    so the caller can fall back to the LLM.
    """
    if not user_text:
        return None

    asks_weekday = any(t in user_text for t in _WEEKDAY_TRIGGERS)
    asks_date = any(t in user_text for t in _DATE_TRIGGERS)
    if not (asks_weekday or asks_date):
        return None

    if now is None:
        now = datetime.now()
    weekday = _WEEKDAYS_JA[now.weekday()]
    date_str = now.strftime("%Y年%m月%d日")

    if asks_weekday and asks_date:
        return f"今日は{date_str} {weekday}です。"
    if asks_weekday:
        return f"今日は{weekday}です。"
    return f"今日は{date_str}です。"
