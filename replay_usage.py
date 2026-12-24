"""Generate the teacher baseline and platform logs in one seed-11 simulation.

The only weekly inputs are four repeat counts. This is one compatible
calculation. No file is opened and no session-level outcomes are printed.
"""

from hashlib import sha256

import numpy as np

from replay_teacher import EXPECTED, demographics, digest, draw_group

EXTRAS = {6: 4, 9: 3, 10: 9, 14: 2}
LOG_HASH = "9204d36d1277e8623ec0b6e51693019d8070cf296e9290fc8ce9fbb19a61cc37"


def prepare(seed=11):
    rng, level, area, institution = demographics(seed)
    groups = []
    for _ in range(2):
        groups.append(draw_group(rng))
        # An empirically compatible gap. These draws do not predict post-test responses.
        rng.random(96)
        rng.standard_normal(1440)
    return rng, (level, area, institution), np.vstack(groups)


def generate_week(rng, remote, extra):
    active = max(1, min(60, int(rng.normal(28, 5))))
    selected = rng.permutation(60)[:active]
    times = np.ones(active, dtype=int)
    if extra:
        times += rng.multinomial(extra, np.full(active, 1 / active))
    people = np.repeat(selected, times)
    records = []
    for person in people:
        rural = remote[person]
        duration = max(5, rng.lognormal(2.6, 0.45))
        total = max(1, rng.poisson(6))
        chance = rng.normal(0.35 if rural else 0.20, 0.04)
        offline = rng.binomial(total, min(1, max(0, chance)))
        deferred = rng.binomial(offline, 0.78)
        lost = rng.binomial(offline - deferred, 0.12)
        latency = rng.lognormal(3.1, 0.45) if deferred else 0
        u, v, z = rng.random(3)
        records.append(
            [
                round(duration, 2),
                total,
                offline,
                total - offline,
                deferred,
                lost,
                round(latency, 2),
                u < 0.72,
                v < 0.66,
                z > (0.90 if rural else 0.82),
            ]
        )
    return people, np.asarray(records, dtype=float)


def run_weeks(rng, area, extras=None):
    extras = EXTRAS if extras is None else extras
    remote = area[:60] == "Remote_Rural_Hamlet"
    return [generate_week(rng, remote, extras.get(i, 0)) for i in range(1, 17)]


def reproduce(seed=11, shift=0, extras=None):
    rng, attrs, baseline = prepare(seed)
    if shift:
        rng.random(shift)
    return attrs, baseline, run_weeks(rng, attrs[1], extras)


def log_digest(weeks):
    # Rows encode week (one-based), participant position (zero-based),
    # then the ten numerical fields with times in hundredths. Signed int32 LE.
    scale = np.array([100, 1, 1, 1, 1, 1, 100, 1, 1, 1])
    entries = [
        np.column_stack((np.full(len(p), i), p, np.rint(d * scale)))
        for i, (p, d) in enumerate(weeks, 1)
    ]
    return sha256(np.vstack(entries).astype("<i4").tobytes()).hexdigest()


if __name__ == "__main__":
    _, base, history = reproduce()
    assert digest(base) == EXPECTED
    print("Generated weekly totals", [len(p) for p, _ in history])
    print("Generated session fields", sum(d.size for _, d in history))
    print("Session digest", log_digest(history))
    assert log_digest(history) == LOG_HASH
