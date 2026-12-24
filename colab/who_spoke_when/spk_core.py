"""Pure logic for the who-spoke-when notebook: voice turns, lip-motion linking of voice to face,
and a lasting people database with Unknown N ids. No downloads, no models."""
import numpy as np


def _norm(x):
    x = np.asarray(x, dtype=np.float32)
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9)


def voice_windows(speech, win=1.5, hop=0.75):
    """speech: [(start, end)] seconds from voice activity. Returns [(a, b)] windows inside speech."""
    out = []
    for s, e in speech:
        if e - s < win:
            if e - s >= 0.8:
                out.append((s, e))
            continue
        x = s
        while x + win <= e + 1e-6:
            out.append((x, x + win))
            x += hop
    return out


def cluster_voices(emb, threshold=0.6):
    """Group voice windows into speakers. Returns labels."""
    if len(emb) < 2:
        return np.zeros(len(emb), dtype=int)
    from sklearn.cluster import AgglomerativeClustering
    return AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                   distance_threshold=threshold).fit_predict(_norm(emb))


def turns(windows, labels, gap=0.8):
    """Merge windows of the same speaker that touch into turns [(start, end, label)]."""
    items = sorted(zip(windows, labels), key=lambda x: x[0][0])
    out = []
    for (a, b), l in items:
        if out and out[-1][2] == l and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b, int(l)])
    return [tuple(t) for t in out]


def lip_motion(times, labels, mouth, eyes, max_dt=0.5):
    """Per face: (time, motion) where motion = change in the mouth patch between samples
    minus change in the eye patch (head and camera movement). mouth/eyes: small grey patches."""
    by = {}
    order = np.argsort(times)
    last = {}
    for k in order:
        l = int(labels[k])
        if l < 0:
            continue
        if l in last and 0 < times[k] - times[last[l]] <= max_dt:
            j = last[l]
            m = float(np.abs(mouth[k].astype(np.float32) - mouth[j].astype(np.float32)).mean())
            e = float(np.abs(eyes[k].astype(np.float32) - eyes[j].astype(np.float32)).mean())
            by.setdefault(l, []).append((float(times[k]), m - e))
        last[l] = k
    return {l: np.array(v, dtype=np.float32) for l, v in by.items()}


def link(turn_list, motion, min_presence=0.3, margin=1.0):
    """For each voice, the face whose lips move most while that voice talks, compared with
    how much the same face's lips move when that voice is quiet. Returns {voice: face}."""
    voices = sorted(set(t[2] for t in turn_list))
    allm = np.concatenate([m[:, 1] for m in motion.values()]) if motion else np.zeros(1)
    base = float(allm.mean())   # used when a face is only on screen while that voice talks
    out = {}
    for v in voices:
        spans = [(a, b) for a, b, l in turn_list if l == v]
        total = sum(b - a for a, b in spans)
        best, best_s = None, margin
        for f, mv in motion.items():
            inside = np.zeros(len(mv), dtype=bool)
            for a, b in spans:
                inside |= (mv[:, 0] >= a) & (mv[:, 0] < b)
            if inside.sum() < 3:
                continue
            seen = len(set(np.round(mv[inside, 0]).tolist()))
            if seen < min_presence * total:
                continue
            quiet = mv[~inside, 1].mean() if (~inside).sum() >= 3 else base
            s = float(mv[inside, 1].mean() - quiet)
            if s > best_s:
                best, best_s = f, s
        if best is not None:
            out[v] = best
    return out


class PeopleDB:
    """Lasting list of people across videos. Each has a face and/or voice embedding.
    New people get ids unknown_1, unknown_2, ...; a names table renames them everywhere."""

    def __init__(self, people=None, face_sim=0.45, voice_sim=0.6):
        self.people = people or []
        self.face_sim, self.voice_sim = face_sim, voice_sim

    def _best(self, kind, emb, sim):
        best, bs = None, sim
        for p in self.people:
            if p.get(kind) is not None:
                s = float(np.dot(_norm(p[kind]), _norm(emb)))
                if s >= bs:
                    best, bs = p, s
        return best

    def new_id(self):
        n = [int(p["id"].split("_")[1]) for p in self.people if p["id"].startswith("unknown_")]
        return f"unknown_{max(n, default=0) + 1}"

    def add_named(self, pid, name, face=None, voice=None):
        if any(p["id"] == pid for p in self.people):
            return
        self.people.append({"id": pid, "name": name, "face": None if face is None else _norm(face).tolist(),
                            "voice": None if voice is None else _norm(voice).tolist(), "n_face": 1, "n_voice": 1})

    def _update(self, p, kind, emb):
        n = p.get("n_" + kind, 0)
        old = np.zeros_like(emb) if p.get(kind) is None else np.asarray(p[kind])
        p[kind] = _norm((old * n + _norm(emb)) / (n + 1)).tolist()
        p["n_" + kind] = n + 1

    def assign(self, faces, voices, links):
        """faces: {local_face: emb}, voices: {local_voice: emb}, links: {voice: face}.
        Returns ({local_face: person_id}, {local_voice: person_id})."""
        fmap, vmap = {}, {}
        for f, e in faces.items():
            p = self._best("face", e, self.face_sim)
            if p is None:
                p = {"id": self.new_id(), "name": "", "face": None, "voice": None}
                self.people.append(p)
            self._update(p, "face", e)
            fmap[f] = p["id"]
        for v, e in voices.items():
            if v in links and links[v] in fmap:
                p = next(q for q in self.people if q["id"] == fmap[links[v]])
            else:
                p = self._best("voice", e, self.voice_sim)
                if p is None:
                    p = {"id": self.new_id(), "name": "", "face": None, "voice": None}
                    self.people.append(p)
            self._update(p, "voice", e)
            vmap[v] = p["id"]
        return fmap, vmap


def display_name(pid, people, names):
    """names: {person_id: name} from the editable names table; it wins over everything."""
    if names.get(pid):
        return names[pid]
    p = next((q for q in people if q["id"] == pid), None)
    if p and p.get("name"):
        return p["name"]
    return pid.replace("unknown_", "Unknown ") if pid.startswith("unknown_") else pid
