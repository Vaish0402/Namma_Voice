let currentDraft = null;
let gpsCoords = { latitude: null, longitude: null };
let lastConfirmedRef = "";

const UI_STRINGS = {
  en: {
    subtitle: "Speak or type a Bengaluru civic issue in Kannada, Hindi, or English",
    micBtn: "🎙️ Start Speaking",
    ready: "Ready to listen.",
  },
  kn: {
    subtitle: "ಬೆಂಗಳೂರಿನ ನಾಗರಿಕ ಸಮಸ್ಯೆಯನ್ನು ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಹೇಳಿ",
    micBtn: "🎙️ ಮಾತನಾಡಲು ಪ್ರಾರಂಭಿಸಿ",
    ready: "ಕೇಳಲು ಸಿದ್ಧವಾಗಿದೆ.",
  },
  hi: {
    subtitle: "बेंगलुरु की नागरिक समस्या कन्नड़, हिंदी या अंग्रेज़ी में बोलें या लिखें",
    micBtn: "🎙️ बोलना शुरू करें",
    ready: "सुनने के लिए तैयार।",
  },
};

const langSelect = document.getElementById("lang-select");
const transcriptInput = document.getElementById("transcript-input");
const micStatus = document.getElementById("mic-status");
const confirmBtn = document.getElementById("btn-confirm");

langSelect.addEventListener("change", () => {
  const lang = langSelect.value;
  const copy = UI_STRINGS[lang] || UI_STRINGS.en;
  document.getElementById("subtitle-text").textContent = copy.subtitle;
  document.getElementById("btn-mic").textContent = copy.micBtn;
  micStatus.textContent = copy.ready;
});

function speakConfirmation(text, lang) {
  if (!("speechSynthesis" in window)) return;
  const utter = new SpeechSynthesisUtterance(text);
  const localeMap = { en: "en-IN", kn: "kn-IN", hi: "hi-IN" };
  utter.lang = localeMap[lang] || "en-IN";
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utter);
}

async function analyzeTranscript(transcript, extra = {}) {
  const lang = langSelect.value || "en";
  const res = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      transcript,
      language: lang,
      existing_draft: currentDraft,
      latitude: gpsCoords.latitude,
      longitude: gpsCoords.longitude,
      ...extra,
    }),
  });
  currentDraft = await res.json();
  renderDraft(currentDraft);
}

function formatLocation(loc) {
  if (!loc) return "—";
  const parts = [];
  if (loc.landmark) parts.push(loc.landmark);
  if (loc.area) parts.push(loc.area);
  if (loc.latitude !== null && loc.longitude !== null) {
    parts.push(`GPS (${loc.latitude.toFixed(4)}, ${loc.longitude.toFixed(4)})`);
  }
  return parts.length ? parts.join(" • ") : "Missing";
}

function renderDraft(draft) {
  document.getElementById("field-category").textContent = draft.category || "Unknown";
  document.getElementById("field-severity").textContent = draft.severity || "Unknown";
  document.getElementById("field-location").textContent = formatLocation(draft.location);

  const badge = document.getElementById("status-badge");
  if (draft.is_noisy) {
    badge.textContent = "Noisy / unclear input";
    badge.className = "text-xs px-2.5 py-0.5 rounded-full bg-rose-100 text-rose-800";
  } else if (draft.is_complete) {
    badge.textContent = "Ready to submit";
    badge.className = "text-xs px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800";
  } else {
    badge.textContent = `Missing: ${draft.missing_fields.join(", ")}`;
    badge.className = "text-xs px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800";
  }

  confirmBtn.disabled = !draft.is_complete;

  const followupBox = document.getElementById("followup-box");
  const followupText = document.getElementById("followup-text");
  if (draft.followup_question) {
    followupText.textContent = draft.followup_question;
    followupBox.classList.remove("hidden");
  } else {
    followupBox.classList.add("hidden");
  }

  if (draft.department) {
    document.getElementById("dept-name").textContent =
      `${draft.department.agency_name} — ${draft.department.department}`;
    document.getElementById("dept-meta").textContent =
      `Helpline: ${draft.department.helpline} | Portal: ${draft.department.portal} | SLA: ${draft.department.sla_hours}h`;
  }
}

confirmBtn.addEventListener("click", async () => {
  if (!currentDraft || !currentDraft.is_complete) return;
  confirmBtn.disabled = true;

  const res = await fetch("/api/complaints/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ draft: currentDraft }),
  });

  if (!res.ok) {
    confirmBtn.disabled = false;
    micStatus.textContent = "Could not confirm complaint. Check missing details.";
    return;
  }

  const confirmed = await res.json();
  lastConfirmedRef = confirmed.reference_id;
  document.getElementById("receipt-ref").textContent = confirmed.reference_id;
  document.getElementById("receipt-msg").textContent = confirmed.confirmation_message;
  document.getElementById("receipt-box").classList.remove("hidden");

  const badge = document.getElementById("status-badge");
  badge.textContent = "Submitted";
  badge.className = "text-xs px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-800";

  speakConfirmation(confirmed.confirmation_message, confirmed.language);
  loadRecentComplaints();
});

document.getElementById("btn-copy-ref").addEventListener("click", async () => {
  if (!lastConfirmedRef) return;
  await navigator.clipboard.writeText(lastConfirmedRef);
  document.getElementById("btn-copy-ref").textContent = "Copied!";
  setTimeout(() => {
    document.getElementById("btn-copy-ref").textContent = "Copy Reference ID";
  }, 1500);
});

async function loadRecentComplaints() {
  const res = await fetch("/api/complaints?limit=5");
  if (!res.ok) return;
  const items = await res.json();
  const list = document.getElementById("recent-list");
  if (!items.length) {
    list.innerHTML = `<li class="py-2 text-xs text-slate-500">No complaints registered yet.</li>`;
    return;
  }
  list.innerHTML = items
    .map(
      (item) => `
      <li class="py-2.5 flex items-center justify-between gap-2">
        <div>
          <p class="font-mono text-xs font-semibold text-slate-900">${item.reference_id}</p>
          <p class="text-xs text-slate-600">${item.category} • ${item.department.agency_code} (${item.department.helpline})</p>
        </div>
        <span class="text-xs px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-medium">${item.status}</span>
      </li>`
    )
    .join("");
}

document.getElementById("btn-track").addEventListener("click", async () => {
  const ref = document.getElementById("track-input").value.trim();
  const box = document.getElementById("track-result");
  if (!ref) return;
  const res = await fetch(`/api/complaints/${encodeURIComponent(ref)}`);
  box.classList.remove("hidden");
  if (!res.ok) {
    box.textContent = `No complaint found for reference ID "${ref}".`;
    box.className = "mb-3 p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800";
    return;
  }
  const item = await res.json();
  box.className = "mb-3 p-3 rounded-lg bg-slate-50 border text-xs text-slate-800";
  box.innerHTML = `<strong>${item.reference_id}</strong> — Status: <strong>${item.status}</strong><br/>
    Issue: ${item.category} (${item.severity}) • Agency: ${item.department.agency_name} (Helpline: ${item.department.helpline})`;
});

document.getElementById("btn-refresh-list").addEventListener("click", loadRecentComplaints);

document.getElementById("btn-send").addEventListener("click", () => {
  const text = transcriptInput.value.trim();
  if (!text) return;
  analyzeTranscript(text);
  transcriptInput.value = "";
});

transcriptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    document.getElementById("btn-send").click();
  }
});

document.getElementById("btn-demo").addEventListener("click", () => {
  currentDraft = null;
  document.getElementById("receipt-box").classList.add("hidden");
  const sample = "Namma street alli neeru leak aagthide, bus stop hattira";
  transcriptInput.value = sample;
  analyzeTranscript(sample);
});

document.getElementById("btn-noisy").addEventListener("click", () => {
  currentDraft = null;
  document.getElementById("receipt-box").classList.add("hidden");
  const noisy = "uhh... [static] ... hmm ...";
  transcriptInput.value = noisy;
  analyzeTranscript(noisy);
});

document.getElementById("btn-reset").addEventListener("click", () => {
  currentDraft = null;
  gpsCoords = { latitude: null, longitude: null };
  transcriptInput.value = "";
  document.getElementById("input-landmark").value = "";
  document.getElementById("field-category").textContent = "—";
  document.getElementById("field-severity").textContent = "—";
  document.getElementById("field-location").textContent = "—";
  document.getElementById("dept-name").textContent = "—";
  document.getElementById("dept-meta").textContent = "Helpline: —";
  document.getElementById("followup-box").classList.add("hidden");
  document.getElementById("receipt-box").classList.add("hidden");
  confirmBtn.disabled = true;
  const badge = document.getElementById("status-badge");
  badge.textContent = "Waiting for input";
  badge.className = "text-xs px-2.5 py-0.5 rounded-full bg-slate-200 text-slate-700";
});

document.getElementById("btn-gps").addEventListener("click", () => {
  if (!navigator.geolocation) {
    micStatus.textContent = "Geolocation not supported in this browser.";
    return;
  }
  micStatus.textContent = "Fetching GPS coordinates...";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      gpsCoords.latitude = pos.coords.latitude;
      gpsCoords.longitude = pos.coords.longitude;
      micStatus.textContent = "GPS location attached.";
      analyzeTranscript("");
    },
    () => {
      micStatus.textContent = "GPS permission denied. Please type a landmark instead.";
    }
  );
});

document.getElementById("btn-apply-location").addEventListener("click", () => {
  const landmark = document.getElementById("input-landmark").value.trim();
  if (!landmark) return;
  analyzeTranscript("", { manual_landmark: landmark });
});

document.getElementById("btn-mic").addEventListener("click", () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    micStatus.textContent = "Speech recognition unavailable in this browser. Type your complaint instead.";
    return;
  }
  const recognition = new SpeechRecognition();
  const localeMap = { en: "en-IN", kn: "kn-IN", hi: "hi-IN" };
  recognition.lang = localeMap[langSelect.value] || "en-IN";
  recognition.interimResults = false;

  micStatus.textContent = "Listening...";
  recognition.start();

  recognition.onresult = (event) => {
    const spoken = event.results[0][0].transcript;
    transcriptInput.value = spoken;
    micStatus.textContent = `Heard: "${spoken}"`;
    analyzeTranscript(spoken);
  };

  recognition.onerror = (event) => {
    micStatus.textContent = `Mic error (${event.error}). Try typing or Demo mode.`;
  };
});

// Load any existing complaints on page load
loadRecentComplaints();