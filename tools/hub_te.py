import json, pathlib, sys, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

VARIANTS = [
    "ఈ ఉద్యోగానికి సంవత్సరానికి పది లక్షల నుండి పదహారు లక్షల తొంభై వేల రూపాయలు ఇస్తారు. సగటు అభ్యర్థి ఆరు లక్షల పది వేల రూపాయలు అడుగుతారు.",
    "సంవత్సరానికి పది లక్షల నుండి పదహారు లక్షల తొంభై వేల రూపాయలు. సగటు అభ్యర్థి ఆరు లక్షల పది వేలు అడుగుతారు.",
]
VOICES = ["hpp4J3VqNfWAUOO0d1Us", "EXAVITQu4vr4xnSDxMaL", "cgSgspJ2msm6clMCkdW9", "onwK4e9ZLuTAKqWW03F9"]
NEED = ["పది", "పదహారు", "తొంభై", "ఆరు"]
BAD = ["15", "50 వేల", "పదిహేను"]


def tts(text, out, voice, speed=0.95):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": speed}}).encode()
    req = urllib.request.Request(f"{mt.API}/text-to-speech/{voice}?output_format=mp3_44100_64",
        data=body, headers={"xi-api-key": mt.api_key(), "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        out.write_bytes(r.read())


best = None
for vi, text in enumerate(VARIANTS):
    for voice in VOICES:
        tmp = pathlib.Path(f"/tmp/te-{vi}-{voice[:4]}.mp3")
        tts(text, tmp, voice)
        stt = mt.scribe(tmp)
        heard = stt.get("text", "")
        need = sum(1 for w in NEED if w in heard)
        bad = [b for b in BAD if b in heard]
        print(f"v{vi} {voice[:4]} need={need}/4 bad={bad} lang={stt.get('language_code')} :: {heard[:120]}")
        score = need - 3 * len(bad)
        if best is None or score > best["score"]:
            best = {"score": score, "need": need, "bad": bad, "voice": voice, "text": text,
                    "transcript": heard, "audio": str(tmp), "detected": stt.get("language_code"),
                    "seconds": mt.audio_seconds(tmp)}
print("BEST", best["score"], best["voice"][:4], best["need"], best["bad"])
dst = mt.AUDIO_DIR / "spoken-hub-te.mp3"
dst.write_bytes(pathlib.Path(best["audio"]).read_bytes())
(mt.DATA_DIR / "hub_te.json").write_text(json.dumps(best, indent=1, ensure_ascii=False))
