// Fails the build when a sentence exists in one language and not the other, or is empty,
// or when the two languages use different {placeholders}.
import { TEXT } from "./src/text.js";

const { vi, en } = TEXT;
const ph = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");
const problems = [
  ...Object.keys(vi).filter((k) => !(k in en)).map((k) => `en lacks ${k}`),
  ...Object.keys(en).filter((k) => !(k in vi)).map((k) => `vi lacks ${k}`),
  ...Object.entries(vi).filter(([, v]) => !v.trim()).map(([k]) => `vi ${k} is empty`),
  ...Object.entries(en).filter(([, v]) => !v.trim()).map(([k]) => `en ${k} is empty`),
  ...Object.keys(vi).filter((k) => k in en && ph(vi[k]) !== ph(en[k])).map((k) => `${k}: placeholders differ`),
];
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`text check: ${Object.keys(vi).length} keys in vi and en`);
