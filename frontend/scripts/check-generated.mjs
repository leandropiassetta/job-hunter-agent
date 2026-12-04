// CI check of the generated contracts and the bundle (ADR-0024): the
// validators run without node_modules and the bundle uses no eval.
import { copyFileSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const isolated = mkdtempSync(join(tmpdir(), "job-hunter-validators-"));
try {
  const target = join(isolated, "validators.mjs");
  copyFileSync(join(root, "src/generated/validators.js"), target);
  const validators = await import(target);
  const names = Object.keys(validators);
  if (names.length === 0) throw new Error("no validators were generated");
  for (const name of names) {
    if (validators[name]({}) !== false) throw new Error(`${name} accepted an empty object`);
  }
  console.log(`validators run without dependencies: ${names.length}`);
} finally {
  rmSync(isolated, { recursive: true, force: true });
}

const assets = join(root, "../src/job_hunter/api/static/assets");
for (const file of readdirSync(assets).filter((name) => name.endsWith(".js"))) {
  if (/\beval\s*\(|new\s+Function\s*\(/.test(readFileSync(join(assets, file), "utf8"))) {
    throw new Error(`${file} uses eval or new Function, incompatible with the CSP`);
  }
}
console.log("bundle uses neither eval nor new Function");
