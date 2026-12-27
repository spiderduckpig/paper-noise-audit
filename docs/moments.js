/* Local feasibility check for summaries of single integer-valued items.
   Kept separate from the page so the arithmetic can be tested without a browser. */
const moments = (() => {
  "use strict";

  const examples = [
    {
      name: "Four survey items", n: 200, low: 1, high: 5, to: 500,
      rows: [
        ["2.98", "1.124", "-0.144", "-0.708"],
        ["3.63", "0.860", "-0.562", "0.402"],
        ["2.62", "1.328", "0.450", "-0.976"],
        ["3.24", "1.103", "-0.042", "-0.209"]
      ],
      note: "Imagine 200 people enrolled, but some skipped the survey. Could one smaller count explain all four rows?"
    },
    {
      name: "A rounding tie", n: 4, low: 1, high: 2, to: 40,
      rows: [["1.2", "0.500", "2.000", "4.000"], ["1.3", "0.500", "2.000", "4.000"]],
      note: "A mean of 1.25 is exactly halfway between 1.2 and 1.3. This check accepts either rounding direction."
    },
    {
      name: "Several possible counts", n: 23, low: 1, high: 5, to: 40,
      rows: [["3.0", "1.0", "0.0", "-1.0"]],
      note: "One decimal place leaves more room. Try changing 1.0 to 1.00 or clearing a shape statistic."
    }
  ];
  const defaults = {low: 1, high: 5, units: 0.5, sampleSD: true, shape: "adjusted", raw: false, ends: false};
  const maxN = 1000000;

  // All decimal fractions have a common denominator within a field. A final zero matters.
  function rounded(value, units = 0.5) {
    const text = value.trim().replaceAll("−", "-");
    if (text.length > 24) throw new Error("Use at most 24 characters per statistic, including the decimal point.");
    if (!/^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/.test(text)) {
      throw new Error("Enter a decimal with a point if needed. Keep any trailing zeros.");
    }
    if (units !== 0.5 && units !== 1 && units !== 0) throw new Error("Unknown rounding allowance.");
    const places = (text.split(".")[1] || "").length;
    const center = 2n * BigInt(text.replace(".", ""));
    const radius = BigInt(2 * units);
    return {lo: center - radius, hi: center + radius, d: 2n * 10n ** BigInt(places), places};
  }

  function intervals(values, units = 0.5) {
    const row = values.map((v, i) => i >= 2 && !v.trim() ? null : rounded(v, units));
    if (row[1].hi <= 0n) throw new Error("The SD interval must include positive values.");
    if (row[1].lo < 0n) row[1].lo = 0n;
    return row;
  }

  function endpoints(pair) {
    if (!pair) return "Omitted";
    return [pair.lo, pair.hi].map(x => {
      const digits = (5n * (x < 0n ? -x : x)).toString().padStart(pair.places + 2, "0");
      return (x < 0n ? "−" : "") + digits.slice(0, -1 - pair.places) + "." + digits.slice(-1 - pair.places);
    }).join(" to ");
  }

  const floor = (x, y) => x >= 0n ? x / y : -((-x + y - 1n) / y);
  const ceil = (x, y) => -floor(-x, y);
  // Only translate to Number after clamping to a small integer range.
  const lower = (x, cap) => x <= 0n ? 0 : x > BigInt(cap) ? cap + 1 : Number(x);
  const upper = (x, cap) => x < 0n ? -1 : x > BigInt(cap) ? cap : Number(x);
  function signedFloor(x, numerator, denominator) {
    // floor(x * sqrt(numerator / denominator)), with inclusive ties on the negative side.
    const a = x * x * numerator;
    const k = a / denominator;
    if (k === 0n) return x < 0n && a !== 0n ? -1n : 0n;
    let r = 1n << BigInt(Math.ceil(k.toString(2).length / 2));
    for (let next = (r + k / r) / 2n; next < r; next = (r + k / r) / 2n) r = next;
    return x >= 0n ? r : -r - (r * r * denominator === a ? 0n : 1n);
  }

  function convention(n, o) {
    let a = 1n, d = 1n, b = 1n, c = -3n, h = 1n;
    if (o.shape === "adjusted") {
      a = n * (n - 1n);
      d = (n - 2n) ** 2n;
      b = (n - 1n) * (n + 1n);
      c = -3n * (n - 1n) ** 2n;
      h = (n - 2n) * (n - 3n);
    } else if (o.shape === "rescaled") {
      a = (n - 1n) ** 3n;
      d = n ** 3n;
      b = (n - 1n) ** 2n;
      h = n * n;
      c = -3n * h;
    } else if (o.shape !== "moment") throw new Error("Unknown shape convention.");
    // Skewness is multiplied by sqrt(a/d), kurtosis becomes (b K + c)/h.
    return {divisor: o.sampleSD ? n - 1n : n, a, d, b, c: o.raw ? c + 3n * h : c, h};
  }

  // Stop expensive calculations explicitly. An interrupted search never means "no fit".
  class WorkLimit extends Error {}
  function tick(budget) {
    if (!budget) return;
    if (--budget.remaining < 0 || ((budget.remaining & 2047) === 0 && budget.expired?.())) throw new WorkLimit();
  }

  // Translate levels to 0,...,L. Use the integer sums of C(x,j) for j=1,2,3,4,
  // denoted by t,p,q,r. Thus U=2p+t, V=6q+6p+t, W=24r+36q+14p+t.
  // The following frequency checks use small integer arithmetic. With L <= 6 and
  // n <= 1,000,000 all products here are exact in Number. Divisors are small integers.
  function counts(n, t, p, q, left, right, L, budget) {
    if (L < 4) right = Math.min(right, 0);
    if (left > right) return false;
    // Hold the frequency at 6 fixed. For the remaining five or six levels the
    // nonnegative counts give linear bounds on r and on z, the frequency at 5.
    // Once the sixes are removed, p0 <= 2*t0, q0 <= p0 and 2*r0 <= q0.
    // Bound the number of fives in the same way using the remaining levels 0..4.
    const max6 = L === 6 ? Math.min(n, Math.floor(t/6), Math.floor(p/15), Math.floor(q/20), Math.floor(right/15)) : 0;
    const min6 = L === 6 ? Math.max(0, Math.ceil((p-2*t)/3), Math.ceil((q-p)/5), Math.ceil((2*left-q)/10)) : 0;
    for (let y = min6; y <= max6; y++) {
      tick(budget);
      const m = n - y, t0 = t - 6*y, p0 = p - 15*y, q0 = q - 20*y;
      const start = Math.max(0, left - 15*y);
      const stop = Math.min(right - 15*y, Math.floor(q0 / 2));
      const max5 = L >= 5 ? Math.min(m, Math.floor(t0/5), Math.floor(p0/10), Math.floor(q0/10), Math.floor(stop/5)) : 0;
      const min5 = Math.max(0, Math.ceil((2*p0-3*t0)/5), Math.ceil((3*q0-2*p0)/10), Math.ceil((4*start-q0)/10));
      if (start > stop || max5 < min5) continue;
      const A = m - t0 + p0 - q0, B = t0 - 2*p0 + 3*q0, C = p0 - 3*q0;
      // Frequencies 0..4 are A+r-z, B-4r+5z, C+6r-10z, q0-4r+10z, r-5z.
      // Enumerate the shorter interval and intersect inequalities for the other variable.
      if (stop - start < max5 - min5) {
        for (let r = start; r <= stop; r++) {
          tick(budget);
          const lo = Math.max(min5, Math.ceil((4*r-B)/5), Math.ceil((4*r-q0)/10));
          const hi = Math.min(max5, A+r, Math.floor((C+6*r)/10), Math.floor(r/5));
          if (lo <= hi) return true;
        }
      } else {
        for (let z = min5; z <= max5; z++) {
          tick(budget);
          const lo = Math.max(start, 5*z, z-A, Math.ceil((10*z-C)/6));
          const hi = Math.min(stop, Math.floor((B+5*z)/4), Math.floor((q0+10*z)/4));
          if (lo <= hi) return true;
        }
      }
    }
    return false;
  }

  const choose2 = x => x*(x-1)/2;
  const choose3 = x => x*(x-1)*(x-2)/6;
  const choose4 = x => x*(x-1)*(x-2)*(x-3)/24;
  // Visit the middle first when rounding leaves many consecutive possibilities.
  // Alternating right and left still visits every integer in the closed interval.
  const middleOut = (lo, hi, step) => Math.floor((lo+hi)/2) + (step % 2 ? (step+1)/2 : -step/2);
  function audit(row, n, options = {}, budget) {
    const o = {...defaults, ...options};
    const L = o.high - o.low;
    if (!Number.isSafeInteger(o.low) || !Number.isSafeInteger(o.high) || L < 1 || L > 6) {
      throw new Error("Use two through seven consecutive integer levels.");
    }
    if (!Number.isInteger(n) || n < 4 || n > maxN) throw new Error("Use a count from 4 to 1,000,000.");
    const N = BigInt(n);
    const {divisor, a, d, b, c, h} = convention(N, o);
    const [mean, sd, skew, kurt] = row;
    // If endpoints are required, reserve one of each before checking the remaining counts.
    const edge = o.ends ? L : 0, size = o.ends ? n - 2 : n;
    const P = choose2(edge), Q = choose3(edge), R = choose4(edge);
    const origin = N * BigInt(o.low);
    const tMin = ceil(N * mean.lo, mean.d), tMax = floor(N * mean.hi, mean.d);
    const t1 = Math.max(edge, lower(tMin - origin, n*L));
    const t2 = Math.min(edge + size*L, upper(tMax - origin, n*L));
    const finish = stage => ({fits: stage === "fit", stage, tMin: String(tMin), tMax: String(tMax)});
    let furthest = 0;
    tick(budget);
    for (let tStep = 0; tStep <= t2-t1; tStep++) {
      tick(budget);
      const t = middleOut(t1, t2, tStep);
      furthest = Math.max(furthest, 1);
      const T = BigInt(t), total = t - edge;
      // At fixed total the most even and most extreme scores bound the sum of squares.
      const x = Math.floor(total/size);
      const minP = P + size*choose2(x) + (total % size)*x;
      const maxP = P + Math.floor(total/L)*choose2(L) + choose2(total % L);
      const sdDen = sd.d ** 2n, shift = (T*T - N*T)*sdDen;
      const p1 = Math.max(minP, lower(ceil(shift + N*divisor*sd.lo**2n, 2n*N*sdDen), maxP));
      const p2 = upper(floor(shift + N*divisor*sd.hi**2n, 2n*N*sdDen), maxP);
      for (let pStep = 0; pStep <= p2-p1; pStep++) {
        tick(budget);
        const p = middleOut(p1, p2, pStep);
        const U = BigInt(2*p+t), D = N*U - T*T;
        if (D <= 0n) continue;
        furthest = Math.max(furthest, 2);
        let q1 = Q, q2 = Q + size*choose3(L);
        if (skew) {
          const base = 3n*N*T*U - 2n*T**3n - N*N*BigInt(6*p+t);
          const num = D**3n*d, den = a * skew.d**2n;
          q1 = Math.max(q1, lower(ceil(base - signedFloor(-skew.lo, num, den), 6n*N*N), q2));
          q2 = upper(floor(base + signedFloor(skew.hi, num, den), 6n*N*N), q2);
        }
        if (q1 > q2) continue;
        // Both x(x-j)(x-j-1) and (L-x)(x-j)(x-j-1) are nonnegative on integer levels.
        // These bounds also keep the search small when skewness is omitted.
        const u = 2*(p-P) + total, v0 = 6*(p-P) + total;
        for (let j = 0; j < L; j++) {
          const s = 2*j+1, v = j*(j+1);
          q1 = Math.max(q1, Q + Math.ceil((s*u - v*total - v0)/6));
          q2 = Math.min(q2, Q + Math.floor(((L+s)*u - (L*s+v)*total + L*v*size - v0)/6));
        }
        if (q1 > q2) continue;
        furthest = Math.max(furthest, 3);
        let k1, k2;
        if (kurt) {
          k1 = ceil((kurt.lo*h - c*kurt.d)*D*D, b*kurt.d);
          k2 = floor((kurt.hi*h - c*kurt.d)*D*D, b*kurt.d);
        }
        for (let step = 0; step <= q2-q1; step++) {
          tick(budget);
          const q = middleOut(q1, q2, step);
          let r1 = R, r2 = R + size*choose4(L);
          if (kurt) {
            const V = BigInt(6*q+6*p+t);
            const base = 4n*N*N*T*V - 6n*N*T*T*U + 3n*T**4n - N**3n*BigInt(36*q+14*p+t);
            r1 = Math.max(r1, lower(ceil(base+k1, 24n*N**3n), r2));
            r2 = upper(floor(base+k2, 24n*N**3n), r2);
          }
          if (r1 > r2) continue;
          furthest = 4;
          if (counts(size, total, p-P, q-Q, r1-R, r2-R, L, budget)) return finish("fit");
        }
      }
    }
    return finish(["mean", "sd", "third", "fourth", "counts"][furthest]);
  }
  return {examples, defaults, maxN, rounded, intervals, endpoints, audit, WorkLimit};
})();
