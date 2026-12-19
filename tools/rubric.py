"""The rubric. Five criteria per answer, each 0 to 5, with weights that add to 1.

A voice screen measures two things a resume cannot: whether you can answer a
question about your own work, and whether you can do it out loud in the time
given. So delivery is scored, not just content, and the criteria are printed next
to the score so a recruiter can disagree with a number and see why.
"""

import re

WEIGHTS = {
    "coverage": 0.35,
    "specificity": 0.25,
    "structure": 0.15,
    "length": 0.10,
    "pace": 0.15,
}

# Strong markers name a cause or a result. Weak ones are ordinary sequencing words,
# which anyone uses while saying nothing, so they never earn full marks on their own.
STRONG_MARKERS = ("the result", "so that", "which meant", "the problem was",
                  "what changed", "we measured", "i decided", "so i ", "so we ",
                  "which took", "that took", "the lesson", "which is why")
WEAK_MARKERS = ("because", "first", "then", "after that")
FILLERS = ("um", "uh", "erm", "you know", "kind of", "sort of", "i guess", "like i said")

IDEAL_WORDS = (40, 120)


def _clip(x):
    return round(max(0.0, min(5.0, x)), 2)


def coverage(answer, keywords):
    if not keywords:
        return 0.0
    low = answer.lower()
    hits = sum(1 for k in keywords if k in low)
    return _clip(5.0 * min(1.0, hits / max(1, min(len(keywords), 4))))


def specificity(answer):
    numbers = len(re.findall(r"\b\d+(?:\.\d+)?\s*(?:%|ms|s|x|k|million|thousand|seconds|minutes)?\b", answer))
    if numbers == 0:
        return 0.0
    if numbers == 1:
        return 2.0
    if numbers == 2:
        return 3.5
    return 5.0


def structure(answer):
    low = answer.lower()
    strong = sum(1 for m in STRONG_MARKERS if m in low)
    weak = sum(1 for m in WEAK_MARKERS if m in low)
    sentences = max(1, len(re.findall(r"[.!?]", answer)))
    if strong >= 1 and sentences >= 2:
        return 5.0
    if strong + weak >= 2:
        return 3.5
    if sentences >= 3:
        return 2.5
    return 1.0


def length(answer):
    words = len(answer.split())
    lo, hi = IDEAL_WORDS
    if lo <= words <= hi:
        return 5.0
    if 20 <= words < lo or hi < words <= 180:
        return 3.0
    return 1.0


def pace(words, seconds):
    if seconds <= 0:
        return 1.0, 0.0
    wpm = words / (seconds / 60.0)
    if 110 <= wpm <= 170:
        return 5.0, wpm
    if 90 <= wpm < 110 or 170 < wpm <= 190:
        return 3.5, wpm
    return 1.5, wpm


def filler_rate(answer):
    words = max(1, len(answer.split()))
    low = answer.lower()
    hits = sum(low.count(f) for f in FILLERS)
    return round(100.0 * hits / words, 1)


def score_answer(answer, keywords, seconds):
    words = len(answer.split())
    pace_score, wpm = pace(words, seconds)
    criteria = {
        "coverage": coverage(answer, keywords),
        "specificity": specificity(answer),
        "structure": structure(answer),
        "length": length(answer),
        "pace": pace_score,
    }
    total = round(sum(criteria[k] * WEIGHTS[k] for k in WEIGHTS), 2)
    return {
        "criteria": criteria,
        "score": total,
        "words": words,
        "seconds": seconds,
        "wpm": round(wpm, 1),
        "filler_rate": filler_rate(answer),
    }


def to_100(score_0_5):
    return round(score_0_5 * 20, 1)
