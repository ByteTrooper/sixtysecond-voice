"""Four short clips of one exact line, for the hub. Checked by transcribing each back."""
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

LINES = {
    "hi": "यह भूमिका सालाना 10 से 16.9 लाख रुपये देती है। औसत उम्मीदवार 6.1 लाख मांगता है।",
    "ta": "இந்தப் பதவிக்கு ஆண்டுக்கு 10 முதல் 16.9 லட்சம் ரூபாய் வழங்கப்படுகிறது. சராசரி விண்ணப்பதாரர் 6.1 லட்சம் கேட்கிறார்.",
    "te": "ఈ పాత్రకు సంవత్సరానికి 10 నుండి 16.9 లక్షల రూపాయలు చెల్లిస్తారు. సగటు అభ్యర్థి 6.1 లక్షలు అడుగుతారు.",
    "kn": "ಈ ಹುದ್ದೆಗೆ ವರ್ಷಕ್ಕೆ 10 ರಿಂದ 16.9 ಲಕ್ಷ ರೂಪಾಯಿ ಸಂಬಳ ನೀಡಲಾಗುತ್ತದೆ. ಸರಾಸರಿ ಅಭ್ಯರ್ಥಿ 6.1 ಲಕ್ಷ ಕೇಳುತ್ತಾರೆ.",
}
VOICE = "EXAVITQu4vr4xnSDxMaL"   # Sarah


def tts64(text, out):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode()
    req = urllib.request.Request(
        f"{mt.API}/text-to-speech/{VOICE}?output_format=mp3_44100_64",
        data=body, headers={"xi-api-key": mt.api_key(), "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        out.write_bytes(r.read())


out = []
for lang, text in LINES.items():
    path = mt.AUDIO_DIR / f"spoken-hub-{lang}.mp3"
    tts64(text, path)
    dur = mt.audio_seconds(path)
    stt = mt.scribe(path)
    heard = stt.get("text", "")
    print(f"{lang}: {dur:.1f}s detected={stt.get('language_code')} prob={stt.get('language_probability'):.2f}")
    print(f"   said:  {text}")
    print(f"   heard: {heard}")
    out.append({"lang": lang, "audio": str(path), "seconds": round(dur, 1),
                "detected": stt.get("language_code"), "probability": stt.get("language_probability"),
                "text": text, "transcript": heard})
(mt.DATA_DIR / "hub_clips.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
