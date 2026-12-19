"""Telugu and Kannada again: decimals get mangled, so the money is said the way people say it,
16 lakh 90 thousand instead of 16.9 lakh."""
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

VARIANTS = {
    "te": [
        "ఈ ఉద్యోగానికి సంవత్సరానికి పది లక్షల నుండి పదహారు లక్షల తొంభై వేల రూపాయలు ఇస్తారు. సగటు అభ్యర్థి ఆరు లక్షల పది వేలు అడుగుతారు.",
        "ఈ పనికి సంవత్సరానికి పది లక్షల నుండి పదహారు లక్షల తొంభై వేల వరకు ఇస్తారు. సగటు అభ్యర్థి ఆరు లక్షల పది వేలు అడుగుతారు.",
    ],
    "kn": [
        "ಈ ಹುದ್ದೆಗೆ ವರ್ಷಕ್ಕೆ ಹತ್ತು ಲಕ್ಷದಿಂದ ಹದಿನಾರು ಲಕ್ಷ ತೊಂಬತ್ತು ಸಾವಿರ ರೂಪಾಯಿ ಸಂಬಳ ನೀಡುತ್ತಾರೆ. ಸರಾಸರಿ ಅಭ್ಯರ್ಥಿ ಆರು ಲಕ್ಷ ಹತ್ತು ಸಾವಿರ ಕೇಳುತ್ತಾರೆ.",
        "ಈ ಕೆಲಸಕ್ಕೆ ವರ್ಷಕ್ಕೆ ಹತ್ತು ಲಕ್ಷದಿಂದ ಹದಿನಾರು ಲಕ್ಷ ತೊಂಬತ್ತು ಸಾವಿರ ರೂಪಾಯಿ ಕೊಡುತ್ತಾರೆ. ಸರಾಸರಿ ಅಭ್ಯರ್ಥಿ ಆರು ಲಕ್ಷ ಹತ್ತು ಸಾವಿರ ಕೇಳುತ್ತಾರೆ.",
    ],
}
VOICES = ["EXAVITQu4vr4xnSDxMaL", "hpp4J3VqNfWAUOO0d1Us", "pFZP5JQG7iQjIQuC4Bku"]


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
            tmp = pathlib.Path(f"/tmp/hub3-{lang}-{vi}-{voice[:4]}.mp3")
            tts64(text, tmp, voice)
            stt = mt.scribe(tmp)
            heard = stt.get("text", "")
            print(f"{lang} v{vi} {voice[:4]} lang={stt.get('language_code')} :: {heard[:130]}")
            score = sum(1 for w in (["లక్ష", "వేల", "పదహారు", "ఆరు", "పది"] if lang == "te"
                                    else ["ಲಕ್ಷ", "ಸಾವಿರ", "ಹದಿನಾರು", "ಆರು", "ಹತ್ತು"]) if w in heard)
            if lang not in best or score > best[lang]["score"]:
                best[lang] = {"score": score, "voice": voice, "text": text, "transcript": heard,
                              "audio": str(tmp), "detected": stt.get("language_code"),
                              "seconds": mt.audio_seconds(tmp)}
for lang, b in best.items():
    dst = mt.AUDIO_DIR / f"spoken-hub-{lang}.mp3"
    dst.write_bytes(pathlib.Path(b["audio"]).read_bytes())
    print(f"chose {lang}: score={b['score']} voice={b['voice'][:4]} {b['seconds']}s")
(mt.DATA_DIR / "hub_clips_best.json").write_text(json.dumps(best, indent=1, ensure_ascii=False))
