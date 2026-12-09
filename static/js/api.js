/** Thin client for the serverless API. Errors from the server surface as thrown Error messages. */

/**
 * POST JSON and return the parsed response.
 * @param {string} url
 * @param {object} body
 */
export async function postJson(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

/** Ask the server for ElevenLabs audio; resolves to an audio Blob or throws. */
export async function fetchSpeech(text, language) {
  const res = await fetch("/api/speak", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, language }),
  });
  if (!res.ok) throw new Error((await res.json()).error);
  return res.blob();
}
