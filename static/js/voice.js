/** Read an explanation aloud: ElevenLabs via the server when configured, browser speech otherwise. */
import { fetchSpeech } from "./api.js";
import { $ } from "./dom.js";
import { state } from "./state.js";

const SPEECH_LANG = { en: "en-IN", ta: "ta-IN", hi: "hi-IN", te: "te-IN", kn: "kn-IN", ml: "ml-IN", bn: "bn-IN", mr: "mr-IN" };
let current = null;

function browserSpeech(text, language) {
  const u = new SpeechSynthesisUtterance(text.replace(/\[[^\]]+\]/g, ""));
  u.lang = SPEECH_LANG[language] || "en-IN";
  speechSynthesis.speak(u);
}

/** @param {number} index  position of the stock in the current report */
export async function speak(index) {
  const btn = $(`spk${index}`);
  const label = $(`eng${index}`);
  const { text } = state.last.tickers[index].explanation;
  const { language } = state.last;
  current?.pause();
  current = null;
  speechSynthesis.cancel();
  btn.disabled = true;
  btn.textContent = "Generating voice…";
  try {
    current = new Audio(URL.createObjectURL(await fetchSpeech(text, language)));
    await current.play();
    label.textContent = "voice: ElevenLabs";
  } catch {
    browserSpeech(text, language);
    label.textContent = "voice: browser";
  }
  btn.disabled = false;
  btn.textContent = "Listen";
}
