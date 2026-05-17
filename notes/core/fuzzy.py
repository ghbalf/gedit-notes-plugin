"""Pure fuzzy subsequence ranking. No gi imports."""


def _score(q, text):
    if not q:
        return 0
    score = 0
    ti = 0
    streak = 0
    for ch in q:
        idx = text.find(ch, ti)
        if idx == -1:
            return None
        if idx == ti and ti != 0:
            streak += 1
            score += 2 + streak
        else:
            streak = 0
            score += 1
        if idx == 0 or text[idx - 1] in " /-_":
            score += 3
        ti = idx + 1
    return score


def rank(query, candidates):
    q = query.lower()
    scored = []
    for c in candidates:
        s = _score(q, c.lower())
        if s is not None:
            scored.append((s, c))
    scored.sort(key=lambda t: (-t[0], len(t[1]), t[1]))
    return [c for _, c in scored]
