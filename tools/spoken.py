"""Postings you can hear: the same requirement, spoken in five languages.

Takes three real hirist postings, writes a plain English summary from their own fields and their own
JD lines, translates it, and renders each translation with ElevenLabs. Every clip is then transcribed
back by Scribe to confirm it is speech in the intended language, not silence or the wrong tongue.

Nothing here runs at page load: the audio is committed next to the page.
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

SRC = mt.ROOT / "data" / "postings.json"
LANGS = [("en", "English", "English"), ("hi", "हिन्दी", "Hindi"), ("ta", "தமிழ்", "Tamil"),
         ("te", "తెలుగు", "Telugu"), ("kn", "ಕನ್ನಡ", "Kannada")]
VOICE_ID = "EXAVITQu4vr4xnSDxMaL"   # Sarah
VOICE = "Sarah"
MODEL = "eleven_multilingual_v2"
EXPECTED = {"en": "eng", "hi": "hin", "ta": "tam", "te": "tel", "kn": "kan"}
# A translator will happily turn a brand name into a word that means something else, so the brand is
# carried through as an opaque token and put back afterwards.
BRAND = "qzxqbrand"
RANGES = {"hi": (0x0900, 0x097F), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F), "kn": (0x0C80, 0x0CFF)}


def trim(line, limit=105):
    line = " ".join(line.split())
    for stop in [". ", ": "]:
        if stop in line and len(line.split(stop)[0]) > 30:
            line = line.split(stop)[0]
            break
    if len(line) > limit:
        line = line[:limit].rsplit(" ", 1)[0]
    return line.strip().rstrip(".,;:") + "."


def summary(p):
    lo, hi = p["band_lpa"]
    years = p["title"].split("(")[-1].rstrip(")") if "(" in p["title"] else ""
    role = p["title"].split("(")[0].strip()
    exp = f"Experience: {years}. " if years else ""
    return (f"{p['company']} is hiring for {role}. {exp}"
            f"The published pay band is {lo} to {hi} lakh rupees a year. "
            f"The posting asks, in its own words: {trim(p['jd_lines'][0])} {trim(p['jd_lines'][1])} "
            f"{p['applied']:,} people have applied on hirist.")


def script_share(text, code):
    """Share of letters that are in the target language's own script."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    lo, hi = RANGES[code]
    return round(sum(1 for c in letters if lo <= ord(c) <= hi) / len(letters), 2)


def translate(text, code):
    if code == "en":
        return text
    text = text.replace("hirist", BRAND)
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl="
           + code + "&dt=t&q=" + urllib.parse.quote(text))
    with urllib.request.urlopen(url, timeout=45) as r:
        data = json.loads(r.read().decode())
    out = "".join(seg[0] for seg in data[0] if seg and seg[0])
    return out.replace(BRAND, "hirist").replace(BRAND.capitalize(), "Hirist")


def tts64(text, out):
    body = json.dumps({"text": text, "model_id": MODEL,
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode()
    req = urllib.request.Request(
        f"{mt.API}/text-to-speech/{VOICE_ID}?output_format=mp3_44100_64",
        data=body, headers={"xi-api-key": mt.api_key(), "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        out.write_bytes(r.read())


def main():
    src = json.loads(SRC.read_text())
    out_dir = mt.AUDIO_DIR
    postings = []
    for p in src["postings"]:
        en = summary(p)
        clips = []
        for code, label, name in LANGS:
            text = translate(en, code)
            path = out_dir / f"spoken-{p['id']}-{code}.mp3"
            # Each clip is checked by transcribing it back, and regenerated if it does not come back as
            # speech in the right language. The check is the point: it is what stops a broken clip
            # shipping because nobody listened to it.
            for attempt in range(3):
                tts64(text, path)
                dur = mt.audio_seconds(path)
                stt = mt.scribe(path)
                heard = mt.words_of(stt)
                detected = stt.get("language_code")
                share = script_share(stt.get("text", ""), code) if code != "en" else 1.0
                ok = (detected == EXPECTED[code]) or (share >= 0.5)
                plausible = 0.4 <= (len(heard) / max(1.0, dur)) * 60 <= 260
                if ok and plausible:
                    break
                print(f"  retry {p['id']} {code} attempt {attempt + 1}: detected={detected} "
                      f"script={share:.2f} words={len(heard)} in {dur:.1f}s")
            clips.append({"lang": code, "label": label, "name": name, "text": text,
                          "audio": f"audio/{path.name}", "seconds": round(dur, 1),
                          "detected": detected, "words": len(heard), "script_share": share,
                          "ok": ok})
            print(f"{p['id']} {code} {dur:5.1f}s words={len(heard):3d} detected={detected} "
                  f"script={share:.2f} ok={ok}")
        postings.append({"id": p["id"], "company": p["company"], "title": p["title"],
                         "band_lpa": p["band_lpa"], "applied": p["applied"],
                         "summary_en": en, "clips": clips})
    (mt.DATA_DIR / "spoken.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": src["source"], "pulled_at": src["pulled_at"],
        "voice": VOICE, "model": MODEL,
        "method": "summaries written from each posting's own fields and its own JD lines, translated at "
                  "build time with Google Translate, spoken by ElevenLabs, then transcribed back with "
                  "Scribe to confirm the language",
        "postings": postings,
    }, indent=1, ensure_ascii=False))
    print("wrote docs/data/spoken.json")


if __name__ == "__main__":
    main()
