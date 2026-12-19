"""Same answer, different voice.

Runs the measured take through ElevenLabs speech to speech in three other voices, transcribes each
result with Scribe, and scores it with the same rubric. If the rubric reads content and pace rather
than identity, the scores should barely move. Writes docs/data/voices.json.
"""
import difflib
import json
import pathlib
import sys
import uuid
import mimetypes
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

SRC = mt.AUDIO_DIR / "measured.mp3"
VOICES = [
    ("sarah", "Sarah, American woman", "EXAVITQu4vr4xnSDxMaL"),
    ("george", "George, British man", "JBFqnCBsd6RMkjVDRZzb"),
    ("charlie", "Charlie, Australian man", "IKne3meq5aSn9XLyUdCD"),
]
STS_MODEL = "eleven_english_sts_v2"


def sts(src, voice_id, out):
    boundary = "----sts" + uuid.uuid4().hex
    parts = []
    for name, value in (("model_id", STS_MODEL),):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode())
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"{src.name}\"\r\n"
        f"Content-Type: audio/mpeg\r\n\r\n".encode() + src.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{mt.API}/speech-to-speech/{voice_id}?output_format=mp3_44100_128",
        data=b"".join(parts),
        headers={"xi-api-key": mt.api_key(), "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=240) as r:
        out.write_bytes(r.read())


def wer(ref, hyp):
    sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
    errors = sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
    return round(100.0 * errors / max(1, len(ref)), 1)


def main():
    ref_words = [w["t"].lower() for w in mt.words_of(mt.scribe(SRC))]
    dur0 = mt.audio_seconds(SRC)
    base = mt.rubric.score_answer(" ".join(ref_words), mt.QUESTION["keywords"], dur0)
    results = [{
        "id": "original", "label": "The original take", "voice": "Eric",
        "audio": "audio/measured.mp3", "seconds": round(dur0, 1),
        "wpm": base["wpm"], "score": mt.rubric.to_100(base["score"]),
        "criteria": base["criteria"], "wer": 0.0,
    }]
    for vid, label, voice_id in VOICES:
        out = mt.AUDIO_DIR / f"voice-{vid}.mp3"
        sts(SRC, voice_id, out)
        dur = mt.audio_seconds(out)
        words = [w["t"].lower() for w in mt.words_of(mt.scribe(out))]
        scored = mt.rubric.score_answer(" ".join(words), mt.QUESTION["keywords"], dur)
        results.append({
            "id": vid, "label": label, "voice": label.split(",")[0],
            "audio": f"audio/voice-{vid}.mp3", "seconds": round(dur, 1),
            "wpm": scored["wpm"], "score": mt.rubric.to_100(scored["score"]),
            "criteria": scored["criteria"], "wer": wer(ref_words, words),
        })
        print(f"{vid:8s} {dur:5.1f}s {scored['wpm']:6.1f}wpm score={results[-1]['score']:5.1f} "
              f"wer={results[-1]['wer']:4.1f}%")

    scores = [r["score"] for r in results]
    (mt.DATA_DIR / "voices.json").write_text(json.dumps({
        "source": "audio/measured.mp3",
        "sts_model": STS_MODEL,
        "results": results,
        "spread": round(max(scores) - min(scores), 1),
        "method": "ElevenLabs speech to speech, then Scribe, then the same rubric and the same keywords",
    }, indent=1))
    print("spread", round(max(scores) - min(scores), 1), "wrote docs/data/voices.json")


if __name__ == "__main__":
    main()
