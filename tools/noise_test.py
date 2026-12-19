"""Does Scribe survive a phone recording in a room?

Mixes the measured take with pink noise at two measured signal-to-noise ratios, transcribes each
mix, and reports word error rate against the clean transcript. Writes docs/data/noise.json.
"""
import difflib
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_takes as mt

SRC = mt.AUDIO_DIR / "measured.mp3"
TARGETS = [(5, "busy cafe"), (0, "loud room"), (-5, "worse than the speaker")]


def rms_db(path):
    out = subprocess.run([mt.FFMPEG, "-i", str(path), "-af", "astats=metadata=1:reset=0", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    tail = out.split("Overall", 1)[-1]
    m = re.search(r"RMS level dB:\s*(-?\d+(?:\.\d+)?)", tail)
    return float(m.group(1))


def pink_noise(duration, amplitude, out):
    subprocess.run([mt.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", f"anoisesrc=color=pink:amplitude={amplitude}:duration={duration}:seed=7",
                    "-ac", "1", "-ar", "44100", str(out)], check=True)
    return rms_db(out)


def mix(speech, noise, out):
    subprocess.run([mt.FFMPEG, "-y", "-loglevel", "error", "-i", str(speech), "-i", str(noise),
                    "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0",
                    "-ac", "1", "-b:a", "128k", str(out)], check=True)


def words_of_audio(path):
    return [w["t"].lower() for w in mt.words_of(mt.scribe(path))]


def wer(ref, hyp):
    sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
    errors = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            errors += max(i2 - i1, j2 - j1)
    return round(100.0 * errors / max(1, len(ref)), 1)


def main():
    dur = mt.audio_seconds(SRC)
    speech = rms_db(SRC)
    clean = [w["t"].lower() for w in mt.words_of(mt.scribe(SRC))]
    results = [{"label": "clean", "snr_db": None, "audio": "audio/measured.mp3",
                "words": len(clean), "wer": 0.0, "note": "the take as generated"}]
    for target, name in TARGETS:
        noise = pathlib.Path("/tmp/noise.wav")
        amp = 0.05
        for _ in range(3):
            n = pink_noise(dur + 2, amp, noise)
            if abs((speech - n) - target) < 0.6:
                break
            amp = amp * (10 ** ((speech - target - n) / 20.0))
        snr = round(speech - rms_db(noise), 1)
        out = mt.AUDIO_DIR / f"noisy-{target}db.mp3"
        mix(SRC, noise, out)
        heard = words_of_audio(out)
        results.append({"label": name, "snr_db": snr, "audio": f"audio/noisy-{target}db.mp3",
                        "words": len(heard), "wer": wer(clean, heard),
                        "note": f"pink noise mixed at {snr} dB signal to noise"})
        print(f"{name:12s} snr={snr:5.1f}dB words={len(heard):4d} wer={results[-1]['wer']:5.1f}%")
    (mt.DATA_DIR / "noise.json").write_text(json.dumps({
        "source": "audio/measured.mp3", "reference_words": len(clean), "results": results,
        "method": "pink noise mixed with ffmpeg, SNR measured with astats, WER by edit distance "
                  "against the clean Scribe transcript",
    }, indent=1))
    print("wrote docs/data/noise.json")


if __name__ == "__main__":
    main()
