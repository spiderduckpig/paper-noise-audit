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
for (const filename of ["index.html", "styles.css", "app.js", "charts.js", "data.js", "pairing.js", "components.js", "moments.js", "moments-ui.js", "mark.svg"]) {
  const source = local("docs/" + filename);
  assert.doesNotMatch(source, /[A-Za-z]:[\\/]Users[\\/]|scratch[\\/]|cache[\\/]|gh[pousr]_[\w]{24,}/i);
  assert.doesNotMatch(source, /<script\b[^>]*src=["']http|\bfetch\s*\(|localStorage|sessionStorage/);
  if (filename.endsWith(".js")) new vm.Script(source);
}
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
assert.match(app, /href="#components"/);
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
