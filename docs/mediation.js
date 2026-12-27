// Four signed t statistics under ordinary least squares with one mediator.
const mediationTool = (() => {
  "use strict";

  const sample = {a: "2.400", b: "3.000", c: "2.697", d: "2.000", df: "91", share: "26.7"};
  const examples = {
    reset: sample,
    higher: {...sample, share: "35.0"},
    opposite: {...sample, b: "-3.000", c: "1.257", share: "-57.3"},
    zero: {...sample, d: "-0.728", c: "0.000", share: ""}
  };
  const unit = 10n ** 18n;
  const squared = unit * unit;
  const limit = 9999999;
  const clean = value => String(value ?? "").trim().replace(/^−/, "-");
  const overlaps = ([lo, hi], [a, b]) => lo <= b && a <= hi;

  function interval(value, percent = false) {
    const s = clean(value);
    if (percent && !s) return null;
    const ok = percent ? /^[+-]?(?:\d{1,11}(?:\.\d{1,3})?|\.\d{1,3})$/ :
      /^[+-]?\d{0,5}\.\d{3}$/;
    if (!ok.test(s)) throw new RangeError(percent ?
      "Enter up to 11 digits and up to three decimals, or leave the share blank." :
      "Use up to five digits before the point and three after it, such as −1.250.");
    const [whole, fraction = ""] = s.replace(/^[+-]/, "").split(".");
    const step = unit / 10n ** BigInt(fraction.length);
    const center = BigInt(whole + fraction) * step * (s.startsWith("-") ? -1n : 1n);
    return [center - step / 2n, center + step / 2n];
  }

  function degrees(value) {
    const s = clean(value);
    if (!/^[1-9]\d{0,6}$/.test(s)) throw new RangeError("Use a whole number from 1 to 9,999,999.");
    return Number(s);
  }

  // Outward integer arithmetic keeps endpoint contact. A t or radical has scale
  // unit, each term of the path equation has scale unit², and % has scale unit.
  function root(n) {
    if (n < 2n) return n;
    let v = 1n << BigInt(Math.ceil(n.toString(2).length / 2));
    for (;;) {
      const next = (v + n / v) / 2n;
      if (next >= v) return v;
      v = next;
    }
  }
  const floor = (a, b) => a / b - (a < 0n && a % b !== 0n ? 1n : 0n);
  const ceil = (a, b) => -floor(-a, b);
  const min = (a, b) => a < b ? a : b;
  const max = (a, b) => a > b ? a : b;

  function radical(df, [lo, hi]) {
    const base = BigInt(df) * squared;
    const low = base + (lo <= 0n && hi >= 0n ? 0n : min(lo * lo, hi * hi));
    const high = base + max(lo * lo, hi * hi);
    const end = root(high);
    return [root(low), end + (end * end === high ? 0n : 1n)];
  }

  function product([a, b], [c, d]) {
    const corners = [a*c, a*d, b*c, b*d];
    return [corners.reduce(min), corners.reduce(max)];
  }

  function paths({a, b, c, d}, df) {
    const total = product(c, radical(df, b));
    const direct = product(d, radical(df + 1, a));
    const indirect = product(a, b);
    const sum = direct.map((x, i) => x + indirect[i]);
    return {total, direct, indirect, sum, overlap: overlaps(total, sum)};
  }

  function percentage({a, b, c, df}) {
    if (c[0] <= 0n && c[1] >= 0n) return null;
    const bounds = [];
    // B/sqrt(df+B²) increases on the whole real line. Evaluate both occurrences
    // at the same endpoint even in a negative or sign-changing interval.
    for (const y of b) {
      for (const r of radical(df, [y, y])) {
        for (const x of a) for (const z of c) {
          const sign = z < 0n ? -1n : 1n;
          const top = sign * 100n * unit * x * y, bottom = sign * z * r;
          bounds.push(floor(top, bottom), ceil(top, bottom));
        }
      }
    }
    return [bounds.reduce(min), bounds.reduce(max)];
  }

  function evaluate(values) {
    const errors = {}, parsed = {};
    for (const k of Object.keys(sample)) {
      try {
        parsed[k] = k === "df" ? degrees(values[k]) : interval(values[k], k === "share");
      } catch (error) {
        errors[k] = error.message;
      }
    }
    if (Object.keys(errors).length) return {errors};
    const {df, share} = parsed;
    const pct = percentage(parsed);
    const start = Math.min(limit - 4, Math.max(1, df - 2));
    const nearby = Array.from({length: 5}, (_, i) => ({
      df: start + i, overlap: paths(parsed, start + i).overlap
    }));
    return {
      ...paths(parsed, df), df, pct, proposed: share, nearby,
      shareOverlap: pct && share ? overlaps(pct, share) : null
    };
  }

  function display(pair, scale = squared, digits = 4) {
    const factor = 10n ** BigInt(digits);
    return pair.map((n, i) => {
      const v = (i ? ceil : floor)(n * factor, scale);
      const raw = (v < 0n ? -v : v).toString().padStart(digits + 1, "0");
      return (v < 0n ? "−" : "") + raw.slice(0, -digits) + "." + raw.slice(-digits);
    });
  }

  function panel() {
    const fields = [
      ["a", "A · X → M"], ["b", "B · M → Y, with X"],
      ["c", "C · Total X → Y"], ["d", "D · X → Y, with M"],
      ["df", "Full model df"], ["share", "Proposed share (%)"]
    ];
    const inputs = fields.map(([key, label]) => `
      <label for="md-${key}">${label}
        <input id="md-${key}" type="text" autocomplete="off" spellcheck="false"
          ${key === "df" ? 'inputmode="numeric"' : ""}
          ${key === "share" ? 'placeholder="Optional"' : "required"}
          aria-describedby="md-${key === "df" || key === "share" ? "precision" : "rounding"}">
      </label>`);
    return `<div class="md-setup">
      <div class="md-row">
        <h2>Test the numbers</h2>
        <button type="button" data-md="reset">Reset example</button>
      </div>
      <div id="md-result" role="status" aria-atomic="true">
        <p id="md-range"></p><p id="md-message"></p>
      </div>
      <fieldset>
        <legend>Signed <i>t</i> statistics</legend>
        <p id="md-rounding">Enter three decimals. Each value allows ±0.0005.</p>
        <div class="md-fields">${inputs.slice(0, 4).join("")}</div>
      </fieldset>
      <div class="md-fields md-compare">${inputs.slice(4).join("")}</div>
      <p id="md-precision">Use residual degrees of freedom. For the share, 26.7 allows ±0.05 percentage points.</p>
      <div class="md-presets">
        <button type="button" data-md="higher">Try 35%</button>
        <button type="button" data-md="opposite">Opposing paths</button>
        <button type="button" data-md="zero">Zero total</button>
      </div>
    </div>
    <figure class="md-figure" aria-labelledby="md-caption">
      <figcaption id="md-caption"></figcaption>
      <svg viewBox="0 0 360 116" class="chart md-diagram" aria-hidden="true">
        <defs><marker id="md-arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
          <path d="M0 0L7 3.5L0 7Z"/></marker></defs>
        <g class="md-line" marker-end="url(#md-arrow)"><path d="M50 75L155 31"/><path d="M200 29L307 74"/><path d="M52 83H305"/></g>
        <circle cx="32" cy="83" r="19"/><circle cx="180" cy="20" r="19"/><circle cx="328" cy="83" r="19"/>
        <g class="md-nodes"><text x="32" y="90">X</text><text x="180" y="27">M</text><text x="328" y="90">Y</text></g>
        <text id="md-label-a" x="78" y="34"></text><text id="md-label-b" x="282" y="34"></text>
        <text id="md-label-d" x="180" y="105"></text>
      </svg>
      <div id="md-live">
        <div class="md-bands">
          <div class="md-band">
            <p><span>Total from C</span> <span id="md-total"></span></p>
            <div class="md-rail" aria-hidden="true"><span></span></div>
          </div>
          <div class="md-band">
            <p><span>Direct + indirect</span> <span id="md-sum"></span></p>
            <div class="md-rail" aria-hidden="true"><span></span></div>
          </div>
        </div>
        <p id="md-verdict"></p>
        <div class="md-window">
          <h3 id="md-near-title">Try nearby degrees of freedom</h3>
          <div class="md-dfs" role="group" aria-labelledby="md-near-title" aria-describedby="md-near-note">
            ${Array.from({length: 5}, () => '<button type="button"></button>').join("")}
          </div>
          <p id="md-near-note"></p>
        </div>
      </div>
    </figure>
    <details class="md-detail">
      <summary>See the rounding calculation</summary>
      <div id="md-work"></div>
    </details>`;
  }

  function mount(container, params, sync) {
    container.innerHTML = panel();
    const get = id => container.querySelector("#md-" + id);
    const keys = Object.keys(sample);
    const nearby = [...container.querySelectorAll(".md-dfs button")];
    const bars = [...container.querySelectorAll(".md-rail span")];
    const note = get("message");
    const detail = container.querySelector(".md-detail");

    function draw(result) {
      const {df, pct, proposed, shareOverlap, total, direct, indirect, sum, overlap} = result;
      const needsCheck = !overlap || shareOverlap === false;
      get("result").classList.toggle("md-check", needsCheck || !pct);
      const digits = proposed && proposed[1] - proposed[0] === unit / 1000n ? 4 : 3;
      get("range").textContent = pct ? display(pct, unit, digits).join("% to ") + "%" : "No finite share bound";
      note.textContent = !pct ? "The rounding range for C includes zero. The percentage can be undefined." :
        !overlap && !proposed ? "This range uses A, B and C alone. Check the four paths before interpreting a share." :
        !overlap ? "The proposed share " + (shareOverlap ? "fits" : "falls outside") +
          " the range from A, B and C. Do all four paths use the same data?" :
        !proposed ? "This range follows from A, B and C. Add a percentage to compare." :
        !shareOverlap ? "The share falls outside this range. Was it calculated from the same paths?" :
        pct[1] < 0n || pct[0] > 100n * unit ? "The share fits. The direct and indirect paths point in opposite directions." :
        "The proposed share overlaps this range after rounding.";
      get("caption").textContent = overlap ? "The path ranges overlap" : "The path ranges are apart";
      const low = min(total[0], sum[0]), high = max(total[1], sum[1]);
      // Only drawing coordinates use floating point. Both rails use the same axis.
      const position = x => 100 * Number(x - low) / Number(high - low);
      [total, sum].forEach((band, j) => {
        get(j ? "sum" : "total").textContent = display(band).join(" to ");
        bars[j].style.left = position(band[0]) + "%";
        bars[j].style.width = (position(band[1]) - position(band[0])) + "%";
      });
      get("verdict").textContent = overlap ?
        "On this common scale, rounding leaves room for the two paths to add up to the total." :
        "Are the signs, rows and controls consistent? Rounding alone cannot explain the gap.";
      get("verdict").classList.toggle("md-warning", !overlap);
      const passing = result.nearby.filter(v => v.overlap).map(v => v.df);
      nearby.forEach((button, j) => {
        const row = result.nearby[j];
        button.textContent = row.df;
        button.setAttribute("aria-pressed", String(row.df === df));
        button.setAttribute("aria-label", row.df + " df, " + (row.overlap ? "paths overlap" : "paths separate"));
        button.classList.toggle("md-in", row.overlap);
      });
      nearby[0].parentElement.classList.toggle("md-wide", df >= 9998);
      get("near-note").textContent = (passing.length ?
        "Path ranges overlap at " + passing.join(", ") + " df." :
        "None of these values gives overlapping paths.") + " This check ignores the proposed share.";

      const bounds = [
        ["Total · C√(d + B²)", display(total, squared, 6)],
        ["Direct · D√(d + 1 + A²)", display(direct, squared, 6)],
        ["Indirect · AB", display(indirect, squared, 6)],
        ["Direct + indirect", display(sum, squared, 6)]
      ];
      if (pct) bounds.push(["Share from A, B and C", display(pct, unit, 6).map(n => n + "%")]);
      if (proposed) bounds.push(["Proposed share", display(proposed, unit).map(n => n + "%")]);
      get("work").innerHTML = `<p>Each <i>t</i> can vary by 0.0005 either way. The proposed share allows half a unit in its last place. Here <i>d</i> = ${df}.</p>
        <dl>${bounds.map(([name, pair]) => `<div><dt>${name}</dt><dd>${pair.join(" to ")}</dd></div>`).join("")}</dl>
        <p>The check uses more digits than shown here. We round displayed bounds outwards and count touching endpoints as overlap. The bounds describe rounding uncertainty. They do not quantify sampling uncertainty.</p>`;
    }

    function update(save) {
      const values = Object.fromEntries(keys.map(k => [k, clean(get(k).value)]));
      const result = evaluate(values);
      for (const k of keys) {
        const error = result.errors?.[k];
        get(k).setAttribute("aria-invalid", String(Boolean(error)));
        if (error) get(k).setAttribute("aria-errormessage", "md-message");
        else get(k).removeAttribute("aria-errormessage");
      }
      for (const k of ["a", "b", "d"]) {
        const label = k.toUpperCase();
        get("label-" + k).textContent = result.errors ? label :
          label + "  " + values[k].replace("-", "−");
      }
      get("live").hidden = detail.hidden = Boolean(result.errors);
      if (result.errors) {
        const field = Object.keys(result.errors)[0];
        get("result").classList.add("md-check");
        get("range").textContent = "Check " + (field === "df" ? "the df" :
          field === "share" ? "the percentage" : "path " + field.toUpperCase());
        note.textContent = result.errors[field];
        get("caption").textContent = "Waiting for valid inputs";
        sync(null);
        return;
      }
      draw(result);
      if (save) sync(keys.every(k => values[k] === sample[k]) ? "" : new URLSearchParams(values));
    }

    function fill(values, save) {
      for (const k of keys) get(k).value = values[k];
      update(save);
    }
    container.addEventListener("input", () => update(true));
    for (const button of container.querySelectorAll("[data-md]")) {
      button.addEventListener("click", () => fill(examples[button.dataset.md], true));
    }
    for (const button of nearby) button.addEventListener("click", () => {
      get("df").value = button.textContent;
      update(true);
      nearby.find(b => b.getAttribute("aria-pressed") === "true")?.focus({preventScroll: true});
    });
    fill(Object.fromEntries(keys.map(k => [k, params.get(k) ?? sample[k]])), false);
  }

  return {sample, examples, interval, overlaps, evaluate, display, unit, mount};
})();
