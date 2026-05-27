"""题干检索：关键词 + 模糊相似度。"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from tiku.db import list_questions


def _normalize(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[，。、；：？！,.!?;:\"'（）()【】\[\]《》<>—\-_]", "", text)
    return text


def _keywords(text: str) -> set[str]:
    text = _normalize(text)
    parts = re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9]+", text)
    return {p for p in parts if len(p) >= 2}


def _score(query: str, stem: str, topic: str | None, filter_topic: str | None) -> float:
    nq = _normalize(query)
    ns = _normalize(stem)
    if not nq:
        return 0.0
    if nq in ns:
        base = 0.95
    else:
        base = SequenceMatcher(None, nq, ns).ratio()

    qk = _keywords(query)
    sk = _keywords(stem)
    if qk:
        overlap = len(qk & sk) / len(qk)
    else:
        overlap = 0.0

    score = base * 0.55 + overlap * 0.45
    if filter_topic and filter_topic != "全部" and topic == filter_topic:
        score += 0.05
    return min(score, 1.0)


def search(query: str, topic: str | None = None, limit: int = 10, min_score: float = 0.25):
    rows = list_questions(topic=None, limit=2000)
    ranked = []
    for row in rows:
        if topic and topic != "全部" and row["topic"] != topic:
            continue
        s = _score(query, row["stem"], row["topic"], topic)
        if s >= min_score:
            ranked.append((s, row))
    ranked.sort(key=lambda x: (-x[0], x[1].get("id") or 0))
    return [{"score": round(s, 3), **row} for s, row in ranked[:limit]]
