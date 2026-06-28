const KEY_STORE = "clip2steps_groq_key";

const form = document.querySelector("#breakdown-form");
const statusBox = document.querySelector("#status");
const results = document.querySelector("#results");
const submitButton = document.querySelector("#submit-button");
const copyButton = document.querySelector("#copy-button");
const urlInput = document.querySelector("#video-url");

const settingsButton = document.querySelector("#settings-button");
const settingsPanel = document.querySelector("#settings-panel");
const apiKeyInput = document.querySelector("#api-key");
const saveKeyButton = document.querySelector("#save-key");
const clearKeyButton = document.querySelector("#clear-key");

let latestResultText = "";

// ---- API key (stored in this browser only) ----
function getKey() {
  return (localStorage.getItem(KEY_STORE) || "").trim();
}

apiKeyInput.value = getKey();

function openSettings(open) {
  settingsPanel.hidden = !open;
  settingsButton.setAttribute("aria-expanded", String(open));
  if (open) apiKeyInput.focus();
}

settingsButton.addEventListener("click", () => openSettings(settingsPanel.hidden));

saveKeyButton.addEventListener("click", () => {
  const k = apiKeyInput.value.trim();
  if (!k) {
    setStatus("Paste your Groq key first.", { isError: true });
    return;
  }
  localStorage.setItem(KEY_STORE, k);
  setStatus("Key saved in this browser.", { ok: true });
  setTimeout(() => setStatus(""), 1600);
  openSettings(false);
});

clearKeyButton.addEventListener("click", () => {
  localStorage.removeItem(KEY_STORE);
  apiKeyInput.value = "";
  setStatus("Saved key cleared.", { ok: true });
  setTimeout(() => setStatus(""), 1600);
});

// ---- status / rendering ----
function setStatus(message, { isError = false, ok = false, loading = false } = {}) {
  statusBox.hidden = !message;
  statusBox.classList.toggle("error", Boolean(isError));
  statusBox.classList.toggle("ok", Boolean(ok));
  statusBox.classList.toggle("loading", Boolean(loading));
  statusBox.innerHTML = "";

  if (!message) return;

  if (loading) {
    const spinner = document.createElement("span");
    spinner.className = "spinner";
    spinner.setAttribute("aria-hidden", "true");
    statusBox.appendChild(spinner);
  }
  statusBox.appendChild(document.createTextNode(message));
}

function setList(selector, items, emptyText = "None mentioned.") {
  const node = document.querySelector(selector);
  node.innerHTML = "";

  if (!items || items.length === 0) {
    const li = document.createElement("li");
    li.textContent = emptyText;
    node.appendChild(li);
    return;
  }

  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = item;
    node.appendChild(li);
  }
}

function renderResult(data) {
  results.hidden = false;

  document.querySelector("#source-type").textContent = `Source: ${data.source_type.replaceAll("_", " ")}`;
  document.querySelector("#video-title").textContent = data.title || "Breakdown";
  document.querySelector("#summary").textContent = data.summary;
  document.querySelector("#word-count").textContent = `${data.summary_word_count} words · ${data.transcript_chars_used.toLocaleString()} transcript characters used`;

  setList("#baby-steps", data.baby_steps, "No steps found.");
  setList("#key-takeaways", data.key_takeaways);
  setList("#tools", data.tools_or_materials);
  setList("#safety-notes", data.safety_notes, "No safety notes mentioned.");

  latestResultText = [
    `Summary:\n${data.summary}`,
    `\nBaby steps:\n${(data.baby_steps || []).map((s, i) => `${i + 1}. ${s}`).join("\n")}`,
    `\nKey takeaways:\n${(data.key_takeaways || []).map((s) => `- ${s}`).join("\n")}`,
    `\nTools/materials:\n${(data.tools_or_materials || []).map((s) => `- ${s}`).join("\n")}`,
    `\nSafety notes:\n${(data.safety_notes || []).map((s) => `- ${s}`).join("\n")}`,
  ].join("\n");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const key = getKey();
  const url = urlInput.value.trim();

  if (!key) {
    setStatus("Add your free Groq API key in Settings first.", { isError: true });
    openSettings(true);
    return;
  }
  if (!url) {
    setStatus("Paste a video link.", { isError: true });
    return;
  }

  const payload = {
    url,
    max_summary_words: Number(document.querySelector("#max-words").value || 200),
  };

  submitButton.disabled = true;
  submitButton.textContent = "Working…";
  results.hidden = true;
  setStatus("Analysing video. Captions are quick; audio transcription can take longer.", {
    loading: true,
  });

  try {
    const response = await fetch("/api/breakdown", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Groq-Key": key,
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Breakdown failed.");
    }

    renderResult(data);
    setStatus("");
  } catch (error) {
    const message =
      error.name === "TypeError"
        ? "Could not reach the server. Check your connection and try again."
        : error.message || "Something went wrong.";
    setStatus(message, { isError: true });
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Create breakdown";
  }
});

copyButton.addEventListener("click", async () => {
  if (!latestResultText) return;
  try {
    await navigator.clipboard.writeText(latestResultText);
    copyButton.textContent = "Copied";
  } catch {
    copyButton.textContent = "Copy failed";
  }
  setTimeout(() => {
    copyButton.textContent = "Copy";
  }, 1400);
});
