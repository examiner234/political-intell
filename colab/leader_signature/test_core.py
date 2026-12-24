import numpy as np
import sig_core as C
rng = np.random.default_rng(0)
D = 512
def person(): v = rng.normal(size=D); return v / np.linalg.norm(v)
def faces(p, n, noise=0.035): return C._norm(p + rng.normal(scale=noise, size=(n, D)))
L = person(); anchors = [person() for _ in range(10)]
people, thumbs = [], {}
for i in range(10):
    vid = f"v{i}"; emb, t = [], []
    if i < 8:  # leader in 8 of 10 videos, short time
        emb.append(faces(L, 60)); t += list(range(0, 60))
    emb.append(faces(anchors[i], 300)); t += list(range(100, 400))  # different anchor each, long time
    if i < 3: emb.append(faces(anchors[0], 300)); t += list(range(500, 800))  # anchor 0 repeats in 3
    people += C.video_people(vid, np.vstack(emb), np.array(t, float))
    thumbs[vid] = faces(L, 1, 0.05) if i < 7 else np.zeros((0, D))
g = C.cluster_across(people)
res = C.score_clusters(people, g, thumbs)
best, verdict = C.choose(res, 10)
assert verdict == "ok", verdict
assert float(best["centroid"] @ L) > 0.95 and best["n_videos"] == 8 and best["n_thumbs"] == 7, best
assert C.thumb_has(thumbs["v0"], best["centroid"]) and not C.thumb_has(thumbs["v8"], best["centroid"])
# uncertain when no face is common
p2 = []
for i in range(6): p2 += C.video_people(f"w{i}", faces(person(), 50), np.arange(50.))
b2, v2 = C.choose(C.score_clusters(p2, C.cluster_across(p2), {}), 6)
assert v2.startswith("uncertain"), v2
assert C.segments([0,1,2,3,10,11,12,13,14,30]) == [(0,4.0),(10,15.0)]
assert C.windows([(0, 7.0)]) == [(0,3.0),(3,6.0)]
V = person(); A = person()
ve = np.vstack([faces(V, 40, 0.03), faces(A, 10, 0.03)])
sig, keep, sims = C.refine_voice(ve)
assert keep[:40].all() and not keep[40:].any() and float(sig @ V) > 0.95
picked = C.pick_videos([{"id":"a","view_count":5,"duration":600},{"id":"b","view_count":9,"duration":30},
                        {"id":"c","view_count":7,"duration":900},{"id":"a","view_count":5,"duration":600}], 5)
assert [e["id"] for e in picked] == ["c","a"], picked
assert C.slug("K. Chandrashekar Rao") == "k_chandrashekar_rao"
print("all tests pass", best["n_videos"], best["n_thumbs"], best["seconds"])
# thumbnail reference: leader in 12 of 25 thumbnails, scattered anchors, one anchor in 4
A1 = person()
th = []
for i in range(25):
    f = []
    if i % 2 == 0: f.append(faces(L, 1))
    if i % 6 == 1: f.append(faces(A1, 1))
    if i % 5 == 3: f.append(faces(person(), 1))
    th.append(np.vstack(f) if f else np.zeros((0, D)))
ref, n, second = C.reference_face(th)
assert n == 13 and second == 4 and float(ref @ L) > 0.8, (n, second)
r0, n0, s0 = C.reference_face([faces(A1,1), faces(person(),1), np.zeros((0, D)), faces(A1,1)])
assert r0 is None and n0 == 2   # nothing clearly common
b, v = C.choose_with_ref(res, ref, 10); assert v == "ok" and float(b["centroid"] @ L) > 0.95, v
ra = C._norm(anchors[5] + 0.01)  # reference points to a less common face: still chosen
b, v = C.choose_with_ref(res, ra, 10); assert float(b["centroid"] @ anchors[5]) > 0.9 and v.startswith("ok, but"), v
b, v = C.choose_with_ref(res, None, 10); assert v.startswith("uncertain") and float(b["centroid"] @ L) > 0.95
print("thumbnail reference tests pass")
