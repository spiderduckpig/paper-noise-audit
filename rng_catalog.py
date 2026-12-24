"""Forward statistical simulations for specified integer seeds. No saved states required."""

import numpy as np
from scipy.special import ndtri


def r_uniform(seed, n):
    """Emulate R's set.seed(seed) with Mersenne-Twister plus runif(n)."""
    x = int(seed) % (2**32)
    states = []
    for i in range(51 + 624):
        x = (69069 * x + 1) % (2**32)
        if i >= 51:
            states.append(x)
    rng = np.random.RandomState(0)
    rng.set_state(("MT19937", np.array(states, dtype=np.uint32), 624, 0, 0.0))
    u = rng.randint(0, 2**32, size=n, dtype=np.uint32).astype(float) / 2**32
    return np.maximum(u, 0.5 / (2**32 - 1))


def r_normal(seed, n):
    """R default normal inversion with two adjacent uniform draws."""
    u = r_uniform(seed, n * 2)
    a = 2**27
    return ndtri((np.floor(a * u[::2]) + u[1::2]) / a)
