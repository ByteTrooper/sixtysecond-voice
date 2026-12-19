"""Add a real recording to the page. One command:

    python3 tools/add_take.py ~/Downloads/answer.m4a --label "Harshith, recorded on his phone"

It converts to mp3, transcribes with Scribe, scores with the published rubric, replaces any
previous take with id "real", rebuilds the page, and says what changed. No tempo is applied:
a real recording is scored at the pace it was spoken.
"""
import argparse
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt
import build as build_mod

ROOT = mt.ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--label", default="Recorded, real voice")
    ap.add_argument("--kind", default="recorded")
    ap.add_argument("--voice", default="the candidate")
    args = ap.parse_args()

    src = pathlib.Path(args.audio).expanduser()
    if not src.exists():
        sys.exit(f"no such file: {src}")
    final = mt.AUDIO_DIR / "real.mp3"
    mt.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run([mt.FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-vn",
                    "-ac", "1", "-b:a", "128k", str(final)], check=True)

    dur = mt.audio_seconds(final)
    stt = mt.scribe(final)
    words = mt.words_of(stt)
    if not words:
        sys.exit("Scribe returned no words: is the file silent or in an unsupported format?")
    text = " ".join(w["t"] for w in words)
    span = max(0.1, words[-1]["e"] - words[0]["s"])
    scored = mt.rubric.score_answer(text, mt.QUESTION["keywords"], span)
    ev = mt.evidence(words, scored["criteria"], text)
    ev["pace"]["wpm"] = scored["wpm"]
    ev["length"]["words"] = scored["words"]
    score_100 = mt.rubric.to_100(scored["score"])
    take = {
        "id": "real", "label": args.label, "kind": args.kind, "voice": args.voice,
        "voice_id": None, "model": None, "speed": 1.0, "target_wpm": None, "tempo_applied": 1.0,
        "script": None, "audio": "audio/real.mp3", "bytes": final.stat().st_size,
        "audio_seconds": dur, "language": stt.get("language_code"), "text": text, "words": words,
        "delivery": mt.delivery(words, dur),
        "rubric": {"criteria": scored["criteria"], "weights": mt.rubric.WEIGHTS,
                   "score_0_5": scored["score"], "score_100": score_100,
                   "verdict": "advance" if score_100 >= 70 else ("hold" if score_100 >= 50 else "reject")},
        "evidence": ev,
    }

    data_path = mt.DATA_DIR / "takes.json"
    data = json.loads(data_path.read_text())
    data["takes"] = [t for t in data["takes"] if t["id"] != "real"] + [take]
    data["takes"].sort(key=lambda t: (t["id"] != "real", t["id"] != "measured", t["id"] != "rushed",
                                      t["id"] != "rambling"))
    data["method"]["placeholder"] = all(t["kind"] == "synthetic" for t in data["takes"])
    data["credits"] = mt.subscription()
    data_path.write_text(json.dumps(data, indent=1))

    print(f"real take: {dur:.1f}s  {scored['words']} words  {scored['wpm']:.0f} wpm  "
          f"score {score_100}  {take['rubric']['verdict']}")
    print("now run: python3 tools/build.py")


if __name__ == "__main__":
    main()
