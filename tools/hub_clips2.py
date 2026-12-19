"""Retry the three hard languages with the numbers spoken as words, and pick the best take."""
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

VARIANTS = {
    "ta": [
        "இந்தப் பதவிக்கு ஆண்டுக்கு பத்து முதல் பதினாறு புள்ளி ஒன்பது லட்சம் ரூபாய் வழங்கப்படுகிறது. சராசரி விண்ணப்பதாரர் ஆறு புள்ளி ஒன்று லட்சம் கேட்கிறார்.",
        "இந்த வேலைக்கு வருடத்திற்கு பத்து முதல் பதினாறு புள்ளி ஒன்பது லட்சம் ரூபாய் தருகிறார்கள். சராசரி விண்ணப்பதாரர் ஆறு புள்ளி ஒன்று லட்சம் கேட்கிறார்.",
    ],
    "te": [
        "ఈ ఉద్యోగానికి సంవత్సరానికి పది నుండి పదహారు పాయింట్ తొమ్మిది లక్షల రూపాయలు ఇస్తారు. సగటు అభ్యర్థి ఆరు పాయింట్ ఒకటి లక్షలు అడుగుతారు.",
        "ఈ పనికి సంవత్సరానికి పది నుండి పదహారు పాయింట్ తొమ్మిది లక్షలు చెల్లిస్తారు. సగటు అభ్యర్థి ఆరు పాయింట్ ఒకటి లక్షలు అడుగుతారు.",
    ],
    "kn": [
        "ಈ ಹುದ್ದೆಗೆ ವರ್ಷಕ್ಕೆ ಹತ್ತು ರಿಂದ ಹದಿನಾರು ಪಾಯಿಂಟ್ ಒಂಬತ್ತು ಲಕ್ಷ ರೂಪಾಯಿ ಸಂಬಳ ನೀಡುತ್ತಾರೆ. ಸರಾಸರಿ ಅಭ್ಯರ್ಥಿ ಆರು ಪಾಯಿಂಟ್ ಒಂದು ಲಕ್ಷ ಕೇಳುತ್ತಾರೆ.",
        "ಈ ಕೆಲಸಕ್ಕೆ ವರ್ಷಕ್ಕೆ ಹತ್ತು ರಿಂದ ಹದಿನಾರು ಪಾಯಿಂಟ್ ಒಂಬತ್ತು ಲಕ್ಷ ರೂಪಾಯಿ ಕೊಡುತ್ತಾರೆ. ಸರಾಸರಿ ಅಭ್ಯರ್ಥಿ ಆರು ಪಾಯಿಂಟ್ ಒಂದು ಲಕ್ಷ ಕೇಳುತ್ತಾರೆ.",
    ],
}
VOICES = ["EXAVITQu4vr4xnSDxMaL", "hpp4J3VqNfWAUOO0d1Us"]
MARKERS = {
    "ta": ["பத்து", "பதினாறு", "ஆறு", "16", "10", "6"],
    "te": ["పది", "పదహారు", "ఆరు", "16", "10", "6"],
    "kn": ["ಹತ್ತು", "ಹದಿನಾರು", "ಆರು", "16", "10", "6"],
}


def tts64(text, out, voice):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode()
    req = urllib.request.Request(
        f"{mt.API}/text-to-speech/{voice}?output_format=mp3_44100_64",
        data=body, headers={"xi-api-key": mt.api_key(), "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        out.write_bytes(r.read())


best = {}
for lang, variants in VARIANTS.items():
    for vi, text in enumerate(variants):
        for voice in VOICES:
            tmp = pathlib.Path(f"/tmp/hub-{lang}-{vi}-{voice[:4]}.mp3")
            tts64(text, tmp, voice)
            stt = mt.scribe(tmp)
            heard = stt.get("text", "")
            hits = sum(1 for m in MARKERS[lang] if m in heard)
            print(f"{lang} v{vi} {voice[:4]} hits={hits} lang={stt.get('language_code')} :: {heard[:110]}")
            if lang not in best or hits > best[lang]["hits"]:
                best[lang] = {"hits": hits, "voice": voice, "text": text, "transcript": heard,
                              "audio": str(tmp), "detected": stt.get("language_code"),
                              "seconds": mt.audio_seconds(tmp)}
for lang, b in best.items():
    dst = mt.AUDIO_DIR / f"spoken-hub-{lang}.mp3"
    dst.write_bytes(pathlib.Path(b["audio"]).read_bytes())
    print(f"chose {lang}: hits={b['hits']} voice={b['voice'][:4]} -> {dst}")
(mt.DATA_DIR / "hub_clips_best.json").write_text(json.dumps(best, indent=1, ensure_ascii=False))
