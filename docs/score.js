// Five binary items grouped into the bands 0–1, 2–3 and 4–5.
const scoreTool = (() => {
  "use strict";
  const sample = {
    c0: "3", c1: "10", c2: "7", t0: "20", t1: "9", t2: "1",
    a1: "16", a2: "14", a3: "11", a4: "8", a5: "5",
    b1: "10", b2: "7", b3: "6", b4: "4", b5: "2",
    auc: "0.900"
  };
  const examples = [
    sample, {...sample, auc: "0.850"},
    {...sample, b1: "15", b2: "12", b3: "2", b4: "0", b5: "0"}
  ];
  const keys = Object.keys(sample);
  const bands = ["0–1", "2–3", "4–5"];
  const items = [1, 2, 3, 4, 5];
  const sum = list => list.reduce((a, b) => a + b, 0);
  const num = n => n.toLocaleString("en-US");

  function side(counts, caps, other) {
    const ordered = [...caps].sort((x, y) => y - x);
    const cuts = ordered.map((_, q) => {
      const needed = sum(counts.map((n, i) => n * Math.max(0, i * 2 - q)));
      const available = sum(ordered.slice(q));
      return {q, needed, available, slack: available - needed};
    });
    const slack = cuts.map(c => c.slack);
    if (Math.min(...slack) < 0) return {feasible: false, cuts};
    const lifts = [0, 0, 0];
    for (const i of [0, 1, 2].sort((x, y) => other[y] - other[x])) {
      if (!other[i]) continue;
      const n = Math.min(counts[i], ...slack.slice(0, 2 * i + 1));
      for (let q = 0; q <= 2 * i; q++) slack[q] -= n;
      lifts[i] = n;
    }
    const gain = sum(lifts.map((n, i) => n * other[i]));
    return {feasible: true, cuts, lifts, gain};
  }

  function evaluate(v) {
    const errors = {};
    for (const key of keys.slice(0, -1)) {
      const band = "ct".includes(key[0]);
      if (!/^\d+$/.test(v[key]) || v[key].length > (band ? 4 : 5))
        errors[key] = band ? "Enter a count from 0 to 9,999." : "Use whole numbers for item limits.";
    }
    if (!/^(?:0?\.\d{1,4}|1\.0{1,4})$/.test(v.auc))
      errors.auc = "Enter an area between 0 and 1 with one to four decimal places.";
    if (Object.keys(errors).length) return {errors};
    const c = bands.map((_, i) => Number(v["c" + i]));
    const t = bands.map((_, i) => Number(v["t" + i]));
    for (const [group, field, cap, values] of [["cases", "c", "a", c], ["controls", "t", "b", t]]) {
      const n = sum(values);
      if (!n) errors[field + "0"] = "The number of " + group + " must be positive.";
      for (const j of items) {
        if (Number(v[cap + j]) > n)
          errors[cap + j] = "A question cannot have more than " + num(n) + " yes answers from " + group + ".";
      }
    }
    if (Object.keys(errors).length) return {errors};
    const cases = side(c, items.map(j => Number(v["a" + j])), t);
    const controls = side(t, items.map(j => Number(v["b" + j])), c);
    const result = {cases, controls, nc: sum(c), nt: sum(t)};
    if (!cases.feasible || !controls.feasible) return {...result, status: "infeasible"};
    const base = sum(c.map((n, i) => n * (2 * sum(t.slice(0, i)) + t[i])));
    const low = base - controls.gain;
    const high = base + cases.gain;
    const denominator = 2 * sum(c) * sum(t);
    // Even the largest permitted product stays below 2^53.
    const scale = 10 ** v.auc.split(".")[1].length;
    const units = Number(v.auc.replace(".", ""));
    const lower = Math.ceil((2 * units - 1) * denominator / (2 * scale));
    const upper = Math.floor((2 * units + 1) * denominator / (2 * scale));
    const display = upper < low || lower > high ? "outside" : lower > upper ? "off_grid" : "overlap";
    return {...result, status: "feasible", base, low, high, denominator, display};
  }

  function mount(container, params, sync) {
    const field = (key, title) => `<input id="sb-${key}" type="text"
      inputmode="${key === "auc" ? "decimal" : "numeric"}" autocomplete="off"
      aria-label="${title}" maxlength="${key === "auc" ? 6 : "ct".includes(key[0]) ? 4 : 5}">`;
    container.innerHTML = `
      <div class="sb-options" role="group" aria-label="Try an example">
        ${["Too high", "In range", "Shortage"].map((label, i) =>
          `<button type="button" data-sb="${i}">${label}</button>`).join("")}
      </div>
      <div class="sb-grid">
        <section class="sb-inputs">
          <h2>Counts by score</h2>
          <div class="sb-bands">
            <span>Yes answers</span><span>Cases</span><span>Controls</span>
            ${bands.map((band, i) => `<b>${band}</b>${field("c" + i, "Cases with " + band + " yes answers")}${field("t" + i, "Controls with " + band + " yes answers")}`).join("")}
          </div>
          <h2>Yes answers per question</h2>
          <p>Enter an upper limit for each question. Use the group size if the limit is unknown.</p>
          <div class="sb-items">
            <span>Limit</span>${items.map(j => `<span>Q${j}</span>`).join("")}
            <b>Cases</b>${items.map(j => field("a" + j, "Case limit on question " + j)).join("")}
            <b>Controls</b>${items.map(j => field("b" + j, "Control limit on question " + j)).join("")}
          </div>
          <div class="sb-proposed"><label for="sb-auc">Reported AUC</label>${field("auc", "Reported AUC")}</div>
        </section>
        <section class="sb-out">
          <div class="card-meta" id="sb-caption"></div>
          <div aria-live="polite" aria-atomic="true">
            <h2 id="sb-title"></h2>
            <p id="sb-note"></p>
          </div>
          <div id="sb-ruler">
            <div class="sb-track" aria-hidden="true"><div></div><i></i></div>
            <div class="sb-ticks" aria-hidden="true"><span>0</span><span>0.25</span><span>0.50</span><span>0.75</span><span>1</span></div>
            <div class="sb-legend"><span>Possible range</span><span>Reported area</span></div>
          </div>
          <div id="sb-breakdown"></div>
        </section>
      </div>
      <details id="sb-detail">
        <summary>Check the arithmetic</summary>
        <div id="sb-work"></div>
      </details>`;
    const get = id => container.querySelector("#sb-" + id);
    const buttons = [...container.querySelectorAll("[data-sb]")];

    function groupRows(label, side) {
      return `<div><h3>${label}</h3>
        <table><thead><tr><th>Set aside</th><th>Needed</th><th>Available</th></tr></thead>
        <tbody>${side.cuts.map(row =>
          `<tr class="${row.slack < 0 ? "sb-short" : ""}"><th scope="row">${row.q}</th><td>${num(row.needed)}</td><td>${num(row.available)}</td></tr>`).join("")}
        </tbody></table></div>`;
    }

    function explain(d) {
      const pairs = d.nc * d.nt;
      let text = "";
      if (d.status === "feasible") {
        const steps = vals => vals.map(num).join(", ");
        text = `<p>Count each win as two units and each tie as one. The ${num(pairs)} pairs offer ${num(d.denominator)} units. Starting at the bottom of every band earns ${num(d.base)}.</p>
          <p>For the lower limit, raise ${steps(d.controls.lifts)} controls by one point in the three bands, in order. This loses ${num(d.controls.gain)} units. For the upper limit, start again and raise ${steps(d.cases.lifts)} cases. This gains ${num(d.cases.gain)} units.</p>
          <p><b>Exact endpoints</b> &nbsp; ${num(d.low)} / ${num(d.denominator)} &nbsp; and &nbsp; ${num(d.high)} / ${num(d.denominator)}.</p>
          <p>The reported area can vary by half a unit in its last decimal place. Each possible numerator must be a whole number. Some values inside the range can still be impossible.</p>`;
      }
      get("work").innerHTML = `<p>Set aside the questions with the largest limits, one at a time. If everyone who needs them can answer yes to all of them, how many more yes answers must the other questions supply? Compare that minimum with the total still available.</p>
        <div class="sb-tables">${groupRows("Cases", d.cases)}${groupRows("Controls", d.controls)}</div>${text}`;
    }

    function draw(v, d) {
      const out = container.querySelector(".sb-out");
      const bad = Boolean(d.errors);
      const ok = d.status === "feasible";
      const title = get("title"), note = get("note");
      out.classList.toggle("sb-alert", d.display !== "overlap");
      get("detail").hidden = bad;
      get("ruler").hidden = !ok;
      get("breakdown").hidden = bad;
      get("caption").textContent = bad ? "Waiting for valid inputs" :
        num(d.nc) + " cases · " + num(d.nt) + " controls";
      if (bad) {
        title.textContent = "Check the entries";
        note.textContent = Object.values(d.errors)[0];
        return;
      }
      const sides = [["Cases", d.cases], ["Controls", d.controls]];
      if (ok) {
        const lo = d.low / d.denominator;
        const hi = d.high / d.denominator;
        title.textContent = lo === hi ? lo.toFixed(4) : lo.toFixed(4) + " to " + hi.toFixed(4);
        if (d.display === "outside") {
          const direction = Number(v.auc) > hi ? "above" : "below";
          note.textContent = "The reported area of " + v.auc + " falls " + direction +
            " the range even after allowing for rounding.";
        } else if (d.display === "off_grid") {
          note.textContent = "No whole number of half-pairs gives " + v.auc + " after rounding.";
        } else {
          note.textContent = "The reported area of " + v.auc + " passes this range check. Some values inside the range may still be impossible.";
        }
        const range = container.querySelector(".sb-track div");
        range.style.left = (lo * 100) + "%";
        range.style.width = ((hi - lo) * 100) + "%";
        container.querySelector(".sb-track i").style.left = (Number(v.auc) * 100) + "%";
      } else {
        title.textContent = "The counts conflict";
        const [group, side] = sides.find(([, s]) => !s.feasible);
        const cut = side.cuts.find(r => r.slack < 0);
        const scope = cut.q ? " across the " + (5 - cut.q) +
          (cut.q === 4 ? " question with the smallest limit" : " questions with the smallest limits") : " overall";
        note.textContent = group + " need at least " + num(cut.needed) +
          (cut.needed === 1 ? " yes answer" : " yes answers") + scope +
          ". The limit is " + num(cut.available) + ".";
      }
      get("breakdown").innerHTML = `<h3>Yes answers</h3>
        <p>Minimum required / total available</p>
        ${sides.map(([name, side]) => {
          const cut = side.cuts[0];
          const width = cut.needed ? 100 * cut.needed / Math.max(cut.available, cut.needed) : 0;
          return `<div class="sb-bar${side.feasible ? "" : " sb-short"}">
            <div><b>${name}</b><span>${num(cut.needed)} / ${num(cut.available)}</span></div>
            <div aria-hidden="true"><div style="width:${width}%"></div></div>
            ${side.feasible ? "" : "<strong>Item shortage</strong>"}
          </div>`;
        }).join("")}`;
      explain(d);
    }

    function update(save) {
      const values = Object.fromEntries(keys.map(k => [k, get(k).value.trim()]));
      const result = evaluate(values);
      const selected = examples.findIndex(ex => keys.every(k => ex[k] === values[k]));
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(selected === i)));
      for (const k of keys) {
        const wrong = Boolean(result.errors?.[k]);
        get(k).setAttribute("aria-invalid", String(wrong));
        if (wrong) get(k).setAttribute("aria-errormessage", "sb-note");
        else get(k).removeAttribute("aria-errormessage");
      }
      draw(values, result);
      if (result.errors) sync(null);
      else if (save) sync(selected === 0 ? "" : new URLSearchParams(values));
    }

    function fill(values, save) {
      keys.forEach(k => { get(k).value = values[k]; });
      update(save);
    }
    buttons.forEach((btn, i) => btn.addEventListener("click", () => fill(examples[i], true)));
    container.addEventListener("input", () => update(true));
    fill(Object.fromEntries(keys.map(k => [k, params.get(k) ?? sample[k]])), false);
  }
  return {sample, examples, evaluate, mount};
})();
