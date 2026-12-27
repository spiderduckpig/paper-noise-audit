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
for (const filename of ["index.html", "styles.css", "app.js", "charts.js", "data.js", "pairing.js", "mark.svg"]) {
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
