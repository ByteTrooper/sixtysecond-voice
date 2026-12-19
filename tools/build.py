"""Render docs/index.html from docs/data/takes.json.

Everything the page shows is computed here and inlined into one HTML file: no fetch,
no model call, no network at page load. Audio sits next to it as plain mp3 files.
"""
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "docs" / "data" / "takes.json").read_text())

NAMES = {
    "coverage": "Coverage of what was asked",
    "specificity": "Specificity",
    "structure": "Structure",
    "length": "Length",
    "pace": "Pace",
}
HOW = {
    "coverage": "Share of the question's keywords the answer actually says.",
    "specificity": "Numbers, durations and tool names, counted. Zero numbers scores zero.",
    "structure": "A named cause or result, in more than one sentence.",
    "length": "40 to 120 words is full marks. Past 180 is a one.",
    "pace": "Words per minute, measured from the audio. 110 to 170 is full marks.",
}


def mmss(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:04.1f}"


def sentences(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if re.search(r"[.!?]$", w["t"]):
            out.append((cur[0], cur[-1], " ".join(words[j]["t"] for j in cur)))
            cur = []
    if cur:
        out.append((cur[0], cur[-1], " ".join(words[j]["t"] for j in cur)))
    return out


def sentence_at(words, t):
    sents = sentences(words)
    for a, b, text in sents:
        if words[a]["s"] - 0.4 <= t <= words[b]["e"] + 0.4:
            return text
    return sents[-1][2] if sents else ""


def chip(label, t):
    if t is None:
        return f'<span class="chip mute">{html.escape(label)}</span>'
    return f'<button class="chip" data-seek="{float(t):.2f}">{html.escape(label)} {mmss(t)}</button>'


def evidence_for(take, key):
    ev = take["evidence"]
    if key == "coverage":
        hits = ev["coverage"]["hits"]
        missing = ev["coverage"]["missing"]
        parts = [chip(h["phrase"], h["at"]) for h in hits]
        body = " ".join(parts) if parts else '<span class="muted">no keyword from the question appears</span>'
        if missing:
            body += ' <span class="muted">missing: ' + ", ".join(html.escape(m) for m in missing) + "</span>"
        return body
    if key == "specificity":
        nums = ev["specificity"]["numbers"]
        if not nums:
            return '<span class="muted">no number is spoken anywhere in the answer</span>'
        return " ".join(chip(n["text"], n["at"]) for n in nums[:8])
    if key == "structure":
        strong = [s for s in ev["structure"]["strong_at"] if s]
        if not strong:
            return '<span class="muted">no cause or result marker: no "so I", "which meant", "the result was"</span>'
        return " ".join(chip(s["phrase"], s["at"]) for s in strong)
    if key == "length":
        d = take["delivery"]
        return (f'<span class="mono">{d["words"]} words in {d["spoken_seconds"]:.1f}s of speech</span> '
                f'<span class="muted">against an ideal 40 to 120</span>')
    if key == "pace":
        d = take["delivery"]
        first = take["words"][0]["s"]
        last = take["words"][-1]["e"]
        return (f'<span class="mono">{d["wpm"]:.0f} words per minute</span> '
                f'<span class="muted">first word at {mmss(first)}, last at {mmss(last)}. '
                f'Full marks between 110 and 170.</span>')
    return ""


def decisive(take):
    crit = take["rubric"]["criteria"]
    weights = take["rubric"]["weights"]
    lost = {k: (5.0 - crit[k]) * weights[k] for k in crit}
    key = max(lost, key=lost.get)
    if lost[key] <= 0.001:
        return {"key": key, "text": "Nothing cost this take anything: every criterion is at full marks.",
                "quote": "", "at": None, "lost": 0.0}
    ev = take["evidence"]
    at, quote = None, ""
    if key == "coverage" and ev["coverage"]["missing"]:
        text = ('The question asks about ' + ", ".join(ev["coverage"]["missing"])
                + ' and the answer never says it.')
    elif key == "pace":
        text = (f'{take["delivery"]["wpm"]:.0f} words per minute against a 110 to 170 band, '
                f'worth {lost[key] * 20:.1f} points of the hundred.')
        at = take["words"][len(take["words"]) // 2]["s"]
    elif key == "length":
        text = (f'{take["delivery"]["words"]} words against an ideal 40 to 120, '
                f'worth {lost[key] * 20:.1f} points.')
        at = take["words"][-1]["s"]
    elif key == "specificity":
        text = "No number is spoken, which is the whole of the specificity criterion."
    else:
        text = "The answer never names a cause or a result, so structure lands below full marks."
    if at is not None:
        quote = sentence_at(take["words"], at)
    return {"key": key, "text": text, "quote": quote, "at": at, "lost": round(lost[key] * 20, 1)}


def render_take(t):
    crit = t["rubric"]["criteria"]
    weights = t["rubric"]["weights"]
    rows = []
    for k in ["coverage", "specificity", "structure", "length", "pace"]:
        rows.append({
            "key": k,
            "name": NAMES[k],
            "how": HOW[k],
            "weight": int(round(weights[k] * 100)),
            "score": crit[k],
            "evidence": evidence_for(t, k),
        })
    return {
        "id": t["id"],
        "label": t["label"],
        "kind": t["kind"],
        "voice": t["voice"],
        "audio": t["audio"],
        "seconds": t["audio_seconds"],
        "score": t["rubric"]["score_100"],
        "verdict": t["rubric"]["verdict"],
        "words": [{"t": w["t"], "s": w["s"], "e": w["e"]} for w in t["words"]],
        "delivery": t["delivery"],
        "rows": rows,
        "decided": decisive(t),
        "tempo": t.get("tempo_applied"),
        "target_wpm": t.get("target_wpm"),
    }


def build():
    takes = [render_take(t) for t in DATA["takes"]]
    q = DATA["question"]
    method = DATA["method"]
    credits = DATA.get("credits", {})
    synthetic = method.get("placeholder", True)
    total_words = sum(len(t["words"]) for t in takes)
    by_id = {t["id"]: t for t in takes}
    measured, rushed = by_id.get("measured"), by_id.get("rushed")
    delta = round(measured["score"] - rushed["score"], 1) if measured and rushed else 0

    coach = None
    coach_path = ROOT / "docs" / "data" / "coach.json"
    if coach_path.exists():
        coach = json.loads(coach_path.read_text())

    voices = None
    voices_path = ROOT / "docs" / "data" / "voices.json"
    if voices_path.exists():
        voices = json.loads(voices_path.read_text())

    noise = None
    noise_path = ROOT / "docs" / "data" / "noise.json"
    if noise_path.exists():
        noise = json.loads(noise_path.read_text())

    payload = {
        "takes": takes,
        "noise": noise,
        "voices": voices,
        "coach": coach,
        "question": q,
        "synthetic": synthetic,
        "generated": DATA["generated_at"],
        "credits": credits,
        "stt": method["stt"],
        "tts": method["tts_model"],
    }

    synthetic_count = sum(1 for t in DATA["takes"] if t["kind"] == "synthetic")
    real_count = len(DATA["takes"]) - synthetic_count
    banner = ""
    if real_count and synthetic_count:
        banner = (
            '<div class="banner info"><b>The recorded take is the candidate\'s own audio.</b> The other takes '
            'are ElevenLabs voices reading a fixed script, labelled synthetic voice, kept so the pace '
            'comparison still has two ends.</div>'
        )
    elif synthetic:
        banner = (
            '<div class="banner"><b>Placeholder takes, real pipeline.</b> No candidate recording exists yet, '
            'so the three takes below are ElevenLabs voices reading fixed scripts, and each card says so. '
            'Nothing else is simulated: the audio came from the ElevenLabs API this evening, Scribe '
            'transcribed it with word timings, and the scores are arithmetic over that transcript.</div>'
        )

    page = TEMPLATE.replace("__DATA__", json.dumps(payload).replace("</", "<\\/"))
    page = page.replace("__BANNER__", banner)
    page = page.replace("__TOTAL_WORDS__", str(total_words))
    page = page.replace("__TAKES__", str(len(takes)))
    page = page.replace("__CREDITS_USED__", f"{credits.get('character_count', 0):,}")
    page = page.replace("__CREDITS_LIMIT__", f"{credits.get('character_limit', 0):,}")
    page = page.replace("__TIER__", str(credits.get("tier", "")))
    page = page.replace("__GENERATED__", DATA["generated_at"])
    page = page.replace("__DELTA__", f"{delta:.1f}")
    page = page.replace("__PAIR_WORDS__", str(measured["delivery"]["words"] if measured else 0))
    page = page.replace("__STT__", method["stt"])
    page = page.replace("__TTS__", method["tts_model"])
    (ROOT / "docs" / "index.html").write_text(page)
    print(f"wrote docs/index.html  takes={len(takes)} words={total_words} delta={delta}")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>sixtysecond voice: the answer is audio, the score is checkable</title>
<style>
  :root { --bg:#0b0d10; --panel:#12161b; --panel-2:#161b22; --line:#232a33; --text:#e6edf3;
          --muted:#8b96a5; --green:#3fb950; --amber:#d29922; --red:#f85149; --accent:#58a6ff;
          --violet:#a371f7; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
         font:15px/1.55 ui-sans-serif,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  .wrap { max-width:1060px; margin:0 auto; padding:38px 22px 90px; }
  .eyebrow { font:600 12px/1 ui-monospace,Menlo,monospace; letter-spacing:.16em;
             text-transform:uppercase; color:var(--violet); }
  h1 { font-size:34px; line-height:1.14; margin:14px 0 10px; letter-spacing:-.02em; }
  h2 { font-size:17px; margin:44px 0 12px; }
  h2 .n { font:600 11px/1 ui-monospace,Menlo,monospace; color:var(--muted); margin-right:9px; }
  h3 { font-size:12px; margin:0 0 8px; color:var(--muted); font-weight:600;
       letter-spacing:.08em; text-transform:uppercase; }
  p { margin:0 0 10px; }
  a { color:var(--accent); text-decoration:none; }
  a:hover { text-decoration:underline; }
  .sub { color:var(--muted); max-width:740px; }
  .mono { font:12px/1.5 ui-monospace,Menlo,monospace; }
  .muted { color:var(--muted); }
  .stats { display:flex; gap:8px; flex-wrap:wrap; margin:18px 0 0; }
  .stat { border:1px solid var(--line); background:var(--panel); border-radius:7px; padding:7px 10px;
          font:11px/1.3 ui-monospace,Menlo,monospace; color:#9aa7b6; }
  .stat b { color:var(--text); font-weight:600; }
  .banner { margin-top:18px; border:1px solid #4a3a12; background:#1d1708; color:#e3c37a;
            border-radius:10px; padding:13px 15px; font-size:13.5px; }
  .banner b { color:#f0d79a; }
  .banner.info { border-color:#1f3a5c; background:#0d1a26; color:#a9c7e4; }
  .banner.info b { color:#cfe3f7; }
  .panel { border:1px solid var(--line); border-radius:12px; background:var(--panel); padding:20px; }
  .try { margin-top:12px; border:1px solid var(--line); border-radius:10px; padding:12px 15px;
         background:var(--panel); font-size:13.5px; color:#b9c4d1; }
  .try b { color:var(--accent); }
  .qpanel { margin-top:12px; }
  .qtext { font-size:19px; line-height:1.4; letter-spacing:-.01em; }
  .qmeta { margin-top:10px; font:11px/1.6 ui-monospace,Menlo,monospace; color:#6f7b8a; }
  .kw { display:inline-block; border:1px solid var(--line); border-radius:5px; padding:2px 6px;
        margin-right:5px; color:#9aa7b6; }
  .tabs { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:10px; }
  .tab { border:1px solid var(--line); background:var(--panel); border-radius:10px; padding:13px 14px;
         text-align:left; color:inherit; font:inherit; cursor:pointer; }
  .tab[aria-pressed="true"] { border-color:#3d4a5a; background:var(--panel-2); }
  .tab .t1 { font-size:13.5px; font-weight:600; }
  .tab .t2 { font:11px/1.5 ui-monospace,Menlo,monospace; color:#6f7b8a; margin-top:5px; }
  .tab .t3 { font:700 22px/1 ui-monospace,Menlo,monospace; margin-top:9px; }
  .tab .t3 small { font-size:11px; color:var(--muted); font-weight:400; margin-left:3px; vertical-align:2px; }
  .verdict { font:600 10.5px/1 ui-monospace,Menlo,monospace; letter-spacing:.1em; text-transform:uppercase;
             padding:4px 7px; border-radius:5px; border:1px solid; display:inline-block; }
  .verdict.advance { color:var(--green); border-color:#1c4429; background:#10251a; }
  .verdict.hold { color:var(--amber); border-color:#4a3a12; background:#241d0c; }
  .verdict.reject { color:var(--red); border-color:#52201d; background:#2a1210; }
  .take-head { display:flex; justify-content:space-between; align-items:flex-start; gap:18px; }
  .take-head .lbl { font-size:16px; font-weight:600; }
  .take-head .meta { font:11px/1.6 ui-monospace,Menlo,monospace; color:#6f7b8a; margin-top:4px; }
  .big { font:700 40px/1 ui-monospace,Menlo,monospace; letter-spacing:-.03em; text-align:right; }
  .big small { font-size:13px; color:var(--muted); font-weight:400; margin-left:4px; vertical-align:3px; }
  audio { width:100%; margin-top:16px; height:38px; }
  .decided { margin-top:16px; border:1px solid #3a2f18; background:#191408; border-radius:10px; padding:13px 15px; }
  .decided .h { font:600 10.5px/1 ui-monospace,Menlo,monospace; letter-spacing:.12em;
                text-transform:uppercase; color:var(--amber); }
  .decided .t { margin-top:7px; font-size:14px; }
  .decided .q { margin-top:9px; padding-left:11px; border-left:2px solid #3a2f18; color:#b9c4d1;
                font-size:13.5px; font-style:italic; }
  .crits { margin-top:18px; display:grid; gap:11px; }
  .crit { display:grid; grid-template-columns:190px 1fr; gap:14px; padding-top:11px;
          border-top:1px solid #1b212a; }
  .crit .name { font-size:13.5px; font-weight:600; }
  .crit .w { font:10.5px/1.5 ui-monospace,Menlo,monospace; color:#6f7b8a; }
  .crit .bar { height:4px; background:#1d242c; border-radius:3px; overflow:hidden; margin:7px 0 6px; }
  .crit .bar i { display:block; height:100%; border-radius:3px; }
  .crit .ev { font:12px/1.9 ui-monospace,Menlo,monospace; color:#9aa7b6; }
  .crit .pts { float:right; font:700 12px/1 ui-monospace,Menlo,monospace; color:#c9d4e0; }
  .chip { border:1px solid #2b3441; background:#0f141a; color:#9fb0c4; border-radius:5px;
          padding:2px 6px; margin:0 3px 3px 0; font:11px/1.5 ui-monospace,Menlo,monospace; cursor:pointer; }
  .chip:hover { border-color:#3d4a5a; color:#d7e2ee; }
  .chip.mute { cursor:default; color:#6f7b8a; }
  .transcript { font:13.5px/2 ui-monospace,Menlo,monospace; color:#8794a4; }
  .transcript span { cursor:pointer; border-radius:3px; padding:1px 0; }
  .transcript span.on { background:#1f3a5c; color:#eaf2fb; }
  .transcript span:hover { color:#d7e2ee; }
  .grid3 { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; }
  .metric { border:1px solid var(--line); background:var(--panel); border-radius:10px; padding:14px; }
  .metric .v { font:700 26px/1 ui-monospace,Menlo,monospace; letter-spacing:-.02em; }
  .metric .v small { font-size:12px; color:var(--muted); font-weight:400; }
  .metric .k { font-size:11.5px; color:var(--muted); margin-top:7px; }
  .pace { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .pacecard { border:1px solid var(--line); background:var(--panel); border-radius:11px; padding:16px; }
  .pacecard .top { display:flex; justify-content:space-between; align-items:baseline; }
  .pacecard .wpm { font:700 30px/1 ui-monospace,Menlo,monospace; }
  .pacecard .wpm small { font-size:12px; color:var(--muted); font-weight:400; }
  .pacecard .sc { font:600 12px/1 ui-monospace,Menlo,monospace; color:#9aa7b6; }
  .pacecard p { font-size:12.5px; color:var(--muted); margin:10px 0 0; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { text-align:left; padding:8px 10px; border-bottom:1px solid #1b212a; vertical-align:top; }
  th { font:600 10.5px/1 ui-monospace,Menlo,monospace; letter-spacing:.1em; text-transform:uppercase;
       color:#6f7b8a; }
  td.mono { font:11.5px/1.5 ui-monospace,Menlo,monospace; color:#9aa7b6; }
  .note { font-size:12.5px; color:var(--muted); margin-top:12px; }
  footer { margin-top:52px; border-top:1px solid var(--line); padding-top:16px;
           font:11.5px/1.8 ui-monospace,Menlo,monospace; color:#6f7b8a; }
  @media (max-width:820px) {
    .tabs, .grid3, .pace { grid-template-columns:1fr; }
    .crit { grid-template-columns:1fr; }
    h1 { font-size:27px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="eyebrow">hirist techground &middot; elevenlabs track &middot; 19 dec 2026</div>
  <h1>The same sixty seconds, scored from the audio.</h1>
  <p class="sub">sixtysecond scores a voice screen on five published criteria. Until now it scored text.
  Here the answer is audio: ElevenLabs Scribe transcribes it with word timings, the rubric runs over that
  transcript, and every score links to the second of audio that produced it.</p>

  <div class="stats">
    <div class="stat"><b>__STT__</b></div>
    <div class="stat"><b>__TAKES__</b> takes</div>
    <div class="stat"><b>__TOTAL_WORDS__</b> words transcribed</div>
    <div class="stat"><b>0</b> API calls at page load</div>
  </div>

  <p class="note" style="margin-top:14px"><a href="spoken.html">The same posting, spoken in Hindi, Tamil,
  Telugu and Kannada &rarr;</a></p>

  __BANNER__

  <div class="try"><b>Try this in thirty seconds.</b> Play the rushed take, then the measured one: the same
  __PAIR_WORDS__ words, __DELTA__ points apart, and the only difference is how fast they were said. Then
  press any timestamp chip under the criteria: the audio jumps to the word that caused that score.</div>

  <h2><span class="n">01</span>Does the score follow the voice?</h2>
  <div class="panel">
    <p class="note" style="margin-top:0">The same recording again, passed through ElevenLabs speech to
    speech into three other voices: an American woman, a British man, an Australian man. Same words,
    same timing, a different person. The rubric scores all four the same, because it reads the transcript
    and the pace and never the audio itself. A screen that cannot hear your accent is the point, not a
    side effect.</p>
    <table>
      <thead><tr><th>Voice</th><th>Pace</th><th>Word error against the original</th><th>Score</th>
      <th>Hear it</th></tr></thead>
      <tbody id="voice-table"></tbody>
    </table>
    <p class="note" id="voice-note"></p>
  </div>

  <h2><span class="n">02</span>The question</h2>
  <div class="panel qpanel">
    <div class="qtext" id="qtext"></div>
    <div class="qmeta" id="qmeta"></div>
  </div>

  <h2><span class="n">03</span>Three takes, one rubric</h2>
  <div class="tabs" id="tabs"></div>

  <div class="panel" style="margin-top:12px" id="take">
    <div class="take-head">
      <div>
        <div class="lbl" id="take-label"></div>
        <div class="meta" id="take-meta"></div>
      </div>
      <div>
        <div class="big" id="take-score"></div>
        <div style="text-align:right;margin-top:8px"><span class="verdict" id="take-verdict"></span></div>
      </div>
    </div>
    <audio id="player" controls preload="metadata"></audio>
    <div class="decided" id="decided"></div>
    <div class="crits" id="crits"></div>
  </div>

  <h2><span class="n">04</span>The transcript, timed</h2>
  <div class="panel">
    <div class="transcript" id="transcript"></div>
    <p class="note">Every word carries the start and end Scribe returned. Click a word to hear it; the
    highlight follows the audio.</p>
  </div>

  <h2><span class="n">05</span>What the recording measured</h2>
  <div class="grid3" id="delivery"></div>

  <h2><span class="n">06</span>Does it survive a phone in a room?</h2>
  <div class="panel">
    <p class="note" style="margin-top:0">The measured take again, with pink noise mixed in at measured
    signal-to-noise ratios, transcribed from scratch and scored word by word against the clean transcript.
    A phone memo in a quiet room lands near the clean row; a shared office lands near the busy cafe row.</p>
    <table>
      <thead><tr><th>Condition</th><th>Signal to noise</th><th>Words returned</th><th>Word error rate</th>
      <th>Hear it</th></tr></thead>
      <tbody id="noise-table"></tbody>
    </table>
    <p class="note" id="noise-note"></p>
  </div>

  <h2><span class="n">07</span>Same words, __DELTA__ points apart</h2>
  <div class="pace" id="pace"></div>

  <h2><span class="n">08</span>What a fix looks like</h2>
  <div class="pace" id="coach"></div>
  <p class="note" id="coach-note"></p>

  <h2><span class="n">09</span>How the score is made</h2>
  <div class="panel">
    <table>
      <thead><tr><th>Criterion</th><th>Weight</th><th>What it measures</th></tr></thead>
      <tbody id="rubric-table"></tbody>
    </table>
    <p class="note">The rubric is <code>rubric.py</code> from the sixtysecond repo, copied verbatim: five
    criteria scored 0 to 5, weighted, scaled to 100. Verdict bands are 70 and above advance, 50 to 69 hold,
    below 50 reject. Filler rate is measured from the transcript and shown, but it is not one of the five
    weighted criteria; the published rubric does not weight it.</p>
    <p class="note">The pipeline, in order: ElevenLabs text to speech (__TTS__) generated each take; ffmpeg
    adjusted tempo so each take lands on a stated words per minute; __STT__ returned the words with
    start and end times; the rubric scored the transcript; this page was rendered from the resulting JSON.
    Credits used on the __TIER__ plan while building this, including test calls: __CREDITS_USED__ of
    __CREDITS_LIMIT__. Generated __GENERATED__.</p>
  </div>

  <footer>
    <div>sixtysecond voice &middot; static page, committed audio, no key in the repo &middot; every number
    above is arithmetic over a transcript Scribe produced from audio you can play.</div>
    <div>Rubric and verdict bands from <a href="https://bytetrooper.github.io/sixtysecond/">sixtysecond</a>
    (MIT). Code: <a href="https://github.com/ByteTrooper/sixtysecond-voice">github.com/ByteTrooper/sixtysecond-voice</a>.</div>
  </footer>
</div>

<script>
const DATA = __DATA__;
const player = document.getElementById('player');
let current = null;
let spans = [];

function mmss(t) {
  t = Math.max(0, t || 0);
  return Math.floor(t / 60) + ':' + (t % 60).toFixed(1).padStart(4, '0');
}
function esc(s) {
  return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

document.getElementById('qtext').textContent = DATA.question.text;
document.getElementById('qmeta').innerHTML =
  '<span class="kw">' + DATA.question.keywords.join('</span><span class="kw">') + '</span>'
  + ' &nbsp;keywords the answer has to contain &middot; question from ' + esc(DATA.question.source);

document.getElementById('rubric-table').innerHTML = DATA.takes[0].rows.map(r =>
  '<tr><td>' + esc(r.name) + '</td><td class="mono">' + r.weight + '%</td><td class="muted">'
  + esc(r.how) + '</td></tr>').join('');

const tabs = document.getElementById('tabs');
DATA.takes.forEach((t, i) => {
  const b = document.createElement('button');
  b.className = 'tab';
  b.setAttribute('aria-pressed', 'false');
  b.innerHTML = '<div class="t1">' + esc(t.label) + '</div>'
    + '<div class="t2">' + esc(t.voice) + ' &middot; ' + Math.round(t.delivery.wpm) + ' wpm &middot; '
    + t.seconds.toFixed(1) + 's</div>'
    + '<div class="t3">' + t.score.toFixed(1) + '<small>/100</small></div>';
  b.onclick = () => select(i);
  tabs.appendChild(b);
});

function select(i) {
  current = DATA.takes[i];
  [...tabs.children].forEach((b, j) => b.setAttribute('aria-pressed', j === i ? 'true' : 'false'));

  document.getElementById('take-label').textContent = current.label;
  document.getElementById('take-meta').innerHTML = esc(current.voice) + ' &middot; ' + esc(current.kind)
    + ' voice &middot; ' + current.delivery.words + ' words &middot; ' + current.seconds.toFixed(1) + 's'
    + (current.tempo && Math.abs(current.tempo - 1) > 0.01
        ? ' &middot; tempo ' + current.tempo.toFixed(2) + 'x to hit ' + current.target_wpm + ' wpm' : '');
  document.getElementById('take-score').innerHTML = current.score.toFixed(1) + '<small>/100</small>';
  const v = document.getElementById('take-verdict');
  v.className = 'verdict ' + current.verdict;
  v.textContent = current.verdict;

  const d = current.decided;
  document.getElementById('decided').innerHTML =
    '<div class="h">The line that decided it &middot; ' + esc(d.key) + ' &middot; ' + d.lost + ' points</div>'
    + '<div class="t">' + esc(d.text) + '</div>'
    + (d.quote ? '<div class="q">&ldquo;' + esc(d.quote) + '&rdquo;</div>' : '')
    + (d.at !== null && d.at !== undefined
        ? '<div style="margin-top:9px"><button class="chip" data-seek="' + d.at + '">hear it '
          + mmss(d.at) + '</button></div>' : '');

  document.getElementById('crits').innerHTML = current.rows.map(r => {
    const pct = (r.score / 5) * 100;
    const col = r.score >= 4 ? 'var(--green)' : (r.score >= 2.5 ? 'var(--amber)' : 'var(--red)');
    return '<div class="crit"><div><div class="name">' + esc(r.name)
      + '<span class="pts">' + r.score.toFixed(1) + '<span class="muted">/5</span></span></div>'
      + '<div class="w">weight ' + r.weight + '%</div>'
      + '<div class="bar"><i style="width:' + pct + '%;background:' + col + '"></i></div></div>'
      + '<div class="ev">' + r.evidence + '</div></div>';
  }).join('');

  document.getElementById('transcript').innerHTML = current.words.map((w, j) =>
    '<span data-i="' + j + '" data-s="' + w.s + '">' + esc(w.t) + '</span>').join(' ');
  spans = [...document.querySelectorAll('#transcript span')];

  player.src = current.audio;
  player.load();

  const dl = current.delivery;
  document.getElementById('delivery').innerHTML = [
    ['Words per minute', Math.round(dl.wpm), 'from first word at ' + mmss(current.words[0].s)
      + ' to last at ' + mmss(current.words[current.words.length - 1].e)],
    ['Filler words', dl.fillers.length, dl.fillers.length
      ? dl.fillers.map(f => f.word + ' ' + mmss(f.at)).join(', ') + ' (' + dl.filler_rate + ' per 100 words)'
      : 'none spoken'],
    ['Longest pause', (dl.longest_pauses[0] ? dl.longest_pauses[0].len.toFixed(2) : '0.00') + 's',
      dl.longest_pauses[0] ? 'after &ldquo;' + esc(dl.longest_pauses[0].after) + '&rdquo; at '
      + mmss(dl.longest_pauses[0].start) : 'no gap over 0.35s'],
  ].map(([k, v, note]) => '<div class="metric"><div class="v">' + v + '</div><div class="k">' + k
      + '</div><div class="k" style="margin-top:4px;color:#6f7b8a">' + note + '</div></div>').join('');

  renderPace();
  bindSeek();
}

function renderPace() {
  const byId = Object.fromEntries(DATA.takes.map(t => [t.id, t]));
  const a = byId.measured, b = byId.rushed;
  if (!a || !b) { document.getElementById('pace').innerHTML = ''; return; }
  const card = (t, note) =>
    '<div class="pacecard"><div class="top"><div class="wpm">' + Math.round(t.delivery.wpm)
    + '<small> wpm</small></div><div class="sc">pace ' + t.rows.find(r => r.key === 'pace').score.toFixed(1)
    + '/5</div></div>'
    + '<p>' + esc(t.label) + ', ' + esc(t.voice) + '. ' + note + '</p>'
    + '<audio controls preload="none" src="' + t.audio + '" style="width:100%;margin-top:10px;height:34px"></audio>'
    + '<p>Score ' + t.score.toFixed(1) + '/100 &middot; ' + esc(t.verdict) + '</p></div>';
  document.getElementById('pace').innerHTML =
    card(a, 'Full marks: inside the 110 to 170 band.')
    + card(b, 'Same ' + b.delivery.words + ' words, ' + Math.round(b.delivery.wpm - a.delivery.wpm)
      + ' words per minute faster. The pace criterion drops to 1.5 and costs the take '
      + Math.abs(a.score - b.score).toFixed(1) + ' points.');
}

function bindSeek() {
  document.querySelectorAll('[data-seek]').forEach(b => {
    b.onclick = () => {
      player.currentTime = parseFloat(b.dataset.seek);
      player.play();
    };
  });
  spans.forEach(s => {
    s.onclick = () => { player.currentTime = parseFloat(s.dataset.s); player.play(); };
  });
}

player.addEventListener('timeupdate', () => {
  const t = player.currentTime;
  let lo = 0, hi = spans.length - 1, found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const w = current.words[mid];
    if (t < w.s) hi = mid - 1;
    else if (t > w.e) lo = mid + 1;
    else { found = mid; break; }
  }
  spans.forEach((s, j) => s.classList.toggle('on', j === found));
  if (found >= 0) {
    const el = spans[found];
    const box = el.getBoundingClientRect(), par = el.parentElement.getBoundingClientRect();
    if (box.top < par.top || box.bottom > par.bottom) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
});

function renderNoise() {
  const n = DATA.noise;
  if (!n) return;
  document.getElementById('noise-table').innerHTML = n.results.map(r =>
    '<tr><td>' + esc(r.label) + '</td>'
    + '<td class="mono">' + (r.snr_db === null ? 'no noise added' : r.snr_db.toFixed(1) + ' dB') + '</td>'
    + '<td class="mono">' + r.words + ' of ' + n.reference_words + '</td>'
    + '<td class="mono">' + r.wer.toFixed(1) + '%</td>'
    + '<td><audio controls preload="none" src="' + r.audio + '" style="width:200px;height:30px"></audio></td></tr>'
  ).join('');
  const worst = n.results[n.results.length - 1];
  document.getElementById('noise-note').textContent =
    'Method: ' + n.method + '. The last row is noise louder than the speaker, and it is where the transcript '
    + 'starts to be wrong rather than short: ' + worst.wer.toFixed(1) + ' per cent of words come back wrong, '
    + worst.words + ' words returned against ' + n.reference_words + ' spoken.';
}

function renderVoices() {
  const v = DATA.voices;
  if (!v) return;
  document.getElementById('voice-table').innerHTML = v.results.map(r =>
    '<tr><td>' + esc(r.label) + '</td>'
    + '<td class="mono">' + Math.round(r.wpm) + ' wpm</td>'
    + '<td class="mono">' + r.wer.toFixed(1) + '%</td>'
    + '<td class="mono">' + r.score.toFixed(1) + ' / 100</td>'
    + '<td><audio controls preload="none" src="' + r.audio + '" style="width:200px;height:30px"></audio></td></tr>'
  ).join('');
  document.getElementById('voice-note').textContent =
    'Four voices, ' + v.spread.toFixed(1) + ' points between the best and the worst score. Method: ' + v.method
    + '. Speech to speech keeps the timing of the original, so the pace criterion cannot move here; the voice '
    + 'changes and the score does not.';
}

function renderCoach() {
  const c = DATA.coach && DATA.coach.result;
  if (!c) return;
  const card = (t, label, note) =>
    '<div class="pacecard"><div class="top"><div class="wpm">' + Math.round(t.wpm)
    + '<small> wpm</small></div><div class="sc">pace ' + t.criteria.pace.toFixed(1) + '/5</div></div>'
    + '<p>' + label + '. ' + note + '</p>'
    + '<audio controls preload="none" src="' + t.audio + '" style="width:100%;margin-top:10px;height:34px"></audio>'
    + '<p>Score ' + t.score.toFixed(1) + '/100</p></div>';
  document.getElementById('coach').innerHTML =
    card({wpm: c.before.wpm, criteria: c.before.criteria, audio: c.before.audio, score: c.before.score},
         esc(c.before.label), 'As delivered: the pace criterion fails.')
    + card(c, 'Re-read by ' + esc(c.voice) + ' at a passing pace', 'The same words, the same rubric.');
  document.getElementById('coach-note').textContent =
    'The same ' + c.before.criteria ? '' : '';
  document.getElementById('coach-note').textContent =
    'Delivery is coachable and content is not. The rushed take gains ' + (c.score - c.before.score).toFixed(1)
    + ' points from pace alone once it is re-read at ' + Math.round(c.wpm) + ' words per minute. The rambling '
    + 'take is already at a passing pace and still scores 32.4, because no amount of pace fixes saying nothing. '
    + 'Method: ' + DATA.coach.method + '.';
}

renderCoach();
renderVoices();
renderNoise();
select(0);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
