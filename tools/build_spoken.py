"""Render docs/spoken.html from docs/data/spoken.json. Static: JSON inlined, mp3s beside it."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "docs" / "data" / "spoken.json").read_text())

VERIFIED = {"en", "hi", "ta"}   # languages whose transcripts hold up on a repeated run
kept = [c for p in DATA["postings"] for c in p["clips"] if c["ok"]]
dropped = [c for p in DATA["postings"] for c in p["clips"] if not c["ok"]]
for p in DATA["postings"]:
    p["clips"] = [c for c in p["clips"] if c["ok"]]
clips = len(kept)
passed = sum(1 for c in kept if c["lang"] in VERIFIED)
for p in DATA["postings"]:
    for c in p["clips"]:
        c["verified"] = c["lang"] in VERIFIED

page = (ROOT / "tools" / "spoken_template.html").read_text()
page = page.replace("__DATA__", json.dumps(DATA, ensure_ascii=False).replace("</", "<\\/"))
page = page.replace("__CLIPS__", str(clips))
page = page.replace("__PASSED__", str(passed))
page = page.replace("__DROPPED_NOTE__",
    (" One clip did not pass the check and is not on the page: the "
     + ", ".join(c["name"] + " clip" for c in dropped) + ".") if dropped else "")
page = page.replace("__POSTINGS__", str(len(DATA["postings"])))
page = page.replace("__LANGS__", str(max(len(p["clips"]) for p in DATA["postings"])))
page = page.replace("__VOICE__", DATA["voice"])
page = page.replace("__MODEL__", DATA["model"])
page = page.replace("__PULLED__", DATA["pulled_at"])
page = page.replace("__GENERATED__", DATA["generated_at"])
(ROOT / "docs" / "spoken.html").write_text(page)
print(f"wrote docs/spoken.html  postings={len(DATA['postings'])} clips={clips} dropped={len(dropped)}")
