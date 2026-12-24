"""Twelve reviewers at once (#2721): a finished run's place is taken without waiting out the runs still going."""
import os

import review_loop_state as rls

COMMIT = "a" * 40
JOBS = ["look-%d" % n for n in range(14)]


def job(key, root):
    return {"key": key, "kind": "look", "prompt": "read it", "commit": COMMIT, "repoRoot": root, "diffBase": "b" * 40,
            "seat": {"vendor": "codex", "model": "m", "effort": "high", "role": "reviewer"}, "named": None,
            "extra": None}


class Dispatch:
    """One of the first twelve runs ends at its first poll; no other ever ends. Time passes only as a dispatch waits."""

    def __init__(self):
        self.now, self.seen, self.going, self.peak = 0, {}, set(), 0
        self.finished_at, self.launched_at, self.going_then = None, {}, None

    def __call__(self, **kwargs):
        key = kwargs["order_id"].split("-", 2)[2].rsplit("-", 1)[0]
        if key not in self.seen:
            os.makedirs(kwargs["run_dir"], exist_ok=True)
            with open(os.path.join(kwargs["run_dir"], "journal"), "w", encoding="utf-8") as fh:
                fh.write("opened\n")
            self.launched_at[key] = self.now
            if key == JOBS[12]:
                self.going_then = set(self.going)
            self.going.add(key)
            self.peak = max(self.peak, len(self.going))
        self.seen[key] = self.seen.get(key, 0) + 1
        self.now += kwargs["max_wait"]
        if key == JOBS[0] and self.seen[key] == 2:
            self.going.discard(key)
            self.finished_at = self.now
            return {"ok": True, "terminal": True, "attempts": 1, "resultKind": "look", "look": {"findings": []},
                    "engagement": {"read": "engaged"}, "sanitizedView": {"headSha": COMMIT}}
        return {"ok": False, "terminal": False, "reason": "running"}


def test_a_finished_runs_place_is_taken_without_waiting_out_the_others(tmp_path):
    # axis: the refill; a thirteenth run held back by the runs still going
    fake = Dispatch()
    got = rls.ask_all(str(tmp_path), rls.new({}), [job(key, str(tmp_path)) for key in JOBS], max_wait=1000,
                      dispatch=fake, head=lambda root: COMMIT, clock=lambda: fake.now)
    assert got is None
    assert JOBS[12] in fake.launched_at, sorted(fake.launched_at)
    assert fake.going_then == set(JOBS[1:12])
    assert fake.peak == 12
    assert fake.launched_at[JOBS[12]] - fake.finished_at <= 11 * 3
