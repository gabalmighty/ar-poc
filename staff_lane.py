"""Ephemeral body tracks. Geometry stays in unmirrored normalized coordinates."""

import uuid
from collections import Counter, deque
from dataclasses import dataclass, field

from staff_vision import Match

MAX_GAP = 0.60


def center(box):
    l, t, r, b = box
    return (l + r) / 2, (t + b) / 2


def overlap(a, b):
    x, y, r, s = a
    i, j, u, v = b
    area = max(0, min(r, u) - max(x, i)) * max(0, min(s, v) - max(y, j))
    return area / ((r - x) * (s - y) + (u - i) * (v - j) - area)


def unique_pairs(edges):
    """Drop both ends of a competing assignment rather than breaking a tie."""
    left = Counter(i for i, _ in edges)
    right = Counter(j for _, j in edges)
    return {i: j for i, j in edges if left[i] == right[j] == 1}


def associate(bodies, faces):
    edges = []
    for i, (l, t, r, b) in enumerate(bodies):
        for j, face in enumerate(faces):
            x, y = center(face)
            if l <= x <= r and t <= y <= t + 0.45 * (b - t):
                edges.append((i, j))
    return unique_pairs(edges)


@dataclass
class Track:
    box: tuple
    votes: deque = field(default_factory=lambda: deque(maxlen=5))
    armed: int = 0
    tentative: int = 0
    candidate: str = ""

    def vote(self, now, match, cfg):
        while self.votes and now - self.votes[0][0] > 1:
            self.votes.popleft()
        if not match.identity or (self.votes and match.identity != self.votes[-1][1]):
            self.votes.clear()
        if not match.identity:
            return ""
        self.votes.append((now, match.identity))
        return match.identity if len(self.votes) >= cfg.agreement else ""

    def transition(self, cfg, name):
        anchor = center(self.box)[0 if cfg.vertical else 1]
        delta = anchor - cfg.line
        # Include the exact edges even after float32 camera-coordinate scaling.
        side = 0 if abs(delta) <= cfg.band + 1e-7 else (1 if delta > 0 else -1)
        if not side or side == self.armed:
            self.tentative = 0
        elif self.tentative != side:
            self.tentative = side
            self.candidate = name
        else:
            origin = self.armed
            self.armed, self.tentative = side, 0
            if origin:
                direction = "IN" if (side > 0) != cfg.reverse else "OUT"
                return direction, name if name == self.candidate else ""


class Lane:
    def __init__(self, cfg):
        self.cfg = cfg
        self.reset()

    def reset(self):
        self.counts = Counter()
        self.distinct = set()
        self.disconnect()

    def disconnect(self):
        self.tracks = []
        self.last = None

    def step(self, seq, now, bodies, faces, matches):
        if self.last:
            if seq <= self.last[0] or now <= self.last[1]:
                return {}, []
            if now - self.last[1] > MAX_GAP:
                self.disconnect()
        self.last = seq, now
        # No grace period after a missing body. Multiple plausible predecessors
        # or successors invalidate motion as well as all recognition evidence.
        edges = [
            (i, j)
            for i, box in enumerate(bodies)
            for j, old in enumerate(self.tracks)
            if overlap(box, old.box) >= 0.24
        ]
        links = unique_pairs(edges)
        paired = associate(bodies, faces)
        candidates = Counter(m.identity for m in matches if m.identity)
        tracks, accepted, crossings = [], {}, []
        for i, box in enumerate(bodies):
            track = self.tracks[links[i]] if i in links else Track(box)
            track.box = box
            tracks.append(track)
            j = paired.get(i)
            match = matches[j] if j is not None else Match("UNKNOWN")
            if candidates[match.identity] > 1:
                match = Match("UNCERTAIN")
            name = track.vote(now, match, self.cfg)
            if name:
                accepted[j] = name
            crossing = track.transition(self.cfg, name)
            if crossing:
                direction, staff = crossing
                self.counts[direction] += 1
                if staff:
                    self.distinct.add(staff)
                    crossings.append((str(uuid.uuid4()), staff, direction))
        self.tracks = tracks
        return accepted, crossings
