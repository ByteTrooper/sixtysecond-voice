"""Generate the takes, transcribe them with ElevenLabs Scribe, score them, write data/takes.json.

Run from the repo root:  python3 tools/make_takes.py

The API key is read from the sandbox vault file and never printed, logged or written
into the repo. Everything this script produces that ships is audio plus JSON.
"""
import json
import mimetypes
import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rubric  # the published rubric, copied verbatim from the sixtysecond repo

KEY_FILE = os.environ.get("ELEVENLABS_KEY_FILE", "/home/sandbox/.vault/elevenlabs-api-key-b1800e/password")
API = "https://api.elevenlabs.io/v1"
AUDIO_DIR = ROOT / "docs" / "audio"
DATA_DIR = ROOT / "docs" / "data"
FFMPEG = "/opt/instinct/media/bin/ffmpeg"

TTS_MODEL = "eleven_multilingual_v2"
STT_MODEL = "scribe_v1"

QUESTION = {
    "text": "Where does your voice pipeline lose the most latency, and what did you change about it?",
    "family": "voice",
    "source": "sixtysecond questions.py, voice family",
    "keywords": ["latency", "token", "retrieval", "cache"],
}

MAIN_SCRIPT = (
    "Last year I shipped a voice agent that answered customer calls in three languages. "
    "End to end latency on English was 2.1 seconds and the client was two weeks from walking. "
    "I profiled the turn and found the knowledge base lookup was blocking the first token, so I moved "
    "retrieval off the critical path and cached the top intents. "
    "That took time to first token from 2.13 seconds to 0.87, and end to end on live calls dropped to "
    "about 1.1 seconds. "
    "Then I built a 212 turn evaluation set from 75 real call logs, so regressions showed up before the "
    "client heard them. We caught two that way. "
    "If I did it again I would measure per language quality from day one, because Hindi and Telugu never "
    "behaved like English. "
    "The cost was two days of work and a cache we now have to keep warm, and I would pay that again."
)

WEAK_SCRIPT = (
    "Um, so yeah, there was this project where, like, the system was kind of slow, you know? "
    "And everyone was basically complaining about it. So I, um, I looked into it and I changed some stuff "
    "in the backend, and it got better. Like, much better, honestly. "
    "I also worked with the team and we kind of figured out what was wrong. I think it went well overall. "
    "It was a good learning experience for me. Yeah, that is basically it."
)

TAKES = [
    {"id": "measured", "label": "Measured, natural pace", "voice": "Eric", "voice_id": "cjVigY5qzO86Huf0OWal",
     "speed": 1.0, "target_wpm": 152, "script": "main", "kind": "synthetic"},
    {"id": "rushed", "label": "Rushed, the same words at speed", "voice": "Charlie", "voice_id": "IKne3meq5aSn9XLyUdCD",
     "speed": 1.2, "target_wpm": 232, "script": "main", "kind": "synthetic"},
    {"id": "rambling", "label": "Rambling, no specifics", "voice": "Roger", "voice_id": "CwhRBWXzGAHq8TQ4Fs17",
     "speed": 1.0, "target_wpm": 150, "script": "weak", "kind": "synthetic"},
]

SCRIPTS = {"main": MAIN_SCRIPT, "weak": WEAK_SCRIPT}


def api_key():
    return pathlib.Path(KEY_FILE).read_text().strip()


def subscription():
    req = urllib.request.Request(f"{API}/user/subscription", headers={"xi-api-key": api_key()})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read().decode())
    return {"tier": d.get("tier"), "character_count": d.get("character_count"),
            "character_limit": d.get("character_limit")}


def tts(text, voice_id, speed, out_path):
    body = json.dumps({
        "text": text,
        "model_id": TTS_MODEL,
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.75, "speed": speed},
    }).encode()
    req = urllib.request.Request(
        f"{API}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
        data=body,
        headers={"xi-api-key": api_key(), "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        out_path.write_bytes(r.read())
    return out_path.stat().st_size


def atempo(src, dst, factor):
    if abs(factor - 1.0) < 1e-6:
        if src != dst:
            dst.write_bytes(src.read_bytes())
        return
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-filter:a", f"atempo={factor}",
                    "-b:a", "128k", str(dst)], check=True)


def scribe(path):
    boundary = "----voiceproof" + uuid.uuid4().hex
    parts = []
    for name, value in (("model_id", STT_MODEL), ("timestamps_granularity", "word")):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode())
    ctype = mimetypes.guess_type(path.name)[0] or "audio/mpeg"
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
        f"Content-Type: {ctype}\r\n\r\n".encode() + path.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{API}/speech-to-text",
        data=b"".join(parts),
        headers={"xi-api-key": api_key(), "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode())


def words_of(stt):
    """Only the spoken words, in order, each with start and end. Spacing entries are dropped."""
    out = []
    for w in stt.get("words", []):
        if w.get("type") == "word" and w.get("text", "").strip():
            out.append({"t": w["text"].strip(), "s": round(float(w["start"]), 2), "e": round(float(w["end"]), 2)})
    return out


def joined(words):
    """Lowercased transcript plus, for each character position, the index of the word it came from."""
    text = ""
    owner = []
    for i, w in enumerate(words):
        piece = w["t"].lower()
        if text:
            text += " "
            owner.append(owner[-1] if owner else 0)
        text += piece
        owner.extend([i] * len(piece))
    return text, owner


def find(words, phrase):
    text, owner = joined(words)
    m = re.search(r"\b" + re.escape(phrase.lower()) + r"\w*", text)
    if not m:
        return None
    idx = owner[m.start()]
    return {"phrase": phrase, "at": words[idx]["s"], "word": idx}


def delivery(words, duration):
    spoken = len(words)
    first, last = (words[0]["s"], words[-1]["e"]) if words else (0, 0)
    span = max(0.01, last - first)
    wpm = round(spoken / (span / 60.0), 1)

    text, owner = joined(words)
    fillers = []
    for f in rubric.FILLERS:
        for m in re.finditer(r"\b" + re.escape(f) + r"\b", text):
            fillers.append({"word": f, "at": words[owner[m.start()]]["s"]})
    fillers.sort(key=lambda x: x["at"])

    gaps = []
    for a, b in zip(words, words[1:]):
        gap = b["s"] - a["e"]
        if gap > 0.35:
            gaps.append({"start": round(a["e"], 2), "end": round(b["s"], 2), "len": round(gap, 2),
                         "after": a["t"]})
    gaps.sort(key=lambda g: g["len"], reverse=True)

    return {
        "words": spoken,
        "spoken_seconds": round(span, 1),
        "audio_seconds": round(duration, 1),
        "wpm": wpm,
        "fillers": fillers,
        "filler_rate": round(100.0 * len(fillers) / max(1, spoken), 1),
        "longest_pauses": gaps[:3],
        "pauses_over_1s": sum(1 for g in gaps if g["len"] >= 1.0),
    }


def audio_seconds(path):
    out = subprocess.run([FFMPEG, "-i", str(path), "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", out)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def evidence(words, criteria, text):
    """The line and timestamp behind each criterion, so the score can be heard, not just read."""
    low = text.lower()
    ev = {}

    hits = []
    for k in QUESTION["keywords"]:
        h = find(words, k)
        if h:
            hits.append(h)
    ev["coverage"] = {
        "hits": hits,
        "missing": [k for k in QUESTION["keywords"] if not any(h["phrase"] == k for h in hits)],
    }

    nums = []
    for m in re.finditer(r"\b\d+(?:\.\d+)?\b", text):
        idx = m.start()
        frag = text[idx:idx + 24]
        nums.append({"text": m.group(0), "at": find_at_char(words, text, idx)})
    ev["specificity"] = {"numbers": nums}

    strong = [m for m in rubric.STRONG_MARKERS if m in low]
    ev["structure"] = {"strong": strong[:3], "strong_at": [find(words, s.strip()) for s in strong[:3]]}

    ev["pace"] = {"wpm": None}
    ev["length"] = {"words": len(words)}
    return ev


def find_at_char(words, text, char_index):
    """Timestamp for a character offset in the joined lowercase text."""
    _, owner = joined(words)
    if char_index >= len(owner):
        return words[-1]["s"] if words else 0
    return words[owner[char_index]]["s"]


def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    takes_out = []
    for spec in TAKES:
        raw = AUDIO_DIR / f".{spec['id']}-raw.mp3"
        final = AUDIO_DIR / f"{spec['id']}.mp3"
        size = tts(SCRIPTS[spec["script"]], spec["voice_id"], spec["speed"], raw)
        # Pass 1 measures the take as generated, so the only thing that changes between two
        # readings of the same script is pace, and it changes to a stated number.
        first = words_of(scribe(raw))
        span1 = max(0.1, first[-1]["e"] - first[0]["s"])
        measured_wpm = len(first) / (span1 / 60.0)
        factor = round(spec["target_wpm"] / measured_wpm, 3)
        factor = max(0.7, min(1.3, factor))
        atempo(raw, final, factor)
        raw.unlink(missing_ok=True)
        dur = audio_seconds(final)
        stt = scribe(final)
        words = words_of(stt)
        text = " ".join(w["t"] for w in words)
        span = max(0.1, words[-1]["e"] - words[0]["s"]) if words else dur
        scored = rubric.score_answer(text, QUESTION["keywords"], span)
        ev = evidence(words, scored["criteria"], text)
        ev["pace"]["wpm"] = scored["wpm"]
        ev["length"]["words"] = scored["words"]
        score_100 = rubric.to_100(scored["score"])
        verdict = "advance" if score_100 >= 70 else ("hold" if score_100 >= 50 else "reject")
        takes_out.append({
            "id": spec["id"],
            "label": spec["label"],
            "kind": spec["kind"],
            "voice": spec["voice"],
            "voice_id": spec["voice_id"],
            "model": TTS_MODEL,
            "speed": spec["speed"],
            "target_wpm": spec["target_wpm"],
            "tempo_applied": factor,
            "script": SCRIPTS[spec["script"]],
            "audio": f"audio/{spec['id']}.mp3",
            "bytes": final.stat().st_size,
            "audio_seconds": dur,
            "language": stt.get("language_code"),
            "text": text,
            "words": words,
            "delivery": delivery(words, dur),
            "rubric": {"criteria": scored["criteria"], "weights": rubric.WEIGHTS,
                       "score_0_5": scored["score"], "score_100": score_100, "verdict": verdict},
            "evidence": ev,
        })
        print(f"{spec['id']:10s} {dur:6.1f}s {scored['words']:4d}w {scored['wpm']:6.1f}wpm "
              f"filler_rate={scored['filler_rate']:4.1f} "
              f"score={score_100:5.1f} {verdict:8s} {size/1024:.0f}KB")

    sub = subscription()
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "credits": sub,
        "generated_started": started,
        "question": QUESTION,
        "method": {
            "tts_model": TTS_MODEL,
            "stt_model": STT_MODEL,
            "stt": "ElevenLabs Scribe v1, word-level timestamps",
            "rubric": "sixtysecond rubric.py, copied verbatim (MIT)",
            "runtime_calls": 0,
            "placeholder": all(t["kind"] == "synthetic" for t in takes_out),
        },
        "takes": takes_out,
    }
    (DATA_DIR / "takes.json").write_text(json.dumps(payload, indent=1))
    print("wrote", DATA_DIR / "takes.json", f"{len(json.dumps(payload))/1024:.0f}KB")


if __name__ == "__main__":
    main()
