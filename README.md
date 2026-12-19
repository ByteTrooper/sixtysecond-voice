# sixtysecond voice

A 60 second voice screen where the answer is **audio**: ElevenLabs Scribe transcribes it with word
timings, the published sixtysecond rubric scores that transcript, and every score on the page links to
the second of audio that produced it.

Live: https://bytetrooper.github.io/sixtysecond-voice/

## What is real, and what is a placeholder

Real: the audio, the transcript, the word timings, the scores, the page.
Placeholder: **the speaker**. No candidate recording existed when this was built, so the three takes are
ElevenLabs voices reading fixed scripts. Each card says `synthetic voice`, and the page carries a banner
that disappears once a real take is added.

Nothing is invented. There is no hand-written transcript and no hand-set score anywhere in this repo:
`docs/data/takes.json` is produced by running Scribe over `docs/audio/*.mp3`, and `docs/index.html` is
rendered from that JSON.

## The three takes

| take | voice | pace | score | why |
| --- | --- | --- | --- | --- |
| measured | Eric, 152 wpm | inside the 110 to 170 band | 96.0 | loses only on length: 147 words against an ideal 40 to 120 |
| rushed | Charlie, 232 wpm | 80 wpm faster, same 147 words | 85.4 | pace drops to 1.5 and costs 10.6 points |
| rambling | Roger, 150 wpm | fine pace, nothing in it | 32.4 | zero numbers, no keyword from the question, 6.2 fillers per 100 words |

The first two are the same script at two stated speeds, so the only thing that changes between them is
pace. That is the argument the page makes: delivery is not a style preference, it is a score.

## The second page: postings you can hear

`docs/spoken.html` takes three real hirist postings and reads each one out in English, Hindi, Tamil,
Telugu and Kannada. Every clip is transcribed back with Scribe and checked for the right language and a
plausible speaking rate; a clip that never passes is left off the page rather than shipped broken. The
translation is machine translation at build time and the page says so.

```
python3 tools/spoken.py        # summaries -> translation -> TTS -> Scribe check -> docs/data/spoken.json
python3 tools/build_spoken.py  # -> docs/spoken.html
```

## The checks on the first page

- `tools/noise_test.py`: pink noise at measured signal-to-noise ratios, re-transcribed, word error rate.
- `tools/accent_test.py`: speech to speech into three other voices, re-transcribed, re-scored. Four
  voices, one score.
- `tools/coach_test.py`: the rushed take re-read at a passing pace, to separate delivery from content.

## How it is built

```
python3 tools/make_takes.py   # TTS -> ffmpeg tempo -> Scribe -> rubric -> docs/data/takes.json
python3 tools/build.py        # docs/data/takes.json -> docs/index.html (JSON inlined)
python3 tools/add_take.py X   # add a real recording as the "real" take, then rebuild
python3 -m unittest discover -s tests
```

- ElevenLabs text to speech, `eleven_multilingual_v2`, for the synthetic takes.
- ElevenLabs Scribe v1, `timestamps_granularity=word`, for every transcript, synthetic or real.
- ffmpeg `atempo` normalises each synthetic take to a stated words per minute, recorded in the JSON
  (`tempo_applied`) and printed on the card. A real recording is never retimed.
- The rubric is `rubric.py` from the sixtysecond repo, copied verbatim (MIT). Filler rate is measured
  and shown but is not one of the five weighted criteria, because the published rubric does not weight it.

## No key, no model call at page load

The API key is read from a vault file at build time and never written into the repo, the page or a
commit. `tests/test_rubric.py` fails if `xi-api-key`, the API host, `fetch(` or `XMLHttpRequest` appears
in the built page. The page is one HTML file with the JSON inlined and the mp3s beside it, so it works
from a local copy with the wifi off.

## Licence

MIT. The rubric and its verdict bands come from [sixtysecond](https://github.com/ByteTrooper/sixtysecond).
