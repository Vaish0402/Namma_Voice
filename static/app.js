const GREETINGS = {
  "kn-IN": "ನಮಸ್ಕಾರ! ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಮಾತನಾಡಿ, ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
  "hi-IN": "नमस्ते! अपनी समस्या बोलकर बताएं, मैं मदद करूँगा।",
  "en-IN": "Namaskara! Speak your civic issue and I will help.",
};

const MIC_LABELS = {
  "kn-IN": "ಮಾತನಾಡಲು ಒತ್ತಿ",
  "hi-IN": "बोलने के लिए दबाएं",
  "en-IN": "Tap to Speak",
};

const LISTENING_LABELS = {
  "kn-IN": "ಕೇಳುತ್ತಿದ್ದೇನೆ...",
  "hi-IN": "सुन रहा हूँ...",
  "en-IN": "Listening...",
};

let currentLang = "kn-IN";
let recognition = null;
let isListening = false;

const greetingEl = document.getElementById("greeting-text");
const micBtn = document.getElementById("mic-btn");
const micLabelEl = document.getElementById("mic-label");
const statusEl = document.getElementById("status-text");
const demoBtn = document.getElementById("demo-btn");
const noisyBtn = document.getElementById("noisy-btn");
const modeBannerEl = document.getElementById("mode-banner");

function speak(text) {
  if (!("speechSynthesis" in window) || !text) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = currentLang;
  window.speechSynthesis.speak(utter);
}

function applyLanguage(lang, shouldSpeak = false) {
  currentLang = lang;
  document.body.dataset.lang = lang;
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === lang);
  });
  greetingEl.textContent = GREETINGS[lang] || GREETINGS["en-IN"];
  micLabelEl.textContent = isListening ? LISTENING_LABELS[lang] : MIC_LABELS[lang];
  if (shouldSpeak) {
    speak(greetingEl.textContent);
  }
}

async function loadConfig() {
  try {
    const res = await fetch("/api/config");
    const data = await res.json();
    modeBannerEl.textContent = data.llm
      ? "AI mode active"
      : "AI key not set, using basic mode";
  } catch {
    modeBannerEl.textContent = "AI key not set, using basic mode";
  }
}

function renderUnderstanding(transcript, data) {
  document.getElementById("transcript-out").textContent = transcript || "(empty)";
  document.getElementById("category-out").textContent = data.category;
  document.getElementById("landmark-out").textContent = data.landmark || "—";
  document.getElementById("duration-out").textContent = data.duration || "—";
  document.getElementById("urgency-out").textContent = data.urgency;
  document.getElementById("missing-out").textContent =
    data.missing && data.missing.length ? data.missing.join(", ") : "none";
  document.getElementById("confidence-out").textContent = data.confidence;
}

async function sendTranscript(transcript) {
  statusEl.textContent = "Understanding...";
  try {
    const res = await fetch("/api/understand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: transcript, lang: currentLang }),
    });
    const data = await res.json();
    renderUnderstanding(transcript, data);

    if (data.category === "unknown" || !transcript.trim()) {
      const msg = "Sorry, it is noisy. Please say it once more, closer to the phone.";
      statusEl.textContent = msg;
      speak(msg);
    } else {
      const locPart = data.landmark ? ` near ${data.landmark}` : "";
      const msg = `I understood ${data.category.replace("_", " ")}${locPart}.`;
      statusEl.textContent = msg;
      speak(msg);
    }
  } catch {
    statusEl.textContent = "Could not reach server.";
  }
}

function setupSpeechRecognition() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    statusEl.textContent = "Browser speech recognition unavailable. Use Demo mode.";
    return null;
  }
  const rec = new SpeechRec();
  rec.interimResults = false;
  rec.maxAlternatives = 1;

  rec.onstart = () => {
    isListening = true;
    micBtn.classList.add("listening");
    micBtn.setAttribute("aria-pressed", "true");
    micLabelEl.textContent = LISTENING_LABELS[currentLang];
    statusEl.textContent = LISTENING_LABELS[currentLang];
  };

  rec.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    sendTranscript(transcript);
  };

  rec.onerror = () => {
    sendTranscript("");
  };

  rec.onend = () => {
    isListening = false;
    micBtn.classList.remove("listening");
    micBtn.setAttribute("aria-pressed", "false");
    micLabelEl.textContent = MIC_LABELS[currentLang];
  };

  return rec;
}

document.querySelectorAll(".lang-btn").forEach((btn) => {
  btn.addEventListener("click", () => applyLanguage(btn.dataset.lang, true));
});

micBtn.addEventListener("click", () => {
  if (!recognition) {
    recognition = setupSpeechRecognition();
  }
  if (!recognition) return;
  if (isListening) {
    recognition.stop();
  } else {
    recognition.lang = currentLang;
    recognition.start();
  }
});

demoBtn.addEventListener("click", () => {
  sendTranscript("Namma street alli neeru leak aagthide, bus stop hattira");
});

noisyBtn.addEventListener("click", () => {
  sendTranscript("shhh krrrrr noise");
});

applyLanguage(currentLang, false);
loadConfig();