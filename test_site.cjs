// Run with node test_site.cjs. No network, third-party packages or browser needed.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const local = (file) => fs.readFileSync(path.join(__dirname, file), "utf8");
const data = vm.runInNewContext(local("docs/data.js") + "\ndeskData", {}, {timeout: 1000});
const index = local("docs/index.html");
const methods = local("METHODS.md");
assert.match(index, /truth-seeking experiment/);
assert.match(index, /no claim of fraud or misconduct/);
assert.deepEqual(Array.from(data.studies, s => s.id), ["advertising","buying","teachers"]);
for (const filename of ["index.html", "styles.css", "app.js", "charts.js", "data.js", "pairing.js", "components.js", "controls.js", "mediation.js", "moments.js", "moments-ui.js", "binned.css", "binned.js", "mark.svg"]) {
  const source = local("docs/" + filename);
  assert.doesNotMatch(source, /[A-Za-z]:[\\/]Users[\\/]|scratch[\\/]|cache[\\/]|gh[pousr]_[\w]{24,}/i);
  assert.doesNotMatch(source, /<script\b[^>]*src=["']http|\bfetch\s*\(|localStorage|sessionStorage/);
  if (filename.endsWith(".js")) new vm.Script(source);
}
const bins = vm.runInNewContext(local("docs/binned.js")+"\nbinnedTool", {}, {timeout:1000});
const exampleHistogram = JSON.parse(local("binned_example.json"));
for (const key of ["cuts", "counts", "draws"]) {
  assert.deepEqual(bins.examples[0][key].split(", ").map(Number), exampleHistogram[key].map(Number));
}
const fits = bins.examples.map(x => bins.evaluate(x).fits);
assert.deepEqual(Array.from(fits,x => x[0].error),[0,0,1,0]);
assert.equal(fits[0][1].error,1);
assert.equal(bins.exact(fits[0][0].lo),"25/14");
assert.equal(bins.exact(fits[0][0].hi),"200/91");
assert.equal(fits[1][0].sign,-1);
assert.equal(bins.exact(fits[3][0].offset),"1/2");
assert.ok(fits[3][0].lo.closed && fits[3][0].hi.closed);
assert.equal(bins.evaluate({...bins.examples[3],rounding:"nearest"}).fits[0].error,1);
assert.equal(bins.evaluate({...bins.examples[0],low:"5",high:"5"}).fits[0].error,17);
for (const [key,value] of Object.entries({draws:"a",cuts:"0,0",counts:"-1",high:"-4",step:"0",origin:"2e30"})) {
  assert.equal(bins.evaluate({...bins.examples[0],[key]:value}).invalid.key,key);
}
assert.match(index,/src="\.\/binned\.js"/);
assert.match(index,/href="\.\/binned\.css"/);
assert.match(local("docs/app.js"),/path === "histogram"/);
console.log("Histogram examples checked, including exact endpoints, reversal, clip limits and a tie.");
const pairing = vm.runInNewContext(local("docs/pairing.js") + "\npairing", {}, {timeout: 1000});
const examples = Array.from({length: 16}, (_,i) => pairing.compare(i));
assert.equal(examples.filter(x => x.subgroup).length, 1);
assert.equal(examples.filter(x => x.overall).length, 1);
assert.ok(examples[0].subgroup && examples[15].overall);
assert.equal(examples.filter(x => x.subgroup && x.overall).length, 0);
assert.equal(examples.filter(x => x.ok[4]).length, 4);
assert.match(index, /src="\.\/pairing\.js"/);
assert.match(index, /src="\.\/components\.js"/);
const app = local("docs/app.js");
assert.match(index, /src="\.\/controls\.js"/);
assert.match(app, /href="#controls"/);
assert.match(app, /path === "controls"/);
for (const file of ["CONTROLS.md", "control_example.csv", "control_margins.py", "test_control_margins.py"]) {
  assert.ok(app.includes('"' + file + '"') && local(file).length, file);
}
const control = vm.runInNewContext(local("docs/controls.js") + "\ncontrolTool", {}, {timeout: 1000});
const controlRows = local("control_example.csv").trim().split(/\r?\n/).slice(1);
assert.deepEqual(Array.from(control.rows, row => row.join(",")), controlRows);
const controlState = query => ({...control.settings(new URLSearchParams(query))});
const initial = {levels: 3, two: 12, three: 14, placement: 1, error: "0.0000005"};
assert.deepEqual(controlState(""), initial);
assert.deepEqual(controlState("levels=2&two=24&three=8&error=0.15&placement=2"), {levels: 2, two: 24, three: 8, placement: 2, error: "0.15"});
assert.deepEqual(controlState("levels=4&two=11&three=25&error=0"), initial);
assert.deepEqual(controlState("levels=02&two=15.1&three=-8&error=%3Cscript%3E"), initial);
assert.match(control.command(initial), /--counts 12 14 --tolerance 0\.0000005 --exact$/);
assert.throws(() => control.intervals("-1"));
assert.throws(() => control.coverage([], 1));
assert.throws(() => control.coverage([[2,1]], 1));
assert.throws(() => control.coverage([[0,1]], 0));
// The narrow case is the CSV example. The remaining limits use the same rows
// and progressively wider tolerances in control_margins.py --exact.
const limits = [[8,12], [8,12], [16,20], [20,24], [24,24]];
assert.deepEqual(Array.from(control.errors), ["0.0000005", "0.10", "0.15", "0.45", "0.60"]);
for (const [i, error] of control.errors.entries()) {
  const model = control.intervals(error);
  const {unit, ranges, minSlope, maxSlope} = model;
  assert.equal(typeof unit, "bigint");
  assert.ok(Math.abs(Number(minSlope) / Number(unit) - 0.19817134198491276) < 1e-15);
  assert.ok(Math.abs(Number(maxSlope) / Number(unit) - 0.19871156802334974) < 1e-15);
  for (const k of [2, 3]) {
    const {limit, markers} = control.illustrate(model, k);
    assert.equal(limit, limits[i][k-2]);
    assert.ok(markers.length);
    for (const {hits, lines} of markers) {
      assert.ok(lines.length <= k);
      assert.equal(hits.filter(Boolean).length, limit);
      for (const [j, [a,b]] of ranges.entries()) {
        const covered = lines.some(x => Number(a) / Number(unit) <= x && x <= Number(b) / Number(unit));
        assert.equal(hits[j], covered);
      }
    }
  }
}
// Compare with a separate search over every subset of grid points. Repeated,
// nested, zero-length and touching intervals all occur in these 252 multisets.
const intervals = [[0,0],[0,1],[0,2],[1,1],[1,2],[2,2]];
let cases = 0;
function checkIntervals(rows, start) {
  if (rows.length < 5) {
    for (let i = start; i < intervals.length; i++) checkIntervals([...rows, intervals[i]], i);
    return;
  }
  cases++;
  for (let k = 1; k <= 4; k++) {
    let optimum = 0;
    for (let mask = 1; mask < 8; mask++) {
      const points = [0,1,2].filter(point => mask & (1 << point));
      if (points.length > k) continue;
      const n = rows.filter(([a,b]) => points.some(p => a <= p && p <= b)).length;
      optimum = Math.max(optimum, n);
    }
    const {limit, layouts} = control.coverage(rows, k);
    assert.equal(limit, optimum);
    for (const {hits, picks} of layouts) {
      assert.equal(hits.filter(Boolean).length, limit);
      assert.ok(picks.length <= k);
      rows.forEach(([a,b], j) => assert.equal(hits[j], picks.some(p => a <= p && p <= b)));
    }
  }
}
checkIntervals([], 0);
assert.equal(cases, 252);
const edge = 10n ** 30n;
assert.equal(control.coverage([[-edge, edge], [edge, 2n * edge]], 1).limit, 2);
assert.equal(control.coverage([[-edge, edge], [edge + 1n, 2n * edge]], 1).limit, 1);
console.log("Checked 24 synthetic predictions, five allowances and 252 interval sets.");
assert.match(app, /href="#components"/);
assert.match(index, /src="\.\/mediation\.js"/);
assert.match(app, /href="#mediation"/);
assert.match(app, /path === "mediation"/);
assert.match(app, /"MEDIATION\.md"/);
const mediation = vm.runInNewContext(local("docs/mediation.js") + "\nmediationTool", {}, {timeout: 1000});
{
  const {sample, examples, unit, interval, overlaps, evaluate, display} = mediation;
  const check = edits => evaluate({...sample, ...edits});
  const base = check({});
  assert.equal(sample.c, ((2*Math.sqrt(92 + 2.4**2) + 7.2) / 10).toFixed(3));
  assert.ok(base.overlap && base.shareOverlap);
  assert.deepEqual(Array.from(base.nearby.filter(x => x.overlap), x => x.df), [91]);
  assert.deepEqual(Array.from(display(base.pct, unit, 3)), ["26.681", "26.711"]);
  assert.deepEqual(Array.from(display(base.total)), ["26.9645", "26.9755"]);
  assert.deepEqual(Array.from(display(base.sum)), ["26.9668", "26.9827"]);
  assert.equal(check({df: "92"}).overlap, false);
  assert.equal(check(examples.higher).shareOverlap, false);
  assert.equal(check({share: "27"}).shareOverlap, true);
  assert.equal(check({share: "27.0"}).shareOverlap, false);
  assert.equal(check({share: ""}).shareOverlap, null);
  assert.equal(check({c: "−0.000"}).pct, null);
  assert.equal(check(examples.zero).overlap, true);
  assert.ok(check(examples.opposite).pct[1] < 0n);
  const suppression = check({d: "-0.300", c: "0.423", share: "170.1"});
  assert.ok(suppression.overlap && suppression.shareOverlap && suppression.pct[0] > 100n*unit);
  assert.ok(overlaps(interval("−2.301"), interval("-2.300")));
  assert.ok(!overlaps([0n, unit], [unit + 1n, 2n * unit]));
  for (const df of ["", "-1", "0", "91.0", "1e3", "10000000"]) assert.ok(check({df}).errors.df);
  for (const a of ["", "1.2", "1.2222", "NaN", "<b>", "±1.000"]) assert.ok(check({a}).errors.a);
  for (const share of ["1e-3", "3..5", "Infinity", "1.0001"]) assert.ok(check({share}).errors.share);
  // Construct valid rounded rows, including negative and zero paths. Independent
  // corner calculations check the sharp percentage bounds across all signs.
  let generated = 0;
  for (const df of [1, 6, 91, 4000])
  for (const a of [-3.2, 0, 2.4])
  for (const b of [-4, 0, 3])
  for (const d of [-1.8, 0, 1.5]) {
    const c = (d * Math.sqrt(df + 1 + a*a) + a*b) / Math.sqrt(df + b*b);
    const t = c.toFixed(3);
    const percentage = (x, y, z) => 100*x*y/(z*Math.sqrt(df + y*y));
    const result = check({df, a:a.toFixed(3), b:b.toFixed(3), c:t, d:d.toFixed(3),
      share: c ? percentage(a,b,c).toFixed(2) : ""});
    generated++;
    assert.ok(result.overlap);
    if (!Number(t)) {
      assert.equal(result.pct, null);
      continue;
    }
    assert.ok(result.shareOverlap);
    const ends = x => [x - .0005, x + .0005];
    const corners = ends(a).flatMap(x => ends(b).flatMap(y => ends(+t).map(z => percentage(x,y,z))));
    const exact = [Math.min(...corners), Math.max(...corners)];
    result.pct.forEach((v, j) => assert.ok(Math.abs(Number(v)/Number(unit) - exact[j]) < 1e-9));
  }
  assert.equal(generated, 108);
  console.log("Checked 108 signed mediation examples, including zero totals and opposing paths.");
}

assert.match(index, /href="#tools"/);
for (const name of ["moments", "moments-ui"]) assert.ok(index.includes('src="./' + name + '.js"'));
const moments = vm.runInNewContext(local("docs/moments.js") + "\nmoments", {}, {timeout: 1000});
const survey = local("item_example.csv").trim().split(/\r?\n/).slice(1).map(r => r.split(","));
assert.deepEqual(JSON.parse(JSON.stringify(moments.examples[0].rows)), survey);
const questions = survey.map(r => moments.intervals(r));
const compatible = (n) => questions.map(q => moments.audit(q,n).fits);
assert.deepEqual(compatible(200), [false,false,false,false]);
const counts = Array.from({length:497}, (_,i) => i+4).filter(n => compatible(n).every(Boolean));
assert.deepEqual(counts, [183]);
assert.throws(() => moments.audit(questions[0],183,{}, {remaining:0}), moments.WorkLimit);
assert.throws(() => moments.intervals(["3.0","-1.0","",""]));
assert.match(app, /path === "components"/);
for (const file of ["COMPONENTS.md", "component_example.json", "component_bound.py", "test_component_bound.py"]) {
  assert.ok(app.includes('"' + file + '"') && local(file).length, file);
}
const components = vm.runInNewContext(local("docs/components.js") + "\ncomponents", {}, {timeout: 1000});
assert.deepEqual(JSON.parse(JSON.stringify(components.example)), JSON.parse(local("component_example.json")));
const parse = query => ({...components.settings(new URLSearchParams(query))});
assert.deepEqual(parse(""), {share: 39, tenths: false, units: 0.5, angle: 0});
assert.deepEqual(parse("share=40&units=1&angle=45"), {share: 40, tenths: false, units: 1, angle: 45});
assert.deepEqual(parse("share=40.0&angle=45"), {share: 40, tenths: true, units: 0.5, angle: 45});
assert.deepEqual(parse("share=40.2&units=1"), {share: 40.2, tenths: true, units: 1, angle: 0});
assert.deepEqual(parse("share=40.22"), parse(""));
for (const query of ["share=51&units=10&angle=90", "share=29&units=-1&angle=1.1", "share=NaN&angle=%3Csvg%3E"]) {
  assert.deepEqual(parse(query), parse(""));
}
// Independently calculated by component_bound.py component_example.json with each --units setting.
for (const [units, expected] of [[0.5, [43.03164, 38.03164, 40.31433]], [1, [42.95065, 37.95065, 40.22722]]]) {
  for (let share = 30; share <= 50; share++) {
    const rows = components.compare(share, units);
    assert.deepEqual(Array.from(rows, r => r.id), ["pca", "reduced", "smc"]);
    assert.deepEqual(Array.from(rows, r => r.value), expected);
    assert.deepEqual(Array.from(rows, r => r.conflict), expected.map(value => value > share + 0.5));
  }
  for (let i = 300; i <= 500; i++) {
    const rows = components.compare(i / 10, units, true);
    assert.deepEqual(Array.from(rows, r => r.conflict), expected.map(value => value > i / 10 + 0.05));
  }
}
assert.deepEqual(Array.from(components.compare(39, 0.5), r => r.conflict), [true, false, true]);
assert.deepEqual(Array.from(components.compare(40, 0.5), r => r.conflict), [true, false, false]);
assert.deepEqual(Array.from(components.compare(40, 0.5, true), r => r.conflict), [true, false, true]);
assert.deepEqual(Array.from(components.compare(40.2, 0.5, true), r => r.conflict), [true, false, true]);
assert.deepEqual(Array.from(components.compare(40.2, 1, true), r => r.conflict), [true, false, false]);
// The separate 10-item control has eigenvalues 1 + 4(0.60) ± 5(0.34) on the two group means.
const first = 100 * (1 + 4 * 0.60 + 5 * 0.34) / 10;
const second = 100 * (1 + 4 * 0.60 - 5 * 0.34) / 10;
for (let angle = 0; angle <= 45; angle++) {
  const [a, b] = components.rotate(angle);
  const cos = Math.cos(angle * Math.PI / 180);
  assert.ok(Math.abs(a - (first * cos**2 + second * (1 - cos**2))) < 1e-11);
  assert.ok(Math.abs(a + b - 68) < 1e-11);
  assert.ok(a >= b - 1e-11);
}
assert.deepEqual(Array.from(components.rotate(0)), [51, 17]);
assert.deepEqual(Array.from(components.rotate(45)), [34, 34]);
console.log("Synthetic examples checked, including 444 rounding scenarios and 46 rotation angles.");
const select = [[0,1,2,3],[0,1,5,6],[0,3,2,7]];
let checked = 0;
for (const [n,s] of data.studies.entries()) {
  for (const [label,file] of s.evidence) {
    assert.ok(label.length);
    assert.ok(local(file).length);
    assert.match(file, /^results\/[\w-]+\.(csv|json)$/);
  }
  for (const file of s.programs) assert.ok(local(file).length);
  const anchor = methods.split(/\r?\n/).filter(t => t.startsWith("## "))
    .map(t => t.slice(3).toLowerCase().replaceAll(".","").replaceAll(" ","-"));
  assert.ok(anchor.includes(s.methods), s.methods);
  const rows = local(s.figure.file).trim().split(/\r?\n/).slice(1);
  assert.equal(rows.length, s.figure.rows.length);
  for (const [j,line] of rows.entries()) {
    const cols = line.split(",");
    const expected = select[n].map(i => i === 0 && n < 2 ? cols[i] : Number(cols[i]));
    assert.deepEqual(Object.values(s.figure.rows[j]), expected);
    ++checked;
  }
}
assert.equal(checked,47);
assert.equal(data.studies[1].figure.rows.reduce((sum,r)=>sum+r.changed,0),9980);
assert.equal(data.studies[2].figure.rows.reduce((sum,r)=>sum+r.sessions,0),459);
console.log("All study links to repository files and all 47 chart rows checked.");
