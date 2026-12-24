"""Builds who_spoke_when.ipynb. Run: python3 build_nb.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})
core = open(os.path.join(HERE, "spk_core.py")).read()

md(r"""
# Who spoke when, with Unknown 1, 2, 3 labels (no hand labelling)

For one YouTube video it makes a timeline of who talked from which second to which second.
- **Voices:** finds where people talk, splits the talk into speakers by voice.
- **Faces:** finds every face on screen, groups them into people.
- **Lips:** ties a voice to the face whose lips move while that voice talks. A voice with no face on screen (a voice-over) stays voice only.
- **Names:** leaders from the leader signature notebook (KCR and others) are named automatically. Everyone else gets
  **Unknown 1, Unknown 2, ...** and keeps that id in every later video, because their face and voice are kept in a small
  people list in Drive. Write a name once in `people_db/names.csv` (for example `unknown_1,TV9 anchor`) and run the last cell:
  every timeline gets the name.

**Runtime:** GPU. **How to run:** Runtime > Run all, allow Google Drive. Leave `VIDEO` empty to try the first KCR video from the
leader notebook, or paste any YouTube link. The first test looks at 5 minutes only.

**Results:** `MyDrive/political-intell/who_spoke_when/<video id>/timeline.csv` and `faces.csv`, and the people list in
`MyDrive/political-intell/people_db/` (`people.json`, `names.csv`, one face picture per person in `crops/`).

Only public videos of public figures. If YouTube asks you to prove you're not a bot, export your own YouTube cookies to
`MyDrive/political-intell/youtube_cookies.txt` and run again.
""")

code(r"""
VIDEO = ""         # a YouTube link, or empty for the first KCR video
MAX_MINUTES = 5    # small test first; raise later
""")

code(r"""
!pip -q install -U "yt-dlp[default]" insightface onnxruntime-gpu speechbrain silero-vad
!curl -fsSL https://deno.land/install.sh | sh -s -- -y > /dev/null 2>&1   # YouTube needs a JavaScript runtime for most video formats
import os; os.environ["PATH"] = "/root/.deno/bin:" + os.environ["PATH"]
!nvidia-smi -L || echo "No GPU: Runtime > Change runtime type > GPU"
""")

code("%%writefile spk_core.py\n" + core)

code(r"""
import os, sys, re, glob, json, csv, subprocess
import numpy as np, cv2, torch, pandas as pd, matplotlib.pyplot as plt
sys.path.insert(0, "."); import importlib, spk_core as S; importlib.reload(S)
from google.colab import drive
drive.mount("/content/drive")
ROOT = "/content/drive/MyDrive/political-intell"
DB_DIR, OUT_ROOT, WORK = f"{ROOT}/people_db", f"{ROOT}/who_spoke_when", "/content/work_wsw"
for d in [f"{DB_DIR}/crops", OUT_ROOT, WORK]: os.makedirs(d, exist_ok=True)
COOKIES = f"{ROOT}/youtube_cookies.txt"

import yt_dlp
def ydl(extra=None):
    o = {"quiet": True, "no_warnings": True, "noprogress": True}
    if os.path.exists(COOKIES): o["cookiefile"] = COOKIES
    o.update(extra or {}); return yt_dlp.YoutubeDL(o)

def video_id(v):
    if not v:
        p = f"{ROOT}/leader_signatures/kcr/videos.csv"
        assert os.path.exists(p), "Paste a YouTube link in VIDEO, or run the leader notebook for KCR first."
        return next(csv.DictReader(open(p)))["video_id"]
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", v)
    return m.group(1) if m else v.strip()

def download(vid):
    name = f"{vid}_{MAX_MINUTES}"
    got = [f for f in glob.glob(f"{WORK}/{name}.*") if f.endswith((".mp4", ".mkv", ".webm"))]
    if not got:
        try:
            ydl({"format": "bv*[height<=480]+ba/b[height<=480]/bv*+ba/b", "format_sort": ["res:360"],
             "merge_output_format": "mp4", "outtmpl": f"{WORK}/{name}.%(ext)s",
                 "download_ranges": yt_dlp.utils.download_range_func(None, [(0, MAX_MINUTES * 60)])}
                ).download([f"https://www.youtube.com/watch?v={vid}"])
        except Exception as e:
            if "bot" in str(e).lower() or "sign in" in str(e).lower():
                print("YouTube wants a sign-in check. Export your own cookies to", COOKIES, "and run again.")
            raise
        got = [f for f in glob.glob(f"{WORK}/{name}.*") if f.endswith((".mp4", ".mkv", ".webm"))]
    mp4 = got[0]
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", mp4, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
    return mp4, np.frombuffer(raw, np.int16).astype(np.float32) / 32768
""")

code(r"""
from insightface.app import FaceAnalysis
FA = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"],
                  providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
FA.prepare(ctx_id=0, det_size=(640, 640))
import torchaudio
if not hasattr(torchaudio, "list_audio_backends"): torchaudio.list_audio_backends = lambda: ["soundfile"]
from speechbrain.inference.speaker import EncoderClassifier
DEV = "cuda" if torch.cuda.is_available() else "cpu"
SPK = EncoderClassifier.from_hparams("speechbrain/spkrec-ecapa-voxceleb", savedir="/content/ecapa", run_opts={"device": DEV})
from silero_vad import load_silero_vad, get_speech_timestamps
VAD = load_silero_vad()

def patch(img, p, q, size=(32, 16)):
    # small grey patch around two face points (mouth corners or eyes)
    c = (np.asarray(p) + np.asarray(q)) / 2; w = max(np.linalg.norm(np.asarray(p) - np.asarray(q)) * 1.6, 8); h = w * 0.6
    x1, y1, x2, y2 = int(c[0] - w / 2), int(c[1] - h / 2), int(c[0] + w / 2), int(c[1] + h / 2)
    crop = img[max(y1, 0):max(y2, 1), max(x1, 0):max(x2, 1)]
    if crop.size == 0: return np.zeros(size[::-1], np.uint8)
    return cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), size)

def load_db():
    p = f"{DB_DIR}/people.json"
    db = S.PeopleDB(json.load(open(p)) if os.path.exists(p) else [])
    for d in glob.glob(f"{ROOT}/leader_signatures/*/"):   # leaders learned by the other notebook
        f = os.path.join(d, "face_signature.npy")
        if os.path.exists(f):
            v = os.path.join(d, "voice_signature.npy"); sm = os.path.join(d, "summary.json")
            name = json.load(open(sm)).get("leader") if os.path.exists(sm) else os.path.basename(d.rstrip("/"))
            db.add_named(os.path.basename(d.rstrip("/")), name, face=np.load(f), voice=np.load(v) if os.path.exists(v) else None)
    return db

def load_names():
    p = f"{DB_DIR}/names.csv"
    if not os.path.exists(p):
        with open(p, "w") as f: f.write("person_id,name\n")
    return {r["person_id"]: r["name"] for r in csv.DictReader(open(p)) if r.get("name")}
""")

code(r"""
def who_spoke_when(vid):
    out = f"{OUT_ROOT}/{vid}"; os.makedirs(f"{out}/crops", exist_ok=True)
    mp4, pcm = download(vid)
    # 1. faces, 5 times a second
    cap = cv2.VideoCapture(mp4); fps = cap.get(cv2.CAP_PROP_FPS) or 25; step = max(int(round(fps / 5)), 1)
    E, T, M, Y, B, crops, i = [], [], [], [], [], [], 0
    while True:
        ok, img = cap.read()
        if not ok: break
        if i % step == 0:
            for f in FA.get(img):
                x1, y1, x2, y2 = f.bbox
                if f.det_score < 0.6 or min(x2 - x1, y2 - y1) < 40: continue
                k = f.kps
                E.append(f.normed_embedding); T.append(i / fps); B.append(float(f.det_score))
                M.append(patch(img, k[3], k[4])); Y.append(patch(img, k[0], k[1]))
                crops.append(img[max(int(y1), 0):int(y2), max(int(x1), 0):int(x2)].copy())
        i += 1
    cap.release()
    E, T = np.array(E, np.float32).reshape(-1, 512), np.array(T, np.float32)
    from sklearn.cluster import DBSCAN
    flab = DBSCAN(eps=0.55, min_samples=5, metric="cosine").fit(E).labels_ if len(E) else np.zeros(0, int)
    motion = S.lip_motion(T, flab, np.array(M), np.array(Y)) if len(E) else {}
    faces = {int(l): S._norm(E[flab == l].mean(0)) for l in set(flab.tolist()) - {-1}}
    # 2. voices
    speech = [(s["start"], s["end"]) for s in get_speech_timestamps(torch.tensor(pcm), VAD, sampling_rate=16000, return_seconds=True)]
    wins = S.voice_windows(speech)
    embs = []
    for a, b in wins:
        clip = torch.tensor(pcm[int(a * 16000):int(b * 16000)])[None]
        embs.append(SPK.encode_batch(clip).squeeze().cpu().numpy())
    vlab = S.cluster_voices(np.array(embs), threshold=0.65) if embs else np.zeros(0, int)
    tl = S.turns(wins, vlab)
    talk = {l: sum(b - a for a, b, x in tl if x == l) for l in set(vlab.tolist())}
    voices = {int(l): S._norm(np.array(embs)[vlab == l].mean(0)) for l in talk if talk[l] >= 2}
    tl = [t for t in tl if t[2] in voices]
    # 3. lips tie voices to faces, 4. people list gives lasting ids
    links = S.link(tl, motion)
    db = load_db(); fmap, vmap = db.assign(faces, voices, links)
    json.dump(db.people, open(f"{DB_DIR}/people.json", "w"))
    for l, pid in fmap.items():
        idx = max(np.where(flab == l)[0], key=lambda k: B[k])
        cv2.imwrite(f"{out}/crops/{pid}.jpg", crops[idx])
        if not os.path.exists(f"{DB_DIR}/crops/{pid}.jpg"): cv2.imwrite(f"{DB_DIR}/crops/{pid}.jpg", crops[idx])
    names = load_names()
    with open(f"{out}/timeline.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["start_sec", "end_sec", "person_id", "name", "face_seen_talking", "url"])
        for a, b, l in tl:
            w.writerow([round(a, 1), round(b, 1), vmap[l], S.display_name(vmap[l], db.people, names), int(l in links), f"https://youtu.be/{vid}?t={int(a)}"])
    with open(f"{out}/faces.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["person_id", "name", "seconds_on_screen"])
        for l, pid in fmap.items(): w.writerow([pid, S.display_name(pid, db.people, names), int(len(set(T[flab == l].round().tolist())))])
    df = pd.read_csv(f"{out}/timeline.csv"); display(df.drop(columns=["url"]))
    pics = sorted(glob.glob(f"{out}/crops/*.jpg"))[:10]
    if pics:
        fig, ax = plt.subplots(1, len(pics), figsize=(2 * len(pics), 2.6)); ax = np.atleast_1d(ax)
        for a, p in zip(ax, pics):
            pid = os.path.basename(p)[:-4]; a.imshow(cv2.imread(p)[:, :, ::-1]); a.set_title(S.display_name(pid, db.people, names), fontsize=9); a.axis("off")
        plt.show()
    print(f"{len(speech)} speech parts, {len(voices)} voices, {len(faces)} faces, {len(links)} voices tied to a face. Saved in {out}")
""")

md("## Step 1: one video")
code(r"""
who_spoke_when(video_id(VIDEO))
""")

md(r"""
## Rename people everywhere
Open `MyDrive/political-intell/people_db/names.csv`, add lines like `unknown_1,TV9 anchor`
(the pictures in `people_db/crops/` show who each id is), save, and run this cell.
""")
code(r"""
db, names = load_db(), load_names()
for p in glob.glob(f"{OUT_ROOT}/*/timeline.csv"):
    df = pd.read_csv(p); df["name"] = [S.display_name(x, db.people, names) for x in df["person_id"]]; df.to_csv(p, index=False)
    q = p.replace("timeline.csv", "faces.csv")
    if os.path.exists(q):
        fc = pd.read_csv(q); fc["name"] = [S.display_name(x, db.people, names) for x in fc["person_id"]]; fc.to_csv(q, index=False)
print("Names applied to", len(glob.glob(f"{OUT_ROOT}/*/timeline.csv")), "videos")
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
      "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "who_spoke_when.ipynb"), "w"), indent=1, ensure_ascii=False)
print("wrote", len(cells), "cells")
