"""Regenerate the three Kannada clips with every number spoken as a Kannada word, and check each twice."""
import json, pathlib, sys, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

TEXTS = {
    87170: ("ಸೆಲಾವರ್ಸ್ ಡೇಟಾ ಎಸ್‌ಕ್ಯೂಎಲ್ ಮತ್ತು ಪೈಥಾನ್‌ಗಾಗಿ ನೇಮಕ ಮಾಡುತ್ತಿದೆ. ಅನುಭವ ಒಂದರಿಂದ ಹದಿನಾರು ವರ್ಷಗಳು. "
            "ಪ್ರಕಟಿಸಿದ ವೇತನ ಬ್ಯಾಂಡ್ ವರ್ಷಕ್ಕೆ ಎಂಟು ಲಕ್ಷದಿಂದ ಎಂಬತ್ತನಾಲ್ಕು ಲಕ್ಷ ರೂಪಾಯಿ. ಪೋಸ್ಟಿಂಗ್ ತನ್ನದೇ ಮಾತಿನಲ್ಲಿ "
            "ಹೇಳುವುದು: ಕೆಪಿಐಗಳನ್ನು ವ್ಯಾಖ್ಯಾನಿಸುವುದು, ಮತ್ತು ಪೈಥಾನ್ ಹಾಗೂ ಎಸ್‌ಕ್ಯೂಎಲ್‌ನಲ್ಲಿ ಪರಿಣತಿ. "
            "ಸಾವಿರದ ಏಳು ನೂರ ಇಪ್ಪತ್ತೊಂಬ್ಬರು ಜನ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ್ದಾರೆ.",
            ["ಎಂಟು", "ಎಂಬತ್ತನಾಲ್ಕು"]),
    123984: ("ಮ್ಯಾಗ್ನಾಟೆಕ್ ಗ್ರೂಪ್ ಪೈಥಾನ್, ಜಾಂಗೋ ಮತ್ತು ಫ್ಲಾಸ್ಕ್‌ಗಾಗಿ ಸಾಫ್ಟ್‌ವೇರ್ ಡೆವಲಪರ್ ನೇಮಕ ಮಾಡುತ್ತಿದೆ. "
             "ಅನುಭವ ಒಂದರಿಂದ ಮೂರು ವರ್ಷಗಳು. ಪ್ರಕಟಿಸಿದ ವೇತನ ಬ್ಯಾಂಡ್ ವರ್ಷಕ್ಕೆ ಏಳು ಲಕ್ಷದಿಂದ ಹತ್ತು ಲಕ್ಷ ರೂಪಾಯಿ. "
             "ಪೋಸ್ಟಿಂಗ್ ತನ್ನದೇ ಮಾತಿನಲ್ಲಿ ಹೇಳುವುದು: ಸಾಫ್ಟ್‌ವೇರ್ ವಿನ್ಯಾಸ, ಅಭಿವೃದ್ಧಿ, ಪರೀಕ್ಷೆ ಮತ್ತು ದಾಖಲೀಕರಣದ "
             "ಉತ್ತಮ ಅಭ್ಯಾಸಗಳನ್ನು ಅನುಸರಿಸುವುದು. ಒಂದು ಸಾವಿರದ ಐದು ನೂರ ಮೂವತ್ತಮೂರು ಜನ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ್ದಾರೆ.",
             ["ಏಳು", "ಹತ್ತು"]),
    122577: ("ಪಾರಿಪಥ್ ಡೀಪ್ ಲರ್ನಿಂಗ್ ಎಂಜಿನಿಯರ್ ನೇಮಕ ಮಾಡುತ್ತಿದೆ. ಅನುಭವ ಸೊನ್ನೆಯಿಂದ ನಾಲ್ಕು ವರ್ಷಗಳು. "
             "ಪ್ರಕಟಿಸಿದ ವೇತನ ಬ್ಯಾಂಡ್ ವರ್ಷಕ್ಕೆ ಹದಿಮೂರರಿಂದ ಮೂವತ್ತಮೂರು ಲಕ್ಷ ರೂಪಾಯಿ. ಪೋಸ್ಟಿಂಗ್ ತನ್ನದೇ ಮಾತಿನಲ್ಲಿ "
             "ಹೇಳುವುದು: ವಿನ್ಯಾಸ, ತರಬೇತಿ, ನಿಯೋಜನೆ ಮತ್ತು ಪುನರಾವರ್ತನೆ ಸೇರಿದಂತೆ ವ್ಯವಸ್ಥೆಯನ್ನು ತುದಿಯಿಂದ "
             "ತುದಿಗೆ ನೋಡಿಕೊಳ್ಳುವುದು. ಒಂದು ಸಾವಿರದ ನಾಲ್ಕು ನೂರ ಇಪ್ಪತ್ತೆರಡು ಜನ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ್ದಾರೆ.",
             ["ಹದಿಮೂರ", "ಮೂವತ್ತಮೂರು"]),
}
VOICES = ["EXAVITQu4vr4xnSDxMaL", "hpp4J3VqNfWAUOO0d1Us"]


def tts(text, out, voice):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": 0.95}}).encode()
    req = urllib.request.Request(f"{mt.API}/text-to-speech/{voice}?output_format=mp3_44100_64",
        data=body, headers={"xi-api-key": mt.api_key(), "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        out.write_bytes(r.read())


results = {}
for pid, (text, need) in TEXTS.items():
    for voice in VOICES:
        tmp = pathlib.Path(f"/tmp/knfix-{pid}-{voice[:4]}.mp3")
        tts(text, tmp, voice)
        runs = []
        for _ in range(2):
            stt = mt.scribe(tmp)
            runs.append((stt.get("language_code"), stt.get("language_probability"), stt.get("text", "")))
        ok = all(r[0] == "kan" and all(n in r[2] for n in need) for r in runs)
        print(f"{pid} {voice[:4]} pass={ok}")
        for i, r in enumerate(runs, 1):
            print(f"   run{i} {r[0]} {r[1]:.2f}: {r[2][:120]}")
        if ok:
            results[pid] = {"voice": voice, "text": text, "audio": str(tmp),
                            "seconds": mt.audio_seconds(tmp), "transcript": runs[0][2],
                            "detected": runs[0][0], "runs": [r[2] for r in runs]}
            break
print("passed:", sorted(results))
(mt.DATA_DIR / "kn_fix.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
