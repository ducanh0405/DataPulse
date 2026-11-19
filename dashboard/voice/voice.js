// Voice page for Ask. No calculation here: every number comes from the API (/api/v1).
// Records 16 kHz mono WAV in the browser, sends it to /speech/transcribe, shows what was heard,
// sends that text to /ask, shows the answer and plays /speech/{log_id}.
"use strict";

const API = "/api/v1";
const RATE = 16000;
const LABELS = {
  vi: { heard: "Nghe được", understood: "Đã hiểu", answer: "Trả lời", listen: "Nghe lại",
        save: "Lưu bản ghi", nothing: "Không nghe thấy gì, bạn nói lại nhé.",
        down: "Dịch vụ giọng nói đang lỗi, bạn gõ câu hỏi nhé." },
  en: { heard: "Heard", understood: "Understood", answer: "Answer", listen: "Play again",
        save: "Save recording", nothing: "I did not hear anything, please try again.",
        down: "The speech service is down, please type the question." },
};

let conversationId = null;
let lastLang = "vi";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const words = () => LABELS[lastLang] || LABELS.vi;

// -- recording ------------------------------------------------------------------------
// The microphone is opened on the first press and kept open, so a press only starts and
// stops keeping samples: the first word is not lost while the mic wakes up, and a release
// during the browser's permission prompt cannot leave a recording running. The last
// ~0.3 s before the press are kept too (pre-roll), for a question started a bit early.

const PRE_ROLL_CHUNKS = 4; // 4 x 4096 samples, about 0.35 s at 48 kHz
let mic = null;            // {ctx, node, source, stream}, once opened
let pressed = false;       // the button is held down
let capture = null;        // the samples of the question being recorded, or null
let recent = [];           // the last few chunks, kept while idle

async function openMic() {
  if (mic) return mic;
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const ctx = new AudioContext();
  const source = ctx.createMediaStreamSource(stream);
  const node = ctx.createScriptProcessor(4096, 1, 1);
  node.onaudioprocess = (e) => {
    const chunk = new Float32Array(e.inputBuffer.getChannelData(0));
    if (capture) capture.push(chunk);
    else recent = [...recent, chunk].slice(-PRE_ROLL_CHUNKS);
  };
  source.connect(node);
  node.connect(ctx.destination);
  mic = { stream, ctx, node, source };
  return mic;
}

async function press() {
  pressed = true;
  const m = await openMic();
  if (m.ctx.state === "suspended") await m.ctx.resume();
  if (!pressed) return; // let go while the mic was opening (first press: the permission prompt)
  capture = [...recent];
  $("mic").classList.add("recording");
}

function release() {
  pressed = false;
  if (!capture) return null; // nothing was being recorded
  const chunks = capture;
  capture = null;
  recent = [];
  $("mic").classList.remove("recording");
  const blob = new Blob([wavBytes(downsample(concat(chunks), mic.ctx.sampleRate, RATE), RATE)],
    { type: "audio/wav" });
  return blob;
}

// -- calls ----------------------------------------------------------------------------

async function transcribe(blob) {
  const form = new FormData();
  form.append("audio", blob, "question.wav");
  const r = await fetch(`${API}/speech/transcribe`, { method: "POST", body: form });
  const body = await r.json();
  if (!r.ok) throw new Error(body.error?.code || r.status);
  return body.text;
}

async function ask(text) {
  const r = await fetch(`${API}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, conversation_id: conversationId }),
  });
  const body = await r.json();
  if (!r.ok) throw new Error(body.error?.message || r.status);
  return body;
}

// Plays the logged answer's audio. When the speech service is down (503), the browser's own
// voice reads the same logged text in the answer's language: never text typed by the user.
async function play(speech, lang) {
  if (!speech?.audio_url) return;
  try {
    const r = await fetch(speech.audio_url);
    if (!r.ok) throw new Error(r.status);
    const audio = new Audio(URL.createObjectURL(await r.blob()));
    await audio.play();
  } catch (e) {
    if (!("speechSynthesis" in window) || !speech.text) return;
    const u = new SpeechSynthesisUtterance(speech.text);
    u.lang = lang === "en" ? "en-US" : "vi-VN";
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  }
}

// -- showing --------------------------------------------------------------------------

function chips(u) {
  if (!u) return "";
  const parts = [u.metric?.label, u.period?.label, u.compare, ...Object.values(u.filters || {})];
  return parts.filter(Boolean).map((p) => `<span class="chip">${esc(p)}</span>`).join("");
}

function table(t) {
  if (!t || !t.columns) return "";
  const head = t.columns.map((c) => `<th>${esc(c)}</th>`).join("");
  const fmt = (x) => (typeof x === "number" ? x.toLocaleString(lastLang === "en" ? "en-US" : "vi-VN",
    { maximumFractionDigits: 2 }) : esc(x));
  const rows = t.rows.map((r) => `<tr>${r.map((x) => `<td>${fmt(x)}</td>`).join("")}</tr>`).join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;
}

function show(heard, a, recording) {
  lastLang = a.lang || lastLang;
  const w = words();
  const notes = (a.notes || []).map((n) => `<div class="note">${esc(n)}</div>`).join("");
  const sources = (a.sources || []).map((s) => esc(`${s.name}${s.detail ? ": " + s.detail : ""}`)).join(" · ");
  const save = recording ? `<a download="question.wav" href="${URL.createObjectURL(recording)}">${w.save}</a>` : "";
  const el = document.createElement("section");
  el.className = "turn";
  el.innerHTML = `
    <div class="label">${w.heard}</div><div class="heard">${esc(heard)}</div>
    ${a.understood ? `<div class="label">${w.understood}</div><div class="chips">${chips(a.understood)}</div>` : ""}
    <div class="label">${w.answer}</div><div class="answer">${esc(a.text)}</div>
    ${notes}${table(a.table)}
    ${sources ? `<div class="sources">${sources}</div>` : ""}
    <div class="row"><button class="secondary" data-listen>${w.listen}</button>${save}</div>`;
  el.querySelector("[data-listen]").onclick = () => play(a.speech, a.lang);
  $("turns").prepend(el);
  play(a.speech, a.lang);
}

function fail(message) {
  const el = document.createElement("section");
  el.className = "turn error";
  el.textContent = message;
  $("turns").prepend(el);
}

async function run(text, recording) {
  if (!text.trim()) return;
  try {
    const a = await ask(text);
    conversationId = a.conversation_id || conversationId;
    show(text, a, recording);
  } catch (e) {
    fail(String(e.message || e));
  }
}

// -- wiring ---------------------------------------------------------------------------

async function released() {
  const blob = release();
  if (!blob) return;
  try {
    const text = await transcribe(blob);
    if (!text) return fail(words().nothing);
    $("question").value = text;
    await run(text, blob);
  } catch (e) {
    fail(String(e.message).includes("service_unavailable") ? words().down : String(e.message || e));
  }
}

const button = $("mic");
button.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  press().catch((x) => fail(String(x)));
});
button.addEventListener("pointerup", released);
button.addEventListener("pointerleave", () => { if (pressed) released(); });
$("send").onclick = () => run($("question").value);
$("question").addEventListener("keydown", (e) => { if (e.key === "Enter") run($("question").value); });
