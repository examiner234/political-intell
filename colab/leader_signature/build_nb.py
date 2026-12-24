"""Builds leader_signature.ipynb. Run: python3 build_nb.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})
core = open(os.path.join(HERE, "sig_core.py")).read()

md(r"""
# Leader face and voice signature from YouTube (no hand labelling)

Type a leader's name. The notebook searches YouTube for `<name> speech`, takes the most viewed videos, and finds the
leader's face like this: if the leader photos notebook has saved a photo of this leader, that photo is the first reference.
Otherwise the face found in the most thumbnails of the top 30 search results (it need not be in every
one) is taken as the leader's face, and in the videos it keeps the recurring face that matches it. Anchors and other
people change from video to video, the leader doesn't. Then it listens only while that face is on screen,
throws out windows where the voice doesn't match the rest (an anchor talking over the picture), and keeps the
average as the voice signature.

If no face clearly leads in the thumbnails, or the thumbnail face isn't found in the videos, it falls back to the face that recurs most in the videos and marks the result **uncertain**.

**Runtime:** GPU (Runtime > Change runtime type > T4 or better). **How to run:** Runtime > Run all, allow Google Drive.
Step 1 is a quick test on 4 videos. Look at the faces it shows. Step 2 then does 25 videos and reuses what step 1 saved.

**Results:** `MyDrive/political-intell/leader_signatures/<leader>/`
- `videos.csv` search results and what happened to each video
- `raw/` face embeddings with times, thumbnail faces, one face picture per person per video (kept for later analysis)
- `clusters.csv` every recurring face, with how many videos it is in
- `face_signature.npy`, `face_crops/` the chosen face (look at these to check it is the right person)
- `segments.csv` where in each video the leader's face is on screen (start and end seconds)
- `voice_windows.csv`, `voice_signature.npy` the voice windows used and the voice signature
- `summary.json` the verdict

Only public videos of public figures. If YouTube asks you to prove you're not a bot, export your own YouTube cookies
to `MyDrive/political-intell/youtube_cookies.txt` (a browser extension like "Get cookies.txt LOCALLY" does this) and run again.
""")

code(r"""
LEADER = "KCR"   # the only setting
""")

code(r"""
!pip -q install -U "yt-dlp[default]" insightface onnxruntime-gpu speechbrain
!curl -fsSL https://deno.land/install.sh | sh -s -- -y > /dev/null 2>&1   # YouTube needs a JavaScript runtime for most video formats
import os; os.environ["PATH"] = "/root/.deno/bin:" + os.environ["PATH"]
!nvidia-smi -L || echo "No GPU: Runtime > Change runtime type > GPU"
""")

code("%%writefile sig_core.py\n" + core)
code("%%writefile photo_core.py\n" + open(os.path.join(HERE, "..", "leader_photos", "photo_core.py")).read())

code(r"""
import os, sys, glob, json, csv, time, random, subprocess, urllib.request
import numpy as np, cv2
sys.path.insert(0, "."); import importlib, sig_core as C; importlib.reload(C)
from google.colab import drive
drive.mount("/content/drive")

ROOT = "/content/drive/MyDrive/political-intell"
OUT = f"{ROOT}/leader_signatures/{C.slug(LEADER)}"
RAW, WORK = f"{OUT}/raw", f"/content/work/{C.slug(LEADER)}"
for d in [RAW, f"{RAW}/crops", f"{OUT}/face_crops", WORK]: os.makedirs(d, exist_ok=True)
COOKIES = f"{ROOT}/youtube_cookies.txt"
QUERY = f"{LEADER} speech"
MAX_MINUTES = 15          # only the first 15 minutes of each video are looked at
FACE_SIM = 0.4

import yt_dlp
def ydl(extra=None):
    o = {"quiet": True, "no_warnings": True, "noprogress": True}
    if os.path.exists(COOKIES): o["cookiefile"] = COOKIES
    o.update(extra or {}); return yt_dlp.YoutubeDL(o)

def bot_hint(e):
    if "bot" in str(e).lower() or "sign in" in str(e).lower():
        print("YouTube wants a sign-in check. Export your own cookies to", COOKIES, "and run again.")

# Search once, keep the list in Drive. Thumbnails: top 30 in search order. Videos: most viewed.
vpath, tpath = f"{OUT}/videos.csv", f"{OUT}/thumbnail_ids.txt"
if os.path.exists(vpath):
    VIDEOS = list(csv.DictReader(open(vpath)))
    THUMB_IDS = open(tpath).read().split()
else:
    try:
        res = ydl({"extract_flat": "in_playlist"}).extract_info(f"ytsearch80:{QUERY}", download=False)
    except Exception as e:
        bot_hint(e); raise
    entries = [e for e in (res.get("entries") or []) if e.get("id")]
    THUMB_IDS = [e["id"] for e in entries[:30]]
    open(tpath, "w").write("\n".join(THUMB_IDS))
    picked = C.pick_videos(entries, 40)
    VIDEOS = [{"video_id": e["id"], "title": e.get("title", ""), "views": e.get("view_count") or 0,
               "duration": e.get("duration") or 0, "status": "todo"} for e in picked]
def save_videos():
    with open(vpath, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["video_id", "title", "views", "duration", "status"]); w.writeheader(); w.writerows(VIDEOS)
save_videos()
print(len(VIDEOS), "videos for", repr(QUERY)); [print(v["views"], v["title"][:80]) for v in VIDEOS[:5]]
""")

code(r"""
from insightface.app import FaceAnalysis
FA = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"],
                  providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
FA.prepare(ctx_id=0, det_size=(640, 640))

def faces_in(img, min_px=40, min_det=0.6):
    out = []
    for f in FA.get(img):
        x1, y1, x2, y2 = f.bbox
        if f.det_score >= min_det and min(x2 - x1, y2 - y1) >= min_px:
            out.append((f.normed_embedding, f.bbox, float(f.det_score)))
    return out

def thumbnail(vid):
    p = f"{RAW}/thumb_{vid}.npz"
    if os.path.exists(p): return np.load(p)["emb"]
    img = None
    for q in ["maxresdefault", "hqdefault"]:
        try:
            data = urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/{q}.jpg", timeout=20).read()
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if img is not None: cv2.imwrite(f"{RAW}/crops/thumb_{vid}.jpg", img); break
        except Exception: pass
    emb = np.array([e for e, _, _ in faces_in(img, min_px=30)] if img is not None else [], np.float32).reshape(-1, 512)
    np.savez(p, emb=emb); return emb

def download(vid):
    got = [f for f in glob.glob(f"{WORK}/{vid}.*") if f.endswith((".mp4", ".mkv", ".webm"))]
    if got: return got[0]
    # any video near 360p plus audio; never fails just because one format is missing
    ydl({"format": "bv*[height<=480]+ba/b[height<=480]/bv*+ba/b", "format_sort": ["res:360"],
             "merge_output_format": "mp4", "outtmpl": f"{WORK}/{vid}.%(ext)s",
         "download_ranges": yt_dlp.utils.download_range_func(None, [(0, MAX_MINUTES * 60)])}
        ).download([f"https://www.youtube.com/watch?v={vid}"])
    got = [f for f in glob.glob(f"{WORK}/{vid}.*") if f.endswith((".mp4", ".mkv", ".webm"))]
    if not got: raise RuntimeError("download gave no video file")
    return got[0]

def audio(vid):
    p = f"{WORK}/{vid}.pcm.npy"
    if not os.path.exists(p):
        mp4 = download(vid)
        raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", mp4, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True).stdout
        np.save(p, np.frombuffer(raw, np.int16))
    return np.load(p)

def process(v):
    vid = v["video_id"]; p = f"{RAW}/faces_{vid}.npz"
    if os.path.exists(p): return
    mp4 = download(vid); audio(vid)
    cap = cv2.VideoCapture(mp4); fps = cap.get(cv2.CAP_PROP_FPS) or 25
    emb, ts, boxes, dets, best = [], [], [], [], {}
    i = 0
    while True:
        ok, img = cap.read()
        if not ok: break
        if i % max(int(round(fps)), 1) == 0:        # 1 frame per second
            t = i / fps
            for e, b, d in faces_in(img):
                emb.append(e); ts.append(t); boxes.append(b); dets.append(d)
                x1, y1, x2, y2 = [int(max(c, 0)) for c in b]
                best.setdefault(len(emb) - 1, img[y1:y2, x1:x2].copy())
        i += 1
    cap.release()
    emb = np.array(emb, np.float32).reshape(-1, 512)
    np.savez(p, emb=emb, t=np.array(ts, np.float32), bbox=np.array(boxes, np.float32).reshape(-1, 4),
             det=np.array(dets, np.float32))
    labels = C.cluster_within_video(emb)        # one picture per person in this video, for eyeballing later
    for lab in set(labels.tolist()) - {-1}:
        idx = max(np.where(labels == lab)[0], key=lambda k: dets[k])
        cv2.imwrite(f"{RAW}/crops/{vid}_{lab}.jpg", best[idx])

def run(n):
    done = 0
    for v in VIDEOS:
        if done >= n: break
        if v["status"] == "done":
            done += 1; continue
        try:
            process(v); v["status"] = "done"; done += 1
            print("done", v["video_id"], v["title"][:60])
        except Exception as e:
            bot_hint(e); v["status"] = "failed"; print("failed", v["video_id"], str(e)[:120])
        save_videos(); time.sleep(random.uniform(4, 8))   # slow and polite
    return [v for v in VIDEOS if v["status"] == "done"]
""")

code(r"""
import torch, matplotlib.pyplot as plt
import torchaudio
if not hasattr(torchaudio, "list_audio_backends"): torchaudio.list_audio_backends = lambda: ["soundfile"]
from speechbrain.inference.speaker import EncoderClassifier
SPK = EncoderClassifier.from_hparams("speechbrain/spkrec-ecapa-voxceleb", savedir="/content/ecapa",
                                     run_opts={"device": "cuda" if torch.cuda.is_available() else "cpu"})

def show(paths, title):
    paths = [p for p in paths if os.path.exists(p)][:8]
    if not paths: return
    fig, ax = plt.subplots(1, len(paths), figsize=(2 * len(paths), 2.3)); ax = np.atleast_1d(ax)
    for a, p in zip(ax, paths): a.imshow(cv2.imread(p)[:, :, ::-1]); a.axis("off")
    fig.suptitle(title); plt.show()

def build(done):
    people, raw = [], {}
    for v in done:
        vid = v["video_id"]; z = np.load(f"{RAW}/faces_{vid}.npz"); raw[vid] = z
        people += C.video_people(vid, z["emb"], z["t"])
    res = C.score_clusters(people, C.cluster_across(people), {})
    thumbs = {t: thumbnail(t) for t in THUMB_IDS}
    ref, n_ref, n_second = C.reference_face(list(thumbs.values()))
    if ref is not None:
        np.save(f"{OUT}/thumbnail_face.npy", ref)
        show([f"{RAW}/crops/thumb_{t}.jpg" for t, e in thumbs.items() if C.thumb_has(e, ref)],
             f"Thumbnail face: in {n_ref} of {len(thumbs)} top thumbnails (next face: {n_second})")
    # A photo from the leader photos notebook, if there is one, is the first reference: a loose match picks
    # the video face, then that face's own average (tight) becomes the signature.
    photo_ref, photo_row = None, None
    pp = f"{ROOT}/leader_photos/photos.csv"
    if os.path.exists(pp):
        import photo_core as PC
        rows = [r for r in csv.DictReader(open(pp)) if r.get("photo_url")]
        photo_row = PC.find_leader(LEADER, rows)
        if photo_row:
            img = cv2.imread(f"{ROOT}/leader_photos/{photo_row['person_id']}.jpg")
            fs = faces_in(img, min_px=30) if img is not None else []
            if fs:
                big = max(fs, key=lambda f: (f[1][2] - f[1][0]) * (f[1][3] - f[1][1]))
                photo_ref = big[0]; np.save(f"{OUT}/photo_face.npy", photo_ref)
                show([f"{ROOT}/leader_photos/{photo_row['person_id']}.jpg"], f"Reference photo: {photo_row['name']} ({photo_row['photo_source']})")
    if photo_ref is not None:
        best, verdict = C.choose_with_ref(res, photo_ref, len(done), sim=0.3)
        verdict = "photo: " + verdict
        if ref is not None and best is not None and float(best["centroid"] @ ref) < 0.4:
            verdict += " (the top thumbnail face is someone else)"
    else:
        best, verdict = C.choose_with_ref(res, ref, len(done))
        verdict = "thumbnails: " + verdict
    with open(f"{OUT}/clusters.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["rank", "n_videos", "seconds", "videos"])
        for r, c in enumerate(res[:30], 1):
            w.writerow([r, c["n_videos"], c["seconds"], " ".join(c["videos"])])
    gid = {id(p): g for p, g in zip(people, C.cluster_across(people))}
    for r, c in enumerate(res[:3], 1):   # top three faces, to eyeball
        crops = [f"{RAW}/crops/{p['video_id']}_{p['local']}.jpg" for p in people if gid[id(p)] == c["gid"]]
        show(crops, f"#{r}: in {c['n_videos']} videos, {c['seconds']} s on screen")
    summary = {"leader": LEADER, "query": QUERY, "videos_processed": len(done), "verdict": verdict,
               "thumbnail_face_in": n_ref, "thumbnails_checked": len(thumbs), "next_face_in": n_second,
               "reference_photo": photo_row["person_id"] + " " + photo_row["name"] if photo_row and photo_ref is not None else ""}
    if best is None:
        json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1); print(verdict); return
    cen = best["centroid"]; np.save(f"{OUT}/face_signature.npy", cen)
    for p in people:
        if gid[id(p)] == best["gid"]:
            src = f"{RAW}/crops/{p['video_id']}_{p['local']}.jpg"
            if os.path.exists(src): cv2.imwrite(f"{OUT}/face_crops/{p['video_id']}.jpg", cv2.imread(src))
    show(sorted(glob.glob(f"{OUT}/face_crops/*.jpg")), f"Chosen face ({verdict})")
    # Where the leader's face is on screen in each video
    segs_all, wins = [], []
    for v in done:
        vid = v["video_id"]; z = raw[vid]
        hit = z["t"][(z["emb"] @ cen) >= FACE_SIM] if len(z["emb"]) else []
        segs = C.segments(hit)
        if not segs: continue
        segs_all += [(vid, a, b) for a, b in segs]
        wins += [(vid, a, b) for a, b in C.windows(segs)]
    with open(f"{OUT}/segments.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["video_id", "start_sec", "end_sec", "url"])
        for vid, a, b in segs_all: w.writerow([vid, round(a, 1), round(b, 1), f"https://youtu.be/{vid}?t={int(a)}"])
    # Voice: only while the face is on screen, then drop windows unlike the rest
    embs = []
    for vid in sorted(set(w[0] for w in wins)):
        pcm = audio(vid).astype(np.float32) / 32768
        ws = [(a, b) for x, a, b in wins if x == vid]
        clips = [pcm[int(a * 16000):int(b * 16000)] for a, b in ws]
        clips = [(ab, c) for ab, c in zip(ws, clips) if len(c) == 48000]
        for i in range(0, len(clips), 64):
            batch = torch.tensor(np.stack([c for _, c in clips[i:i + 64]]))
            e = SPK.encode_batch(batch).squeeze(1).cpu().numpy()
            embs += [(vid, ab[0], ab[1], x) for (ab, _), x in zip(clips[i:i + 64], e)]
    summary.update({"face": {k: best[k] for k in ["n_videos", "seconds"]},
                    "videos_with_leader": len(set(s[0] for s in segs_all)), "segments": len(segs_all)})
    if embs:
        sig, keep, sims = C.refine_voice(np.stack([e[3] for e in embs]))
        np.save(f"{OUT}/voice_signature.npy", sig)
        with open(f"{OUT}/voice_windows.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["video_id", "start_sec", "end_sec", "similarity", "kept"])
            for (vid, a, b, _), s, k in zip(embs, sims, keep): w.writerow([vid, a, b, round(float(s), 3), int(k)])
        share = float(keep.mean())
        summary["voice"] = {"windows": len(embs), "kept": int(keep.sum()), "share_kept": round(share, 2),
                            "verdict": "ok" if share >= 0.5 else "uncertain: voice changes a lot while the face is on screen"}
    json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1)
    print(json.dumps(summary, indent=1)); print("Saved in", OUT)
""")

md("## Step 1: quick test on 4 videos\nLook at the pictures under **Chosen face**. They should all be the leader. The top three recurring faces are shown above them for comparison.")
code(r"""
build(run(4))
""")

md("## Step 2: the full run, 25 videos (skips what step 1 already did)")
code(r"""
build(run(25))
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
      "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(os.path.join(HERE, "leader_signature.ipynb"), "w"), indent=1, ensure_ascii=False)
print("wrote", len(cells), "cells")
