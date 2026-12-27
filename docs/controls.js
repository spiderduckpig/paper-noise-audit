// A fixed, synthetic example for offline use. test_site.cjs checks it against control_example.csv.
const controlTool = (() => {
  "use strict";

  const rows = [
    ["-1.720908", -3], ["-1.323775", -1], ["-0.926643", 1], ["-0.529510", 3],
    ["-1.423058", -3], ["-1.025926", -1], ["-0.628793", 1], ["-0.231661", 3],
    ["-0.827360", -3], ["-0.430227", -1], ["-0.033094", 1], ["0.364038", 3],
    ["-0.529510", -3], ["-0.132378", -1], ["0.264755", 1], ["0.661888", 3],
    ["0.066189", -3], ["0.463321", -1], ["0.860454", 1], ["1.257587", 3],
    ["0.860454", -3], ["1.257587", -1], ["1.654719", 1], ["2.051852", 3]
  ];
  const errors = ["0.0000005", "0.10", "0.15", "0.45", "0.60"];

  function settings(params) {
    const count = (key, min, fallback) => {
      const s = params.get(key);
      return /^[1-9]\d?$/.test(s) && +s >= min && +s <= rows.length ? +s : fallback;
    };
    const error = params.get("error");
    return {
      levels: params.get("levels") === "2" ? 2 : 3,
      two: count("two", 12, 12),
      three: count("three", 8, 14),
      placement: count("placement", 1, 1),
      error: errors.includes(error) ? error : errors[0]
    };
  }

  function command({two, three, error}) {
    return "control_margins.py control_example.csv --slopes 0.451 --r2 0.990 --levels 2 3" +
      " --counts " + two + " " + three + " --tolerance " + error + " --exact";
  }

  // Exact integer comparisons. Only the labels and drawing convert coordinates to floats.
  function root(n) {
    let x = n;
    for (let y = (x + n / x) / 2n; y < x; y = (x + n / x) / 2n) x = y;
    return x;
  }

  function intervals(error) {
    if (!errors.includes(error)) throw new RangeError("Choose a listed prediction allowance.");
    // The scores have zero mean. The positive printed slope and R² have half-unit
    // bounds [901, 903]/2000 and [1979, 1981]/2000, respectively.
    const squares = BigInt(rows.reduce((total, [, x]) => total + x * x, 0));
    const denom = 2000n * BigInt(rows.length - 1);
    const scale = 10n ** 12n;
    const low = root(1979n * squares * scale ** 2n / denom);
    const highNum = 1981n * squares * scale ** 2n;
    const highFloor = root(highNum / denom);
    const high = highFloor ** 2n * denom === highNum ? highFloor : highFloor + 1n;
    // Both slope endpoints and all predictions share this denominator.
    const unit = 10000000n * low * high;
    const minSlope = 901n * scale * 5000n * low;
    const maxSlope = 903n * scale * 5000n * high;
    const tolerance = BigInt(error.padEnd(9, "0").replace(".", "")) * low * high;
    const ranges = rows.map(([prediction, x]) => {
      const v = BigInt(prediction.replace(".", "")) * 10n * low * high;
      const a = BigInt(x) * minSlope, b = BigInt(x) * maxSlope;
      return [v - tolerance - (a > b ? a : b), v + tolerance - (a < b ? a : b)];
    });
    return {ranges, unit, minSlope, maxSlope};
  }

  const inside = ([lo, hi], point) => lo <= point && point <= hi;

  function coverage(ranges, k) {
    if (!ranges.length || !Number.isInteger(k) || k < 1 || ranges.some(([lo, hi]) => !(lo <= hi))) {
      throw new RangeError("Expected closed intervals and a positive number of offsets.");
    }
    // Each point can move to the first right endpoint among the intervals that
    // contain it. For 24 rows and at most three lines, enumerate the placements.
    const ends = [...new Set(ranges.map(([, hi]) => hi))];
    const best = new Map();
    let limit = 0;
    function search(start, picks) {
      if (picks.length === Math.min(k, ends.length)) {
        const hits = ranges.map(pair => picks.some(pt => inside(pair, pt)));
        const count = hits.filter(Boolean).length;
        if (count > limit) {
          best.clear();
          limit = count;
        }
        // Keep just one illustration of each distinct set of covered intervals.
        const key = hits.map(Number).join("");
        if (count === limit && !best.has(key)) best.set(key, {hits, picks});
        return;
      }
      for (let i = start; i < ends.length; i++) search(i + 1, picks.concat(ends[i]));
    }
    search(0, []);
    if (k > 1 && k <= ends.length && limit === ranges.length) {
      const fewer = coverage(ranges, k - 1);
      if (fewer.limit === limit) return fewer;
    }
    return {limit, layouts: Array.from(best.values())};
  }

  function illustrate({ranges, unit}, k) {
    const {limit, layouts} = coverage(ranges, k);
    const ratio = x => Number(x) / Number(unit);
    const markers = layouts.map(({hits, picks}) => {
      // Center each illustrated point in its common overlap for legibility.
      const lines = picks.map(endpoint => {
        const pairs = ranges.filter(pair => inside(pair, endpoint));
        const start = pairs.reduce((a, [lo]) => lo > a ? lo : a, pairs[0][0]);
        return ratio((start + endpoint) / 2n);
      }).sort((a, b) => a - b);
      return {hits, lines};
    });
    // Show widely spaced solutions first when several placements tie.
    const spacing = ({lines}) => Math.min(...lines.slice(1).map((v, j) => v - lines[j]));
    markers.sort((a, b) => spacing(b) - spacing(a));
    return {limit, markers};
  }

  function panel() {
    return `<div class="ct-setup">
      <div class="ct-title">
        <h2>Test a count</h2>
        <button type="button" id="ct-reset">Reset example</button>
      </div>
      <div id="ct-result">
        <p id="ct-status" role="status" aria-atomic="true"></p>
        <div class="ct-meter" aria-hidden="true"></div>
      </div>
      <fieldset aria-describedby="ct-rule">
        <legend>Which variable are you checking?</legend>
        <div class="ct-options">
          <label><input type="radio" name="levels" value="2"><span>A · 2 categories</span></label>
          <label><input type="radio" name="levels" value="3"><span>B · 3 categories</span></label>
        </div>
      </fieldset>
      <p id="ct-rule"></p>
      <label class="ct-count" for="ct-count">Largest proposed count <span id="ct-value" aria-hidden="true"></span></label>
      <input type="range" id="ct-count" min="8" max="24" step="1" aria-describedby="ct-status">
      <div class="ct-limits" aria-hidden="true"><span id="ct-min"></span><span>24</span></div>
      <div class="ct-presets">
        <button type="button" id="ct-true"></button>
        <button type="button" id="ct-over">Try 14</button>
      </div>
      <label class="ct-error" for="ct-error">Prediction allowance</label>
      <select id="ct-error" aria-describedby="ct-hint">
        ${errors.map((v, i) => `<option value="${v}">±${v} · ${i ? "Extra allowance" : "Six decimal places"}</option>`).join("")}
      </select>
      <p id="ct-hint"></p>
    </div>
    <figure class="ct-figure" aria-labelledby="ct-caption">
      <figcaption id="ct-caption"></figcaption>
      <p class="ct-legend" aria-hidden="true">
        <span>Covered row</span><span>Other row</span><span>Offset</span>
      </p>
      <div id="ct-plot" aria-hidden="true"></div>
      <p id="ct-layout" class="sr" aria-live="polite"></p>
      <div class="ct-placements">
        <span id="ct-index"></span>
        <button type="button" id="ct-next">Next placement <span aria-hidden="true">→</span></button>
      </div>
      <p class="ct-key">The offset is what’s left of a prediction after subtracting the score’s contribution. Each dot or horizontal line shows one row’s range. A vertical line covers every range it touches.</p>
    </figure>
    <details class="ct-details">
      <summary>See the 24 invented rows and the calculation</summary>
      <p>We built the example with four rows for each of the six combinations of A and B. The largest categories contain 12 rows for A and 8 for B. Those are also the smallest possible largest counts, since one category must contain at least the average number of rows. The calculation uses no category labels.</p>
      <p>The standardized slope is <strong>0.451</strong> and R² is <strong>0.990</strong>. Allowing half a unit in their last printed place gives 0.4505–0.4515 and 0.9895–0.9905. Divide the slope by the product of the score’s sample standard deviation and √R². Each extra point on the score adds between 0.19817 and 0.19872 to the standardized prediction.</p>
      <p>The average score is zero. Subtract the possible contributions from each saved prediction, allowing for prediction error. We compare endpoints using integers before rounding the displayed intervals outward to six decimals.</p>
      <p id="ct-example"></p>
      <div class="ct-tables"></div>
    </details>`;
  }

  function plot(data, marker) {
    const {ranges, unit} = data;
    const number = x => Number(x) / Number(unit);
    const wide = number(ranges[0][0]) < -1.4;
    const min = wide ? -1.9 : -1.4, max = wide ? 2.25 : 1.74;
    const pos = v => (100 * (v - min) / (max - min)).toFixed(5) + "%";
    const ticks = wide ? [-1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2] : [-1, -0.5, 0, 0.5, 1, 1.5];
    const y = i => 22 + i * 9 + Math.floor(i / 4) * 5;
    const bottom = y(ranges.length - 1) + 12;
    const height = bottom + 24;
    const guides = marker.lines.map(v => `
      <line x1="${pos(v)}" x2="${pos(v)}" y1="10" y2="${bottom}" />
      <circle cx="${pos(v)}" cy="8" r="4" />`).join("");
    const marks = ranges.map(([lo, hi], i) => {
      const a = pos(number(lo)), b = pos(number(hi));
      const shape = number(hi - lo) < 0.01
        ? `<circle cx="${pos(number(hi + lo) / 2)}" cy="${y(i)}" r="3.1"/>`
        : `<line x1="${a}" x2="${b}" y1="${y(i)}" y2="${y(i)}"/>
           <circle cx="${a}" cy="${y(i)}" r="2.65"/><circle cx="${b}" cy="${y(i)}" r="2.65"/>`;
      return `<g class="${marker.hits[i] ? "ct-hit" : "ct-miss"}">${shape}</g>`;
    }).join("");
    return `<div class="ct-y"><span>Row</span>
      ${[1, 4, 8, 12, 16, 20, 24].map(i => `<span style="top:${y(i-1)}px">${i}</span>`).join("")}
      </div>
      <svg class="chart" width="100%" height="${height}">
        ${[0, 8, 16].map(i => `<rect x="0" y="${y(i)-7}" width="100%" height="41" rx="4"/>`).join("")}
        ${ticks.map(v => `<g class="${v % 1 ? "ct-minor" : ""}">
          <line class="gridline" x1="${pos(v)}" x2="${pos(v)}" y1="12" y2="${bottom}"/>
          <text x="${pos(v)}" y="${bottom+18}" text-anchor="middle">${String(v).replace("-", "−")}</text>
        </g>`).join("")}
        <line class="ct-axis" x1="0" x2="100%" y1="${bottom}" y2="${bottom}"/>
        <g class="ct-guides">${guides}</g>${marks}
      </svg>
      <div class="ct-x">Possible offset</div>`;
  }

  function details({ranges, unit}, error) {
    function printed(v, upper) {
      const exact = v * 1000000n;
      const move = exact % unit && (upper ? v > 0n : v < 0n);
      const scaled = exact / unit + (move ? (upper ? 1n : -1n) : 0n);
      return (Number(scaled) / 1e6).toFixed(6).replace("-", "−");
    }
    const endpoints = ranges.map(([a,b]) => [printed(a, false), printed(b, true)]);
    return {
      row: `For row 1, a score of −3 and a prediction of −1.720908 with ±${error} allowed give an offset from ${endpoints[0][0]} to ${endpoints[0][1]}.`,
      tables: [0, 12].map(start => `<table>
        <caption>Rows ${start + 1}–${start + 12}</caption>
        <thead><tr><th scope="col">Row</th><th scope="col">Score</th><th scope="col">Prediction</th><th scope="col">Offset range</th></tr></thead>
        <tbody>${rows.slice(start, start+12).map(([v, x], j) => `<tr>
          <th scope="row">${start+j+1}</th><td>${x}</td><td>${v.replace("-", "−")}</td>
          <td>${endpoints[start+j].join(" to ")}</td></tr>`).join("")}</tbody>
      </table>`).join("")
    };
  }

  function mount(container, state, sync) {
    container.innerHTML = panel();
    const get = selector => container.querySelector(selector);
    const count = get("#ct-count"), allowance = get("#ct-error");
    const save = () => sync(new URLSearchParams(state));
    const field = () => state.levels === 2 ? "two" : "three";
    let model, solution, position;

    function result() {
      const proposed = state[field()], cap = solution.limit, over = proposed - cap;
      get("#ct-value").textContent = proposed;
      count.setAttribute("aria-valuetext", proposed + " of 24 rows");
      get("#ct-result").classList.toggle("ct-excess", over > 0);
      get("#ct-status").textContent = over > 0 ?
        `${proposed} exceeds the limit of ${cap} by ${over}.` :
        `${proposed} is ${over ? "below" : "at"} the limit of ${cap}. Unresolved.`;
      get(".ct-meter").innerHTML = rows.map((_, i) => {
        const cls = i >= proposed ? (i < cap ? "ct-room" : "") : (i < cap ? "ct-used" : "ct-extra");
        return `<span class="${cls}"></span>`;
      }).join("");
    }

    function draw() {
      const {markers} = solution;
      const marker = markers[position];
      const layout = markers.length > 1 ?
        `Placement ${position + 1} of ${markers.length}` : "Only one set of rows reaches the limit.";
      state.placement = position + 1;
      get("#ct-plot").innerHTML = plot(model, marker);
      get("#ct-index").textContent = layout;
      get("#ct-next").hidden = markers.length === 1;
      const covered = marker.hits.flatMap((ok, i) => ok ? [i+1] : []);
      get("#ct-layout").textContent = layout + ". Covered rows include " + covered.join(", ") + ".";
    }

    function compute(initial = 1) {
      model = intervals(state.error);
      const k = 6 / state.levels;
      solution = illustrate(model, k);
      position = initial <= solution.markers.length ? initial - 1 : 0;
      const a = state.levels === 2;
      get(`[name="levels"][value="${state.levels}"]`).checked = true;
      get("#ct-rule").textContent = a
        ? "Within one category of A, the three levels of B allow up to three different offsets."
        : "Within one category of B, the two levels of A allow up to two different offsets.";
      count.min = rows.length / state.levels;
      count.value = state[field()];
      get("#ct-min").textContent = count.min;
      get("#ct-true").textContent = "Try " + count.min;
      allowance.value = state.error;
      get("#ct-hint").textContent = state.error === errors[0]
        ? "Try ±0.15 to see how wider intervals can overlap."
        : "This adds uncertainty to the same predictions. Wider intervals can hide a discrepancy.";
      get("#ct-caption").textContent = `${k} offsets cover at most ${solution.limit} of 24 rows`;
      const more = details(model, state.error);
      get("#ct-example").textContent = more.row;
      get(".ct-tables").innerHTML = more.tables;
      result();
      draw();
    }

    function propose(value) {
      count.value = value;
      state[field()] = +count.value;
      result();
      save();
    }
    container.querySelectorAll("[name=levels]").forEach(radio => {
      radio.addEventListener("change", () => {
        state.levels = +radio.value;
        compute();
        save();
      });
    });
    count.addEventListener("input", () => { state[field()] = +count.value; result(); });
    count.addEventListener("change", save);
    get("#ct-true").addEventListener("click", () => propose(count.min));
    get("#ct-over").addEventListener("click", () => propose(14));
    get("#ct-next").addEventListener("click", () => {
      position = (position + 1) % solution.markers.length;
      draw();
      save();
    });
    get("#ct-reset").addEventListener("click", () => {
      Object.assign(state, settings(new URLSearchParams()));
      compute();
      save();
    });
    allowance.addEventListener("change", () => {
      state.error = allowance.value;
      compute();
      save();
    });
    compute(state.placement);
  }
  return {rows, errors, intervals, coverage, illustrate, settings, command, mount};
})();
