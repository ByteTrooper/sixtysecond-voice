"""Does a better delivery rescue a weak answer?

Takes the rambling transcript, has it read again at a passing pace in a neutral voice, and scores it
with the same rubric. If pace were the whole game the score would jump into a pass; if it does not,
the rubric is separating content from delivery the way it claims to. Writes docs/data/coach.json.
"""
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

SOURCE = "rushed"
TARGET_WPM = 150
VOICE_ID = "cjVigY5qzO86Huf0OWal"  # Eric
VOICE = "Eric"


def main():
    data = json.loads((mt.DATA_DIR / "takes.json").read_text())
    src = next(t for t in data["takes"] if t["id"] == SOURCE)
    text = src["text"]

    raw = pathlib.Path("/tmp/coach-raw.mp3")
    out = mt.AUDIO_DIR / "coached.mp3"
    mt.tts(text, VOICE_ID, 1.0, raw)
    first = mt.words_of(mt.scribe(raw))
    span1 = max(0.1, first[-1]["e"] - first[0]["s"])
    factor = max(0.7, min(1.3, round(TARGET_WPM / (len(first) / (span1 / 60.0)), 3)))
    mt.atempo(raw, out, factor)

    dur = mt.audio_seconds(out)
    words = mt.words_of(mt.scribe(out))
    spoken = " ".join(w["t"] for w in words)
    scored = mt.rubric.score_answer(spoken, mt.QUESTION["keywords"], dur)

    result = {
        "source": SOURCE,
        "audio": "audio/coached.mp3",
        "voice": VOICE,
        "seconds": round(dur, 1),
        "wpm": scored["wpm"],
        "criteria": scored["criteria"],
        "score": mt.rubric.to_100(scored["score"]),
        "verdict": "advance" if mt.rubric.to_100(scored["score"]) >= 70
                   else ("hold" if mt.rubric.to_100(scored["score"]) >= 50 else "reject"),
        "text": spoken,
        "before": {"score": src["rubric"]["score_100"], "wpm": src["delivery"]["wpm"],
                   "criteria": src["rubric"]["criteria"], "audio": src["audio"], "label": src["label"]},
    }
    (mt.DATA_DIR / "coach.json").write_text(json.dumps({
        "result": result,
        "method": "the rushed transcript re-read by " + VOICE + " at " + str(TARGET_WPM)
                  + " words per minute, transcribed again, scored with the same rubric and keywords",
    }, indent=1))
    print(f"before {result['before']['score']} at {result['before']['wpm']:.0f} wpm -> "
          f"after {result['score']} at {scored['wpm']:.0f} wpm, verdict {result['verdict']}")


if __name__ == "__main__":
    main()
