"""Pure logic for the leader face/voice signature notebook (no downloads, no models).
Embeddings are L2-normalised float vectors; similarity = dot product."""
import re
import numpy as np


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return s or "leader"


def pick_videos(entries, n, min_sec=120, max_sec=3 * 3600):
    """entries: dicts from a yt-dlp search (id, title, view_count, duration).
    Keep real-length videos, highest views first, no repeats."""
    seen, out = set(), []
    good = [e for e in entries if e.get("id") and e["id"] not in seen
            and (e.get("duration") or 0) >= min_sec and (e.get("duration") or 0) <= max_sec]
    good.sort(key=lambda e: -(e.get("view_count") or 0))
    for e in good:
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        out.append(e)
        if len(out) >= n:
            break
    return out


def _norm(x):
    x = np.asarray(x, dtype=np.float32)
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9)


def cluster_within_video(emb, eps=0.55, min_samples=3):
    """Group one video's face embeddings into people. Returns labels (-1 = noise)."""
    from sklearn.cluster import DBSCAN
    if len(emb) == 0:
        return np.zeros(0, dtype=int)
    return DBSCAN(eps=eps, min_samples=min_samples, metric="cosine").fit(_norm(emb)).labels_


def video_people(video_id, emb, times):
    """Per video: one row per person seen, with mean face and seconds on screen."""
    labels = cluster_within_video(emb)
    rows = []
    for lab in sorted(set(labels.tolist()) - {-1}):
        m = labels == lab
        rows.append({"video_id": video_id, "local": int(lab),
                     "seconds": int(len(set(np.asarray(times)[m].round().tolist()))),
                     "centroid": _norm(np.asarray(emb)[m].mean(0))})
    return rows


def cluster_across(people, threshold=0.55):
    """Join the same person across videos. Returns a global id per people row."""
    if not people:
        return []
    if len(people) == 1:
        return [0]
    from sklearn.cluster import AgglomerativeClustering
    X = np.stack([p["centroid"] for p in people])
    ag = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                 distance_threshold=threshold)
    return ag.fit_predict(X).tolist()


def score_clusters(people, gids, thumbs, thumb_sim=0.4):
    """thumbs: {video_id: array of thumbnail face embeddings (may be empty)}.
    Score = videos the face appears in + thumbnails it appears in; seconds breaks ties."""
    out = {}
    for p, g in zip(people, gids):
        c = out.setdefault(g, {"gid": g, "videos": set(), "seconds": 0, "cents": []})
        c["videos"].add(p["video_id"])
        c["seconds"] += p["seconds"]
        c["cents"].append(p["centroid"] * max(p["seconds"], 1))
    res = []
    for g, c in out.items():
        cen = _norm(np.sum(c["cents"], 0))
        tv = [v for v, t in thumbs.items() if len(t) and float((_norm(t) @ cen).max()) >= thumb_sim]
        res.append({"gid": g, "n_videos": len(c["videos"]), "n_thumbs": len(tv),
                    "seconds": c["seconds"], "centroid": cen,
                    "videos": sorted(c["videos"]), "thumb_videos": sorted(tv)})
    res.sort(key=lambda r: (-(r["n_videos"] + r["n_thumbs"]), -r["seconds"]))
    return res


def choose(res, n_processed, min_share=0.5):
    """Best cluster and a verdict. Uncertain if it is in fewer than half the videos."""
    if not res:
        return None, "uncertain: no faces found"
    best = res[0]
    share = best["n_videos"] / max(n_processed, 1)
    if share < min_share:
        return best, f"uncertain: top face in only {best['n_videos']} of {n_processed} videos"
    if len(res) > 1 and res[1]["n_videos"] + res[1]["n_thumbs"] == best["n_videos"] + best["n_thumbs"]:
        return best, "uncertain: two faces tie"
    return best, "ok"


def thumb_has(thumb_emb, centroid, thumb_sim=0.4):
    return bool(len(thumb_emb)) and float((_norm(thumb_emb) @ centroid).max()) >= thumb_sim


def segments(times, gap=3.0, min_len=2.0):
    """Seconds where the leader's face is on screen -> [(start, end)] ranges."""
    t = sorted(set(float(x) for x in times))
    segs, s, prev = [], None, None
    for x in t:
        if s is None:
            s = prev = x
        elif x - prev <= gap:
            prev = x
        else:
            segs.append((s, prev + 1.0))
            s = prev = x
    if s is not None:
        segs.append((s, prev + 1.0))
    return [(a, b) for a, b in segs if b - a >= min_len]


def windows(segs, win=3.0):
    """Cut ranges into fixed voice windows."""
    out = []
    for a, b in segs:
        x = a
        while x + win <= b + 1e-6:
            out.append((x, x + win))
            x += win
    return out


def refine_voice(emb, keep_sim=0.5, rounds=2):
    """Mean voice, then drop windows unlike it (anchor talking over the face), repeat.
    Returns (signature, keep mask, similarity to signature)."""
    E = _norm(emb)
    keep = np.ones(len(E), dtype=bool)
    for _ in range(rounds):
        if keep.sum() == 0:
            break
        sig = _norm(E[keep].mean(0))
        sims = E @ sig
        keep = sims >= keep_sim
    sig = _norm(E[keep].mean(0)) if keep.sum() else _norm(E.mean(0))
    return sig, keep, E @ sig


def reference_face(thumb_faces, sim=0.4, min_thumbs=3, lead=1.5):
    """thumb_faces: face embeddings from the thumbnails of the top 20-30 search results.
    The leader's face is the one found in the most thumbnails (not every thumbnail needs it).
    It must be in at least `min_thumbs` and clearly ahead of the next face (`lead` times).
    Returns (reference or None, thumbnails it is in, thumbnails the runner-up is in)."""
    T = [_norm(np.asarray(t).reshape(-1, np.asarray(t).shape[-1])) for t in thumb_faces if len(t)]
    cands = []
    for i, t in enumerate(T):
        for f in t:
            hits = [u[int((u @ f).argmax())] for u in T if (u @ f).max() >= sim]
            cands.append((len(hits), -i, _norm(np.mean(hits, 0))))
    if not cands:
        return None, 0, 0
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
    n, _, ref = cands[0]
    second = max([c[0] for c in cands if float(c[2] @ ref) < sim] or [0])
    if n < min_thumbs or n < lead * second:
        return None, n, second
    return ref, n, second


def choose_with_ref(res, ref, n_processed, sim=0.4, min_share=0.5):
    """Pick the video face that matches the thumbnail reference face.
    No reference, or nothing matches: fall back to the most common face and say uncertain."""
    if not res:
        return None, "uncertain: no faces found"
    if ref is not None:
        m = [r for r in res if float(r["centroid"] @ ref) >= sim]
        if m:
            best = max(m, key=lambda r: (r["n_videos"], r["seconds"]))
            if best["n_videos"] / max(n_processed, 1) < min_share:
                return best, f"ok, but the thumbnail face is in only {best['n_videos']} of {n_processed} videos"
            return best, "ok"
        best, _ = choose(res, n_processed, min_share)
        return best, "uncertain: thumbnail face not found in the videos, used the most common face"
    best, _ = choose(res, n_processed, min_share)
    return best, "uncertain: no face common to the top thumbnails, used the most common face"
