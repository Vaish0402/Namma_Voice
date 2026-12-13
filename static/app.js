// NammaVoice: voice conversation loop.
// speak -> listen -> analyze -> (ask follow-up, max 2) -> read card aloud -> yes/no -> submit.

const LOCALE = { en: "en-IN", kn: "kn-IN", hi: "hi-IN" };
const MAX_QUESTIONS = 2;
const MAX_RETRIES = 2;
const MY_REFS_KEY = "nammavoice.myRefs";
const MY_REFS_MAX = 20;

const YES_WORDS = new Set([
  "yes", "yeah", "yep", "yup", "ok", "okay", "sure", "correct", "right", "submit",
  "haan", "han", "haa", "ha", "ji", "jee", "theek", "thik", "sahi",
  "houdu", "haudu", "howdu", "sari", "sariyagide",
  "हाँ", "हां", "जी", "ठीक", "सही", "ಹೌದು", "ಸರಿ",
]);
const NO_WORDS = new Set([
  "no", "nope", "nahi", "nahin", "wrong", "cancel",
  "illa", "ila", "beda", "bedi",
  "नहीं", "नही", "गलत", "ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು",
]);

// Demo scripts follow the language the user picked (Kannada keeps the code-mixed sentence).
const DEMO_SCRIPTS = {
  en: ["Water is leaking on my street", "near the bus stop", "yes"],
  kn: ["Namma street alli neeru leak aagthide", "bus stop hattira", "houdu"],
  hi: ["मेरी गली में पानी लीक हो रहा है", "बस स्टॉप के पास", "हाँ"],
};

const T = {
  en: {
    subtitle: "Speak your Bengaluru civic problem in Kannada, Hindi or English",
    micIdle: "Tap to speak",
    micListening: "Listening…",
    gps: "Use my location",
    reset: "Start over",
    yes: "Yes, submit",
    no: "No",
    greet: "Namaskara! Tell me your problem.",
    noisy: "Sorry, I could not hear you well. Please say it again.",
    unsupported: "Sorry, I cannot handle that yet. I can help with water leaks, potholes, garbage, sewage and streetlights.",
    retry: "Sorry, I did not catch that. Please try again.",
    giveUp: "I am having trouble hearing. Please try Demo mode.",
    tooMany: "I could not get all the details. Please start over.",
    locationRetry: "I couldn't get your location. Can you repeat that?",
    locationGiveUp: "I still could not get the location. Please tap Use My Location.",
    photoAsk: "Do you want to attach a picture?",
    photoAttached: "Photo attached.",
    photoLabel: "Photo",
    photoTake: "Take photo",
    photoSkip: "Skip",
    camTitle: "Take a photo of the problem",
    camHintLive: "Point the camera at the problem and say take photo, or tap the button.",
    camHintPreview: "Say yes to use this photo, or say retake to try again.",
    camDenied: "I could not open the camera. Tap Open camera app, or Skip.",
    camTake: "Take photo",
    camUse: "Use photo",
    camRetake: "Retake",
    camSkip: "Skip",
    camApp: "Open camera app",
    photoRejected: "The photo could not be saved, so I removed it. Shall I submit without it?",
    moreDetails: "More details",
    reportDescription: "Report description",
    viewDetails: "View details",
    resTitle: "Issue resolved",
    resolvedOn: "Resolved on",
    timeTaken: "Time taken",
    serviceTarget: "Service target",
    resFixedBy: "Fixed by",
    resContact: "Technician contact",
    resTeam: "Team",
    resOffice: "Responsible office",
    resHelpline: "Helpline",
    resVerifiedBy: "Checked by",
    resWorkDone: "Work done",
    resBefore: "As reported",
    resAfter: "After repair",
    resSampleNote: "Sample data for demonstration. The names and phone number are fictional.",
    resDays: (n) => `${n} ${n === 1 ? "day" : "days"}`,
    resHours: (n) => `${n} ${n === 1 ? "hour" : "hours"}`,
    yesNo: "Please say yes or no.",
    tapButton: "Please tap the green button to submit.",
    restart: "Okay, let us start again. What is the problem?",
    cancelled: "Okay, cancelled. Tap the mic whenever you want to start again.",
    gpsOk: "Got your location.",
    gpsFail: "I could not get your location. Please say a landmark.",
    noMic: "Voice is not available in this browser. Please use Chrome, or tap Demo mode.",
    submitted: "Done. Your complaint is registered. Your reference number is on the screen.",
    submitFail: "Sorry, I could not submit. Please start over.",
    urgency: { low: "Low", medium: "Medium", high: "High" },
    prioLabel: "Priority",
    prioLevels: { critical: "Critical", high: "High", medium: "Medium", low: "Low", closed: "Closed" },
    heard: "You said:",
    cardTitle: "Complaint card",
    said: "You said",
    changeCategory: "Change problem",
    changeLocation: "Change location",
    typeLink: "Can't speak? Correct by typing",
    typeApply: "Apply correction",
    askCategory: "What is the correct problem?",
    askLocation: "What is the correct location?",
    demo: "Demo mode",
    tagline: "Speak. Report. Resolve.",
    lblProblem: "Problem",
    lblUrgency: "Urgency",
    lblLocation: "Location",
    lblGoesTo: "Goes to",
    wardWord: "Ward",
    registered: "Complaint registered",
    keepAsIs: "Keep as is",
    editProblem: "Problem",
    editLocation: "Location / landmark",
    gpsPlace: "GPS location",
    categories: { water_leak: "Water leak", pothole: "Pothole", garbage: "Garbage", sewage: "Sewage", streetlight: "Streetlight", power_outage: "Power cut", drainage: "Drain", traffic_signal: "Traffic signal" },
    statuses: { REGISTERED: "Registered", ACKNOWLEDGED: "Acknowledged", IN_PROGRESS: "In progress", RESOLVED: "Resolved" },
    pageHeading: "What's the problem near you?",
    howTitle: "How it works",
    howSteps: [["Speak", " your problem in Kannada, Hindi or English"], ["We understand", " and pick the category and location"], ["It is routed", " to the right civic department"]],
    commonTitle: "Common issues",
    tiles: {
      roads: { label: "Roads", say: "Pothole on my road" },
      garbage: { label: "Garbage", say: "Garbage not collected" },
      water: { label: "Water", say: "Water is leaking" },
      lights: { label: "Lights", say: "Streetlight not working" },
      drains: { label: "Drains", say: "Drain is overflowing" },
    },
    footer: "Made for Bengaluru",
    reportFirst: "Report your first issue",
    close: "Close",
    noVoice: "No voice installed for this language, showing text only.",
    sample: "Sample data",
    timelineTitle: "Progress",
    reminderSent: "Reminder sent to the department",
    similar: (n) => `${n} other ${n === 1 ? "person has" : "people have"} reported this nearby`,
    verify: (c) => `I think this is: ${c}. Is that right?`,
    yesOnly: "Yes",
    sourceAi: "Understood with AI",
    sourceRules: "Basic matching",
    micProcessing: "Processing…",
    tabHome: "Home",
    tabHistory: "History",
    historyTitle: "Past complaints",
    refresh: "Refresh",
    noHistory: "No complaints yet. Speak one from the Home tab.",
    // --- redesign copy ---
    pageEyebrow: "BENGALURU / CIVIC REPORTING",
    heroEyebrow: "Report by voice",
    heroTitle: "Tell us what happened.",
    heroExample: "Try saying “There’s a water leak near the Jayanagar bus stand.”",
    tapSpeak: "Tap to speak",
    howFoot: "Already reported an issue?",
    howReports: "My reports",
    vpStep: "NEW REPORT / STEP 01 OF 03",
    vpTitle: "Listening…",
    vpSub: "Tell us what happened and where.",
    vpState: "Listening",
    vpStateDemo: "Demo audio",
    vpStateLive: "Live microphone",
    vpSpeaking: "Speaking",
    vpThinking: "Understanding…",
    vpPaused: "Paused",
    popupClose: "Close",
    pageHeading: "What needs fixing near you?",
    subtitle: "Report a civic issue in Kannada, Hindi or English.",
    howTitle: "How it works",
    howSteps: [["Describe the issue", " Speak or type what happened."], ["Check the details", " Confirm the issue and its location."], ["Submit and track", " Get a reference ID to follow updates."]],
    commonTitle: "Start with a common issue",
    footer: "NammaVoice / Bengaluru civic reporting",
    tagline: "Bengaluru civic reporting",
    tabHome: "Report an issue",
    tabHistory: "My reports",
    micIdle: "Tap to speak",
    historyTitle: "My reports",
    searchPlaceholder: "Search by ID, issue or place…",
    noHistory: "No reports yet. Report an issue to see it here.",
    latestUpdate: "Latest update",
    lblDept: "Responsible department",
    reportFirst: "Report an issue",
    statusHelp: {"REGISTERED": "Report received · Awaiting department acknowledgment", "ACKNOWLEDGED": "Acknowledged · The department has seen your report", "IN_PROGRESS": "In progress · The department is working on it", "RESOLVED": "Resolved · The department marked this as done"},
    close: "Back to my reports",
  },
  kn: {
    subtitle: "ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಹೇಳಿ",
    micIdle: "ಮಾತನಾಡಲು ಒತ್ತಿ",
    micListening: "ಕೇಳುತ್ತಿದ್ದೇನೆ…",
    gps: "ನನ್ನ ಸ್ಥಳ",
    reset: "ಮತ್ತೆ ಶುರು",
    yes: "ಹೌದು, ಸಲ್ಲಿಸಿ",
    no: "ಇಲ್ಲ",
    greet: "ನಮಸ್ಕಾರ! ನಿಮ್ಮ ಸಮಸ್ಯೆ ಹೇಳಿ.",
    noisy: "ಕ್ಷಮಿಸಿ, ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.",
    unsupported: "ಕ್ಷಮಿಸಿ, ಇದನ್ನು ನಾನು ಇನ್ನೂ ನಿಭಾಯಿಸಲಾರೆ. ನೀರಿನ ಸೋರಿಕೆ, ರಸ್ತೆ ಗುಂಡಿ, ಕಸ, ಚರಂಡಿ ಮತ್ತು ಬೀದಿ ದೀಪದ ಸಮಸ್ಯೆಗಳಿಗೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ.",
    retry: "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    giveUp: "ಕೇಳಿಸಲು ತೊಂದರೆ ಆಗುತ್ತಿದೆ. ಡೆಮೊ ಮೋಡ್ ಬಳಸಿ.",
    tooMany: "ಎಲ್ಲಾ ವಿವರ ಸಿಗಲಿಲ್ಲ. ಮತ್ತೆ ಶುರು ಮಾಡಿ.",
    locationRetry: "ನಿಮ್ಮ ಸ್ಥಳ ಸಿಗಲಿಲ್ಲ. ಮತ್ತೊಮ್ಮೆ ಹೇಳಬಹುದೇ?",
    locationGiveUp: "ಸ್ಥಳ ಇನ್ನೂ ಸಿಗಲಿಲ್ಲ. 'ನನ್ನ ಸ್ಥಳ' ಒತ್ತಿ.",
    photoAsk: "ಚಿತ್ರ ಸೇರಿಸಬೇಕೇ?",
    photoAttached: "ಚಿತ್ರ ಸೇರಿಸಲಾಗಿದೆ.",
    photoLabel: "ಚಿತ್ರ",
    photoTake: "ಫೋಟೋ ತೆಗೆಯಿರಿ",
    photoSkip: "ಬೇಡ",
    camTitle: "ಸಮಸ್ಯೆಯ ಫೋಟೋ ತೆಗೆಯಿರಿ",
    camHintLive: "ಕ್ಯಾಮೆರಾವನ್ನು ಸಮಸ್ಯೆಯ ಕಡೆಗೆ ಹಿಡಿದು 'ಫೋಟೋ ತೆಗೆ' ಎನ್ನಿ, ಅಥವಾ ಬಟನ್ ಒತ್ತಿ.",
    camHintPreview: "ಈ ಫೋಟೋ ಬಳಸಲು 'ಹೌದು' ಎನ್ನಿ, ಮತ್ತೆ ತೆಗೆಯಲು 'ಮತ್ತೆ' ಎನ್ನಿ.",
    camDenied: "ಕ್ಯಾಮೆರಾ ತೆರೆಯಲಾಗಲಿಲ್ಲ. 'ಕ್ಯಾಮೆರಾ ಆಪ್ ತೆರೆಯಿರಿ' ಅಥವಾ 'ಬೇಡ' ಒತ್ತಿ.",
    camTake: "ಫೋಟೋ ತೆಗೆಯಿರಿ",
    camUse: "ಈ ಫೋಟೋ ಬಳಸಿ",
    camRetake: "ಮತ್ತೆ ತೆಗೆಯಿರಿ",
    camSkip: "ಬೇಡ",
    camApp: "ಕ್ಯಾಮೆರಾ ಆಪ್ ತೆರೆಯಿರಿ",
    photoRejected: "ಫೋಟೋ ಉಳಿಸಲಾಗಲಿಲ್ಲ, ತೆಗೆದಿದ್ದೇನೆ. ಫೋಟೋ ಇಲ್ಲದೆ ಸಲ್ಲಿಸಲೇ?",
    moreDetails: "ಹೆಚ್ಚಿನ ವಿವರ",
    reportDescription: "ದೂರಿನ ವಿವರಣೆ",
    viewDetails: "ವಿವರ ನೋಡಿ",
    resTitle: "ಸಮಸ್ಯೆ ಪರಿಹಾರವಾಗಿದೆ",
    resolvedOn: "ಪರಿಹಾರ ದಿನಾಂಕ",
    timeTaken: "ತೆಗೆದುಕೊಂಡ ಸಮಯ",
    serviceTarget: "ಗುರಿ ಸಮಯ",
    resFixedBy: "ಸರಿಪಡಿಸಿದವರು",
    resContact: "ತಂತ್ರಜ್ಞರ ಸಂಪರ್ಕ",
    resTeam: "ತಂಡ",
    resOffice: "ಜವಾಬ್ದಾರಿ ಕಚೇರಿ",
    resHelpline: "ಸಹಾಯವಾಣಿ",
    resVerifiedBy: "ಪರಿಶೀಲಿಸಿದವರು",
    resWorkDone: "ಮಾಡಿದ ಕೆಲಸ",
    resBefore: "ವರದಿ ಮಾಡಿದಾಗ",
    resAfter: "ದುರಸ್ತಿ ನಂತರ",
    resSampleNote: "ಪ್ರದರ್ಶನಕ್ಕಾಗಿ ಮಾದರಿ ಮಾಹಿತಿ. ಹೆಸರುಗಳು ಮತ್ತು ಫೋನ್ ಸಂಖ್ಯೆ ಕಾಲ್ಪನಿಕ.",
    resDays: (n) => `${n} ${n === 1 ? "ದಿನ" : "ದಿನಗಳು"}`,
    resHours: (n) => `${n} ಗಂಟೆ`,
    yesNo: "ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
    tapButton: "ಸಲ್ಲಿಸಲು ಹಸಿರು ಬಟನ್ ಒತ್ತಿ.",
    restart: "ಸರಿ, ಮತ್ತೆ ಶುರು ಮಾಡೋಣ. ಏನು ಸಮಸ್ಯೆ?",
    cancelled: "ಸರಿ, ರದ್ದುಗೊಳಿಸಿದೆ. ಮತ್ತೆ ಶುರು ಮಾಡಲು ಮೈಕ್ ಒತ್ತಿ.",
    gpsOk: "ನಿಮ್ಮ ಸ್ಥಳ ಸಿಕ್ಕಿತು.",
    gpsFail: "ಸ್ಥಳ ಸಿಗಲಿಲ್ಲ. ಹತ್ತಿರದ ಗುರುತು ಹೇಳಿ.",
    noMic: "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಇಲ್ಲ. Chrome ಬಳಸಿ ಅಥವಾ ಡೆಮೊ ಮೋಡ್ ಒತ್ತಿ.",
    submitted: "ಆಯಿತು. ನಿಮ್ಮ ದೂರು ನೋಂದಾಯಿಸಲಾಗಿದೆ. ಸಂಖ್ಯೆ ಪರದೆಯಲ್ಲಿದೆ.",
    submitFail: "ಕ್ಷಮಿಸಿ, ಸಲ್ಲಿಸಲಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಶುರು ಮಾಡಿ.",
    urgency: { low: "ಕಡಿಮೆ", medium: "ಮಧ್ಯಮ", high: "ಹೆಚ್ಚು" },
    prioLabel: "ಆದ್ಯತೆ",
    prioLevels: { critical: "ಅತಿ ತುರ್ತು", high: "ಹೆಚ್ಚು", medium: "ಮಧ್ಯಮ", low: "ಕಡಿಮೆ", closed: "ಮುಕ್ತಾಯ" },
    heard: "ನೀವು ಹೇಳಿದ್ದು:",
    cardTitle: "ದೂರು ಕಾರ್ಡ್",
    said: "ನೀವು ಹೇಳಿದ್ದು",
    changeCategory: "ಸಮಸ್ಯೆ ಬದಲಿಸಿ",
    changeLocation: "ಸ್ಥಳ ಬದಲಿಸಿ",
    typeLink: "ಮಾತನಾಡಲಾಗುತ್ತಿಲ್ಲವೇ? ಟೈಪ್ ಮಾಡಿ ಸರಿಪಡಿಸಿ",
    typeApply: "ಸರಿಪಡಿಸಿ",
    askCategory: "ಸರಿಯಾದ ಸಮಸ್ಯೆ ಏನು?",
    askLocation: "ಸರಿಯಾದ ಸ್ಥಳ ಯಾವುದು?",
    demo: "ಡೆಮೊ ಮೋಡ್",
    tagline: "ಮಾತನಾಡಿ. ದೂರು ನೀಡಿ. ಪರಿಹರಿಸಿ.",
    lblProblem: "ಸಮಸ್ಯೆ",
    lblUrgency: "ತುರ್ತು",
    lblLocation: "ಸ್ಥಳ",
    lblGoesTo: "ಇವರಿಗೆ ಹೋಗುತ್ತದೆ",
    wardWord: "ವಾರ್ಡ್",
    registered: "ದೂರು ನೋಂದಾಯಿಸಲಾಗಿದೆ",
    keepAsIs: "ಹಾಗೆಯೇ ಇರಲಿ",
    editProblem: "ಸಮಸ್ಯೆ",
    editLocation: "ಸ್ಥಳ / ಗುರುತು",
    gpsPlace: "GPS ಸ್ಥಳ",
    categories: { water_leak: "ನೀರಿನ ಸೋರಿಕೆ", pothole: "ರಸ್ತೆ ಗುಂಡಿ", garbage: "ಕಸದ ಸಮಸ್ಯೆ", sewage: "ಚರಂಡಿ ಸಮಸ್ಯೆ", streetlight: "ಬೀದಿ ದೀಪ", power_outage: "ವಿದ್ಯುತ್ ಕಡಿತ", drainage: "ಚರಂಡಿ", traffic_signal: "ಸಿಗ್ನಲ್" },
    statuses: { REGISTERED: "ನೋಂದಾಯಿಸಲಾಗಿದೆ", ACKNOWLEDGED: "ಸ್ವೀಕರಿಸಲಾಗಿದೆ", IN_PROGRESS: "ಪ್ರಗತಿಯಲ್ಲಿದೆ", RESOLVED: "ಪರಿಹರಿಸಲಾಗಿದೆ" },
    pageHeading: "ನಿಮ್ಮ ಹತ್ತಿರ ಏನು ಸಮಸ್ಯೆ?",
    howTitle: "ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ",
    howSteps: [["ಹೇಳಿ", " ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ"], ["ನಾವು ಅರ್ಥಮಾಡಿಕೊಳ್ಳುತ್ತೇವೆ", " ವಿಭಾಗ ಮತ್ತು ಸ್ಥಳ ಗುರುತಿಸುತ್ತೇವೆ"], ["ಕಳುಹಿಸಲಾಗುತ್ತದೆ", " ಸರಿಯಾದ ನಾಗರಿಕ ಇಲಾಖೆಗೆ"]],
    commonTitle: "ಸಾಮಾನ್ಯ ಸಮಸ್ಯೆಗಳು",
    tiles: {
      roads: { label: "ರಸ್ತೆ", say: "ರಸ್ತೆಯಲ್ಲಿ ಗುಂಡಿ ಇದೆ" },
      garbage: { label: "ಕಸ", say: "ಕಸ ತೆಗೆದಿಲ್ಲ" },
      water: { label: "ನೀರು", say: "ನೀರು ಸೋರುತ್ತಿದೆ" },
      lights: { label: "ದೀಪ", say: "ಬೀದಿ ದೀಪ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ" },
      drains: { label: "ಚರಂಡಿ", say: "ಚರಂಡಿ ತುಂಬಿ ಹರಿಯುತ್ತಿದೆ" },
    },
    footer: "ಬೆಂಗಳೂರಿಗಾಗಿ ತಯಾರಿಸಲಾಗಿದೆ",
    reportFirst: "ನಿಮ್ಮ ಮೊದಲ ದೂರು ನೀಡಿ",
    close: "ಮುಚ್ಚಿ",
    noVoice: "ಈ ಭಾಷೆಯ ಧ್ವನಿ ಇಲ್ಲ, ಪಠ್ಯ ಮಾತ್ರ ತೋರಿಸಲಾಗುತ್ತಿದೆ.",
    sample: "ಮಾದರಿ ಮಾಹಿತಿ",
    timelineTitle: "ಪ್ರಗತಿ",
    reminderSent: "ಇಲಾಖೆಗೆ ಜ್ಞಾಪನೆ ಕಳುಹಿಸಲಾಗಿದೆ",
    similar: (n) => `ಹತ್ತಿರದಲ್ಲಿ ಇನ್ನೂ ${n} ಜನ ಇದನ್ನು ವರದಿ ಮಾಡಿದ್ದಾರೆ`,
    verify: (c) => `ಇದು ${c} ಎಂದು ಅನಿಸುತ್ತದೆ. ಸರಿಯೇ?`,
    yesOnly: "ಹೌದು",
    sourceAi: "AI ಮೂಲಕ ಅರ್ಥಮಾಡಿಕೊಂಡದ್ದು",
    sourceRules: "ಮೂಲ ಹೊಂದಾಣಿಕೆ",
    micProcessing: "ಪರಿಶೀಲಿಸುತ್ತಿದ್ದೇನೆ…",
    tabHome: "ಮುಖ್ಯ",
    tabHistory: "ಇತಿಹಾಸ",
    historyTitle: "ಹಿಂದಿನ ದೂರುಗಳು",
    refresh: "ರಿಫ್ರೆಶ್",
    noHistory: "ಇನ್ನೂ ದೂರುಗಳಿಲ್ಲ. ಮುಖ್ಯ ಪುಟದಲ್ಲಿ ಮಾತನಾಡಿ.",
    // --- redesign copy ---
    pageEyebrow: "ಬೆಂಗಳೂರು / ನಾಗರಿಕ ದೂರು",
    heroEyebrow: "ಧ್ವನಿಯಲ್ಲಿ ದೂರು ನೀಡಿ",
    heroTitle: "ಏನಾಯಿತು ಎಂದು ಹೇಳಿ.",
    heroExample: "ಹೀಗೆ ಹೇಳಿ: “ಜಯನಗರ ಬಸ್ ನಿಲ್ದಾಣದ ಹತ್ತಿರ ನೀರು ಸೋರುತ್ತಿದೆ.”",
    tapSpeak: "ಮಾತನಾಡಲು ಒತ್ತಿ",
    howFoot: "ಈಗಾಗಲೇ ದೂರು ನೀಡಿದ್ದೀರಾ?",
    howReports: "ನನ್ನ ದೂರುಗಳು",
    vpStep: "ಹೊಸ ದೂರು / ಹಂತ 01 / 03",
    vpTitle: "ಕೇಳುತ್ತಿದ್ದೇನೆ…",
    vpSub: "ಏನಾಯಿತು, ಎಲ್ಲಿ ಎಂದು ಹೇಳಿ.",
    vpState: "ಕೇಳುತ್ತಿದೆ",
    vpStateDemo: "ಡೆಮೊ ಆಡಿಯೋ",
    vpStateLive: "ನೇರ ಮೈಕ್",
    vpSpeaking: "ಮಾತನಾಡುತ್ತಿದೆ",
    vpThinking: "ಅರ್ಥಮಾಡಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ…",
    vpPaused: "ನಿಲ್ಲಿಸಲಾಗಿದೆ",
    popupClose: "ಮುಚ್ಚಿ",
    pageHeading: "ನಿಮ್ಮ ಹತ್ತಿರ ಏನು ಸರಿಪಡಿಸಬೇಕು?",
    subtitle: "ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ದೂರು ನೀಡಿ.",
    howTitle: "ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ",
    howSteps: [["ಸಮಸ್ಯೆ ಹೇಳಿ", " ಏನಾಯಿತು ಎಂದು ಮಾತನಾಡಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ."], ["ವಿವರ ಪರಿಶೀಲಿಸಿ", " ಸಮಸ್ಯೆ ಮತ್ತು ಸ್ಥಳವನ್ನು ದೃಢಪಡಿಸಿ."], ["ಸಲ್ಲಿಸಿ, ಟ್ರ್ಯಾಕ್ ಮಾಡಿ", " ಅಪ್‌ಡೇಟ್ ನೋಡಲು ಸಂಖ್ಯೆ ಪಡೆಯಿರಿ."]],
    commonTitle: "ಸಾಮಾನ್ಯ ಸಮಸ್ಯೆಯಿಂದ ಪ್ರಾರಂಭಿಸಿ",
    footer: "ನಮ್ಮ ಧ್ವನಿ / ಬೆಂಗಳೂರು ನಾಗರಿಕ ದೂರು",
    tagline: "ಬೆಂಗಳೂರು ನಾಗರಿಕ ದೂರು",
    tabHome: "ದೂರು ನೀಡಿ",
    tabHistory: "ನನ್ನ ದೂರುಗಳು",
    micIdle: "ಮಾತನಾಡಲು ಒತ್ತಿ",
    historyTitle: "ನನ್ನ ದೂರುಗಳು",
    searchPlaceholder: "ಸಂಖ್ಯೆ, ಸಮಸ್ಯೆ ಅಥವಾ ಸ್ಥಳ ಹುಡುಕಿ…",
    noHistory: "ಇನ್ನೂ ದೂರುಗಳಿಲ್ಲ. ದೂರು ನೀಡಿದರೆ ಇಲ್ಲಿ ಕಾಣುತ್ತದೆ.",
    latestUpdate: "ಇತ್ತೀಚಿನ ಅಪ್‌ಡೇಟ್",
    lblDept: "ಜವಾಬ್ದಾರಿ ಇಲಾಖೆ",
    reportFirst: "ದೂರು ನೀಡಿ",
    statusHelp: {"REGISTERED": "ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ · ಇಲಾಖೆಯ ಒಪ್ಪಿಗೆಗೆ ಕಾಯುತ್ತಿದೆ", "ACKNOWLEDGED": "ಇಲಾಖೆ ನಿಮ್ಮ ದೂರನ್ನು ನೋಡಿದೆ", "IN_PROGRESS": "ಕೆಲಸ ನಡೆಯುತ್ತಿದೆ", "RESOLVED": "ಇಲಾಖೆ ಇದನ್ನು ಪರಿಹರಿಸಿದೆ"},
    close: "ನನ್ನ ದೂರುಗಳಿಗೆ ಹಿಂತಿರುಗಿ",
  },
  hi: {
    subtitle: "अपनी समस्या कन्नड़, हिंदी या अंग्रेज़ी में बोलिए",
    micIdle: "बोलने के लिए दबाएं",
    micListening: "सुन रहा हूँ…",
    gps: "मेरी लोकेशन",
    reset: "फिर से शुरू",
    yes: "हाँ, जमा करें",
    no: "नहीं",
    greet: "नमस्ते! अपनी समस्या बताइए।",
    noisy: "माफ़ कीजिए, ठीक से सुनाई नहीं दिया। फिर से बोलिए।",
    unsupported: "माफ़ कीजिए, यह मैं अभी नहीं संभाल सकता। मैं पानी का रिसाव, सड़क का गड्ढा, कचरा, सीवर और स्ट्रीट लाइट की समस्याओं में मदद कर सकता हूँ।",
    retry: "माफ़ कीजिए, समझ नहीं आया। फिर कोशिश कीजिए।",
    giveUp: "सुनने में दिक्कत हो रही है। डेमो मोड आज़माइए।",
    tooMany: "पूरी जानकारी नहीं मिली। फिर से शुरू कीजिए।",
    locationRetry: "मुझे आपकी लोकेशन समझ नहीं आई। क्या आप दोबारा बोल सकते हैं?",
    locationGiveUp: "लोकेशन अब भी नहीं मिली। कृपया 'मेरी लोकेशन' दबाइए।",
    photoAsk: "क्या आप तस्वीर जोड़ना चाहते हैं?",
    photoAttached: "तस्वीर जोड़ दी गई।",
    photoLabel: "तस्वीर",
    photoTake: "फोटो लें",
    photoSkip: "छोड़ें",
    camTitle: "समस्या की फोटो लें",
    camHintLive: "कैमरा समस्या की ओर करें और 'फोटो लो' बोलिए, या बटन दबाइए।",
    camHintPreview: "यह फोटो रखने के लिए 'हाँ' बोलिए, दोबारा लेने के लिए 'दोबारा' बोलिए।",
    camDenied: "कैमरा नहीं खुल सका। 'कैमरा ऐप खोलें' दबाइए, या 'छोड़ें'।",
    camTake: "फोटो लें",
    camUse: "यह फोटो रखें",
    camRetake: "दोबारा लें",
    camSkip: "छोड़ें",
    camApp: "कैमरा ऐप खोलें",
    photoRejected: "फोटो सेव नहीं हो सकी, इसलिए हटा दी। बिना फोटो के जमा करूँ?",
    moreDetails: "और विवरण",
    reportDescription: "शिकायत का विवरण",
    viewDetails: "विवरण देखें",
    resTitle: "समस्या ठीक हो गई",
    resolvedOn: "ठीक होने की तारीख",
    timeTaken: "लगा समय",
    serviceTarget: "लक्ष्य समय",
    resFixedBy: "ठीक करने वाले",
    resContact: "तकनीशियन का संपर्क",
    resTeam: "टीम",
    resOffice: "ज़िम्मेदार कार्यालय",
    resHelpline: "हेल्पलाइन",
    resVerifiedBy: "जाँच करने वाले",
    resWorkDone: "किया गया काम",
    resBefore: "शिकायत के समय",
    resAfter: "मरम्मत के बाद",
    resSampleNote: "प्रदर्शन के लिए नमूना डेटा। नाम और फ़ोन नंबर काल्पनिक हैं।",
    resDays: (n) => `${n} ${n === 1 ? "दिन" : "दिन"}`,
    resHours: (n) => `${n} घंटे`,
    yesNo: "कृपया हाँ या नहीं बोलिए।",
    tapButton: "जमा करने के लिए हरा बटन दबाइए।",
    restart: "ठीक है, फिर से शुरू करते हैं। क्या समस्या है?",
    cancelled: "ठीक है, रद्द कर दिया। फिर से शुरू करने के लिए माइक दबाइए।",
    gpsOk: "आपकी लोकेशन मिल गई।",
    gpsFail: "लोकेशन नहीं मिली। कोई लैंडमार्क बताइए।",
    noMic: "इस ब्राउज़र में आवाज़ नहीं चलती। Chrome इस्तेमाल करें या डेमो मोड दबाएं।",
    submitted: "हो गया। आपकी शिकायत दर्ज हो गई। नंबर स्क्रीन पर है।",
    submitFail: "माफ़ कीजिए, जमा नहीं हो सका। फिर से शुरू कीजिए।",
    urgency: { low: "कम", medium: "मध्यम", high: "ज़्यादा" },
    prioLabel: "प्राथमिकता",
    prioLevels: { critical: "अत्यावश्यक", high: "ऊँची", medium: "मध्यम", low: "कम", closed: "बंद" },
    heard: "आपने कहा:",
    cardTitle: "शिकायत कार्ड",
    said: "आपने कहा",
    changeCategory: "समस्या बदलें",
    changeLocation: "जगह बदलें",
    typeLink: "बोल नहीं सकते? टाइप करके सुधारें",
    typeApply: "सुधार लागू करें",
    askCategory: "सही समस्या क्या है?",
    askLocation: "सही जगह कौन-सी है?",
    demo: "डेमो मोड",
    tagline: "बोलिए. शिकायत कीजिए. समाधान पाइए.",
    lblProblem: "समस्या",
    lblUrgency: "गंभीरता",
    lblLocation: "जगह",
    lblGoesTo: "इन्हें जाएगी",
    wardWord: "वार्ड",
    registered: "शिकायत दर्ज हो गई",
    keepAsIs: "जैसा है वैसा रहने दें",
    editProblem: "समस्या",
    editLocation: "जगह / लैंडमार्क",
    gpsPlace: "GPS लोकेशन",
    categories: { water_leak: "पानी का रिसाव", pothole: "सड़क का गड्ढा", garbage: "कचरे की समस्या", sewage: "सीवर की समस्या", streetlight: "स्ट्रीट लाइट", power_outage: "बिजली कटौती", drainage: "नाली", traffic_signal: "सिग्नल" },
    statuses: { REGISTERED: "दर्ज", ACKNOWLEDGED: "स्वीकार किया", IN_PROGRESS: "प्रगति में", RESOLVED: "हल हुआ" },
    pageHeading: "आपके पास क्या समस्या है?",
    howTitle: "यह कैसे काम करता है",
    howSteps: [["बोलिए", " अपनी समस्या कन्नड़, हिंदी या अंग्रेज़ी में"], ["हम समझते हैं", " और श्रेणी व जगह चुनते हैं"], ["भेजी जाती है", " सही नागरिक विभाग को"]],
    commonTitle: "आम समस्याएँ",
    tiles: {
      roads: { label: "सड़क", say: "सड़क पर गड्ढा है" },
      garbage: { label: "कचरा", say: "कचरा नहीं उठा" },
      water: { label: "पानी", say: "पानी लीक हो रहा है" },
      lights: { label: "बत्ती", say: "स्ट्रीट लाइट खराब है" },
      drains: { label: "नाली", say: "नाली भर गई है" },
    },
    footer: "बेंगलुरु के लिए बनाया गया",
    reportFirst: "अपनी पहली शिकायत दर्ज करें",
    close: "बंद करें",
    noVoice: "इस भाषा की आवाज़ उपलब्ध नहीं, सिर्फ़ टेक्स्ट दिख रहा है।",
    sample: "नमूना डेटा",
    timelineTitle: "प्रगति",
    reminderSent: "विभाग को रिमाइंडर भेजा गया",
    similar: (n) => `पास में ${n} और लोगों ने इसकी शिकायत की है`,
    verify: (c) => `मुझे लगता है यह ${c} है। क्या यह सही है?`,
    yesOnly: "हाँ",
    sourceAi: "AI से समझा गया",
    sourceRules: "बेसिक मिलान",
    micProcessing: "समझ रहा हूँ…",
    tabHome: "होम",
    tabHistory: "इतिहास",
    historyTitle: "पिछली शिकायतें",
    refresh: "रिफ्रेश",
    noHistory: "अभी कोई शिकायत नहीं। होम टैब पर बोलकर दर्ज करें।",
    // --- redesign copy ---
    pageEyebrow: "बेंगलुरु / नागरिक शिकायत",
    heroEyebrow: "आवाज़ से शिकायत करें",
    heroTitle: "बताइए क्या हुआ।",
    heroExample: "ऐसे बोलिए: “जयनगर बस स्टैंड के पास पानी लीक हो रहा है।”",
    tapSpeak: "बोलने के लिए दबाएं",
    howFoot: "पहले ही शिकायत कर चुके हैं?",
    howReports: "मेरी शिकायतें",
    vpStep: "नई शिकायत / चरण 01 / 03",
    vpTitle: "सुन रहा हूँ…",
    vpSub: "बताइए क्या हुआ और कहाँ।",
    vpState: "सुन रहा है",
    vpStateDemo: "डेमो ऑडियो",
    vpStateLive: "लाइव माइक",
    vpSpeaking: "बोल रहा है",
    vpThinking: "समझ रहा हूँ…",
    vpPaused: "रुका हुआ",
    popupClose: "बंद करें",
    pageHeading: "आपके पास क्या ठीक होना चाहिए?",
    subtitle: "कन्नड़, हिन्दी या अंग्रेज़ी में शिकायत करें।",
    howTitle: "यह कैसे काम करता है",
    howSteps: [["समस्या बताइए", " बोलकर या टाइप करके बताइए क्या हुआ।"], ["विवरण जाँचिए", " समस्या और जगह की पुष्टि कीजिए।"], ["जमा करें और ट्रैक करें", " अपडेट देखने के लिए संदर्भ नंबर पाइए।"]],
    commonTitle: "आम समस्या से शुरू करें",
    footer: "नम्मा वॉइस / बेंगलुरु नागरिक शिकायत",
    tagline: "बेंगलुरु नागरिक शिकायत",
    tabHome: "शिकायत करें",
    tabHistory: "मेरी शिकायतें",
    micIdle: "बोलने के लिए दबाएं",
    historyTitle: "मेरी शिकायतें",
    searchPlaceholder: "आईडी, समस्या या जगह खोजें…",
    noHistory: "अभी कोई शिकायत नहीं। शिकायत करने पर यहाँ दिखेगी।",
    latestUpdate: "ताज़ा अपडेट",
    lblDept: "ज़िम्मेदार विभाग",
    reportFirst: "शिकायत करें",
    statusHelp: {"REGISTERED": "शिकायत मिल गई · विभाग की स्वीकृति का इंतज़ार", "ACKNOWLEDGED": "विभाग ने आपकी शिकायत देख ली है", "IN_PROGRESS": "काम चल रहा है", "RESOLVED": "विभाग ने इसे हल हुआ बताया है"},
    close: "मेरी शिकायतों पर वापस",
  },
};

const state = {
  lang: "kn",
  session: 0,
  phase: "idle",
  draft: null,
  gps: { latitude: null, longitude: null },
  questions: 0,
  locationMisses: 0,
  privacyMisses: 0,
  photo: null,
  photoDecided: false,
  detailsItem: null,
  resolutionItem: null,
  cam: null,
  retries: 0,
  pending: null,
  demoQueue: null,
  recognition: null,
  confirmMisses: 0,
  processing: false,
  historyItems: null,
  selectedRef: null,
  assistantText: "",
  escalationRef: null,
};

// Complaints filed from this browser, newest first. The server has no accounts,
// so this is what makes "my complaint" mean mine.
function myRefs() {
  try {
    const refs = JSON.parse(localStorage.getItem(MY_REFS_KEY) || "[]");
    return Array.isArray(refs) ? refs.filter((r) => typeof r === "string") : [];
  } catch {
    return [];
  }
}

function rememberRef(ref) {
  try {
    const refs = [ref, ...myRefs().filter((r) => r !== ref)].slice(0, MY_REFS_MAX);
    localStorage.setItem(MY_REFS_KEY, JSON.stringify(refs));
  } catch { /* storage unavailable (private mode): status lookup then needs a spoken ID */ }
}

const $ = (id) => document.getElementById(id);
const t = () => T[state.lang];

// ---------- UI helpers ----------

function setAssistant(text) {
  state.assistantText = text || "";
  const line = $("assistant-line");
  line.textContent = state.assistantText;
  line.classList.toggle("hidden", !state.assistantText);
  // No empty box: the bubble only appears once the assistant has something to say.
  $("prompt-bubble")?.classList.toggle("hidden", !state.assistantText);
  $("prompt-bubble")?.classList.toggle("active", !!state.assistantText);
  refreshVoicePopup();
  maybeCloseForReview();
}

function setHeard(text) {
  $("heard-line").textContent = text ? `${t().heard} “${text}”` : "";
  refreshVoicePopup();
}

function setMic(listening) {
  state.listening = listening;
  const label = listening
    ? t().micListening
    : state.processing
      ? t().micProcessing
      : t().micIdle;
  $("mic-label").textContent = label;
  $("btn-mic").setAttribute("aria-pressed", listening ? "true" : "false");
  $("btn-mic").setAttribute("aria-label", label);
  $("mic-wrap").classList.toggle("listening", listening);
  $("mic-wrap").classList.toggle("processing", !listening && state.processing);
  $("wave").classList.toggle("hidden", !listening);
  refreshVoicePopup();
}

function setProcessing(on) {
  state.processing = on;
  setMic(!!state.listening);
}

const TILE_ICONS = {
  roads: '<path d="M8 3 5 21"/><path d="M16 3l3 18"/><path d="M12 5v2"/><path d="M12 11v2"/><path d="M12 17v2"/>',
  garbage: '<path d="M3 6h18"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  water: '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>',
  lights: '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
  drains: '<path d="M2 6c.6.5 1.2 1 2.5 1C7 7 7 5 9.5 5c2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M2 12c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/>',
};

function renderTiles() {
  const box = $("tiles");
  box.replaceChildren();
  Object.keys(TILE_ICONS).forEach((key) => {
    const info = t().tiles[key];
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "tile";
    tile.innerHTML = `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${TILE_ICONS[key]}</svg>`;
    tile.appendChild(el("span", "", info.label));
    tile.addEventListener("click", () => {
      showTab("home");
      state.demoQueue = info.say ? [info.say] : null;
      startConversation();
    });
    box.appendChild(tile);
  });
}

function renderHow() {
  $("how-title").textContent = t().howTitle;
  const list = $("how-steps");
  list.replaceChildren();
  t().howSteps.forEach(([bold, rest]) => {
    const li = document.createElement("li");
    const span = document.createElement("span");
    span.appendChild(el("b", "", bold));
    span.appendChild(document.createTextNode(rest));
    li.appendChild(span);
    list.appendChild(li);
  });
}

function categoryName(cat) {
  return (t().categories && t().categories[cat]) || String(cat || "").replace(/_/g, " ");
}

function applyLanguage(lang) {
  state.lang = lang;
  document.documentElement.lang = lang;
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    const active = btn.dataset.lang === lang;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });
  $("gps-label").textContent = t().gps;
  $("reset-label").textContent = t().reset;
  $("demo-label").textContent = t().demo;
  $("yes-label").textContent = t().yes;
  $("no-label").textContent = t().no;
  $("card-title").textContent = t().cardTitle;
  $("said-label").textContent = t().said;
  setAssistant(state.assistantText);
  $("tab-home-label").textContent = t().tabHome;
  $("tab-history-label").textContent = t().tabHistory;
  $("history-title").textContent = t().historyTitle;
  $("refresh-label").textContent = t().refresh;
  $("change-category-label").textContent = t().changeCategory;
  $("change-location-label").textContent = t().changeLocation;
  $("type-link-label").textContent = t().typeLink;
  $("type-apply-label").textContent = t().typeApply;
  $("tagline").textContent = t().tagline;
  $("page-heading").textContent = t().pageHeading;
  $("page-sub").textContent = t().subtitle;
  $("common-title").textContent = t().commonTitle;
  $("footer-text").textContent = t().footer;
  $("history-empty-text").textContent = t().noHistory;
  $("history-search")?.setAttribute("placeholder", t().searchPlaceholder);
  $("report-first-label").textContent = t().reportFirst;
  renderRedesignCopy();
  renderHow();
  renderTiles();
  $("lbl-problem").textContent = t().lblProblem;
  if (state.detailsItem) renderDetailsPopup(state.detailsItem);
  if (state.resolutionItem) renderResolutionPopup(state.resolutionItem);
  $("lbl-photo").textContent = t().photoLabel;
  $("btn-photo-yes").textContent = t().photoTake;
  $("btn-photo-skip").textContent = t().photoSkip;
  $("camera-title").textContent = t().camTitle;
  $("btn-cam-take").textContent = t().camTake;
  $("btn-cam-use").textContent = t().camUse;
  $("btn-cam-retake").textContent = t().camRetake;
  $("btn-cam-skip").textContent = t().camSkip;
  $("btn-cam-app").textContent = t().camApp;
  if (state.cam) $("camera-hint").textContent = state.cam.stage === "live" ? t().camHintLive : t().camHintPreview;
  $("lbl-urgency").textContent = t().lblUrgency;
  $("lbl-location").textContent = t().lblLocation;
  $("lbl-goesto").textContent = t().lblGoesTo;
  $("receipt-title").textContent = t().registered;
  $("lbl-edit-category").textContent = t().editProblem;
  $("lbl-edit-location").textContent = t().editLocation;
  Array.from($("edit-category").options).forEach((opt) => {
    opt.textContent = opt.value ? categoryName(opt.value) : t().keepAsIs;
  });
  setMic(state.recognition !== null);
  if (state.draft && !$("card").classList.contains("hidden")) renderDraft(state.draft);
  if (state.historyItems) renderHistory();
}

function wardText(dept) {
  return dept && dept.ward_name ? `${t().wardWord} ${dept.ward_no} ${dept.ward_name}` : "";
}

// Just the level ("Low", "High"), without the 0-100 score.
function priorityLevel(p) {
  return p && p.level ? t().prioLevels[p.level] || p.level : "";
}

function priorityText(p) {
  const level = priorityLevel(p);
  return level ? `${t().prioLabel}: ${level}` : "";
}

function renderDraft(draft) {
  $("card").classList.remove("hidden");
  $("field-transcript").textContent = draft.transcript ? `“${draft.transcript}”` : "—";
  $("field-category").textContent = draft.category ? categoryName(draft.category) : "—";
  const loc = draft.location || {};
  const parts = [];
  if (loc.landmark) parts.push(loc.landmark);
  if (loc.area) parts.push(loc.area);
  if (loc.latitude !== null && loc.longitude !== null && loc.latitude !== undefined) {
    parts.push(`GPS (${loc.latitude.toFixed(4)}, ${loc.longitude.toFixed(4)})`);
  }
  $("field-location").textContent = parts.length ? parts.join(" • ") : "—";
  $("field-dept").textContent = draft.department
    ? [`${draft.department.agency_name} — ${draft.department.department}`, wardText(draft.department)]
        .filter(Boolean)
        .join(" • ")
    : "—";
  if ($("field-helpline")) {
    $("field-helpline").textContent = draft.department?.helpline
      ? `Helpline ${draft.department.helpline} • ${draft.department.sla_hours}h SLA`
      : "";
  }
  $("field-severity").textContent = draft.severity
    ? t().urgency[draft.severity] || draft.severity
    : "—";
  if ($("field-priority")) $("field-priority").textContent = priorityText(draft.priority);
  const similar = $("field-similar");
  if (similar) {
    similar.textContent = draft.similar_count > 0 ? t().similar(draft.similar_count) : "";
    similar.classList.toggle("hidden", !(draft.similar_count > 0));
  }
  const reviewing = state.phase === "confirming";
  const asking = state.phase === "verifying";
  $("yes-label").textContent = asking ? t().yesOnly : t().yes;
  $("field-source").textContent = draft.extraction_source === "llm" ? t().sourceAi : t().sourceRules;
  $("field-source").classList.toggle("ai", draft.extraction_source === "llm");
  $("confirm-row").classList.toggle("hidden", !(reviewing || asking));
  $("photo-row").classList.toggle("hidden", state.phase !== "photoAsk");
  $("review-row").classList.toggle("hidden", !reviewing);
  if (!reviewing) $("type-panel").classList.add("hidden");
}

function focusCard(el) {
  try {
    el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch { /* older browsers */ }
}

function resetUi() {
  state.photoDecided = false;
  setPhoto(null);
  $("photo-row").classList.add("hidden");
  $("card").classList.add("hidden");
  $("confirm-row").classList.add("hidden");
  $("review-row").classList.add("hidden");
  $("type-panel").classList.add("hidden");
  $("receipt-box").classList.add("hidden");
  state.escalationRef = null;
  setAssistant("");
  setHeard("");
  $("mic-status").textContent = "";
  setMic(false);
}

// ---------- Speech output ----------

let voicesCache = [];

function loadVoices() {
  if (!("speechSynthesis" in window)) return;
  voicesCache = window.speechSynthesis.getVoices();
}

if ("speechSynthesis" in window) {
  loadVoices();
  window.speechSynthesis.addEventListener("voiceschanged", loadVoices);
}

function voicesReady() {
  if (voicesCache.length || !("speechSynthesis" in window)) return Promise.resolve();
  return new Promise((resolve) => {
    const done = () => {
      loadVoices();
      resolve();
    };
    window.speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500);
  });
}

function findVoice(locale) {
  const norm = (l) => (l || "").replace("_", "-").toLowerCase();
  const want = locale.toLowerCase();
  const base = want.split("-")[0];
  return (
    voicesCache.find((v) => norm(v.lang) === want) ||
    voicesCache.find((v) => norm(v.lang).split("-")[0] === base) ||
    null
  );
}

function speak(text) {
  return new Promise(async (resolve) => {
    if (!text || !("speechSynthesis" in window)) {
      resolve();
      return;
    }
    await voicesReady();
    const locale = LOCALE[state.lang];
    const voice = findVoice(locale);

    if (!voice) {
      $("mic-status").textContent = t().noVoice;
      setTimeout(resolve, Math.min(2500, 600 + text.length * 25));
      return;
    }

    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.voice = voice;
    utter.lang = voice.lang;
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(finish, Math.max(4000, text.length * 110));
    utter.onend = finish;
    utter.onerror = finish;
    window.speechSynthesis.speak(utter);
  });
}

function say(text) {
  setAssistant(text);
  return speak(text);
}

// ---------- Speech input ----------

function delay(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function listen() {
  if (state.demoQueue && state.demoQueue.length) {
    setMic(true);
    return delay(1200).then(() => {
      setMic(false);
      return state.demoQueue.shift();
    });
  }

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    $("mic-status").textContent = t().noMic;
    return Promise.resolve(null);
  }

  return new Promise((resolve) => {
    const rec = new SpeechRecognition();
    rec.lang = LOCALE[state.lang];
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    let settled = false;
    const settle = (value) => {
      if (settled) return;
      settled = true;
      if (state.recognition === rec) state.recognition = null;
      setMic(false);
      resolve(value);
    };
    rec.onresult = (e) => settle(e.results[0][0].transcript);
    rec.onerror = () => settle(null);
    rec.onend = () => settle(null);
    state.recognition = rec;
    setMic(true);
    try {
      rec.start();
    } catch {
      settle(null);
    }
  });
}

// Off-script commands that work at any point of filing: "cancel" and "start over".
// Matched on the whole short utterance only, so "near the bus stop" is never a command.
const CANCEL_WORDS = new Set([
  "cancel", "quit", "nevermind", "रद्द", "छोड़ो", "ರದ್ದು", "ಬಿಡಿ",
]);
const CANCEL_PHRASES = ["never mind", "forget it", "रहने दो", "ಬೇಡ ಬಿಡಿ"];
const RESTART_PHRASES = [
  "start over", "start again", "restart", "from the beginning",
  "shuru se", "phir se shuru", "फिर से शुरू", "शुरू से", "matte shuru", "ಮತ್ತೆ ಶುರು", "ಮೊದಲಿನಿಂದ",
];

function parseCommand(text) {
  const lowered = text.toLowerCase();
  const words = lowered.split(/[^\p{L}\p{M}]+/u).filter(Boolean);
  if (words.length > 5) return null;
  if (RESTART_PHRASES.some((p) => lowered.includes(p))) return "restart";
  if (words.some((w) => CANCEL_WORDS.has(w)) || CANCEL_PHRASES.some((p) => lowered.includes(p))) return "cancel";
  return null;
}

// Returns "cancel", "restart" or null. Cancel ends the session; restart begins a fresh draft.
async function handleCommand(text, session) {
  const command = parseCommand(text);
  if (!command || session !== state.session) return null;
  if (command === "cancel") {
    stopConversation();
    resetUi();
    state.phase = "idle";
    state.draft = null;
    await say(t().cancelled);
    return "cancel";
  }
  beginFresh();
  await say(t().restart);
  return "restart";
}

function parseYesNo(text) {
  const words = text.toLowerCase().split(/[^\p{L}\p{M}]+/u).filter(Boolean);
  const yes = words.some((w) => YES_WORDS.has(w));
  const no = words.some((w) => NO_WORDS.has(w));
  if (yes && !no) return "yes";
  if (no && !yes) return "no";
  return "unclear";
}

// ---------- Reverse geocode & backend ----------

async function reverseGeocodePlace(lat, lon) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 2500);
  try {
    const url =
      `https://nominatim.openstreetmap.org/reverse?format=jsonv2` +
      `&lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&zoom=17&addressdetails=1`;
    const res = await fetch(url, {
      signal: controller.signal,
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return null;
    const data = await res.json();
    const addr = data.address || {};
    const locality =
      addr.neighbourhood ||
      addr.suburb ||
      addr.quarter ||
      addr.road ||
      addr.city_district ||
      addr.city ||
      "";
    const area =
      addr.suburb && addr.city && addr.suburb !== addr.city
        ? `${addr.suburb}, ${addr.city}`
        : addr.city || addr.state_district || "";
    const label =
      locality ||
      (typeof data.display_name === "string"
        ? data.display_name.split(",").slice(0, 2).join(",").trim()
        : "");
    return { landmark: label || null, area: area || null };
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

async function analyze(transcript, answerFor, extra = {}) {
  setProcessing(true);
  try {
    return await analyzeRequest(transcript, answerFor, extra);
  } finally {
    setProcessing(false);
  }
}

async function analyzeRequest(transcript, answerFor, extra) {
  const res = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      transcript,
      language: state.lang,
      existing_draft: state.draft,
      latitude: state.gps.latitude,
      longitude: state.gps.longitude,
      answer_for: answerFor || null,
      ...extra,
    }),
  });
  if (!res.ok) throw new Error("analyze failed");
  return res.json();
}

// "What happened to my complaint?" -> speak the status. Only asked before a draft is under way.
// Returns false (not a status question), "listen" (a yes/no reminder offer is waiting),
// or "done" (nothing more to ask, so the mic should stop).
async function answerStatusQuery(text) {
  if (state.draft || state.questions > 0) return false;
  try {
    const res = await fetch("/api/status/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript: text, language: state.lang, reference_ids: myRefs() }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    if (!data.is_status_query) return false;
    state.escalationRef = data.escalation_offer ? data.reference_id : null;
    if (data.is_list && data.found) showTab("history");
    await say(data.spoken);
    return data.escalation_offer ? "listen" : "done";
  } catch {
    return false;
  }
}

// The user was offered a reminder to the department; their next yes/no decides it.
// Nothing is sent without an explicit yes.
async function answerEscalation(text) {
  const ref = state.escalationRef;
  if (!ref) return false;
  const answer = parseYesNo(text);
  if (answer === "unclear") {
    state.escalationRef = null;
    return false;
  }
  state.escalationRef = null;
  try {
    const res = await fetch(`/api/complaints/${encodeURIComponent(ref)}/escalate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: state.lang, approved: answer === "yes" }),
    });
    if (!res.ok) throw new Error("escalate failed");
    const data = await res.json();
    await say(data.spoken);
  } catch {
    await say(t().retry);
  }
  return "done";
}

async function submitComplaint() {
  const draft = state.draft;
  if (!draft || !draft.is_complete) return;
  stopConversation();
  state.phase = "idle";
  try {
    const res = await fetch("/api/complaints/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ draft, photo: state.photo }),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => null))?.detail;
      if (res.status === 400 && detail?.field === "photo") {
        // The server refused the picture: drop it and offer to file without it.
        setPhoto(null);
        state.phase = "confirming";
        renderDraft(draft);
        const session = state.session;
        await say(t().photoRejected);
        if (session === state.session) runLoop(session);
        return;
      }
      throw new Error("confirm failed");
    }
    const confirmed = await res.json();
    $("confirm-row").classList.add("hidden");
    $("review-row").classList.add("hidden");
    $("receipt-ref").textContent = confirmed.reference_id;
    $("receipt-msg").textContent = confirmed.confirmation_message;
    $("receipt-box").classList.remove("hidden");
    focusCard($("receipt-box"));
    rememberRef(confirmed.reference_id);
    loadRecentComplaints();
    state.draft = null;
    setPhoto(null);
    state.photoDecided = false;
    await say(t().submitted);
  } catch {
    await say(t().submitFail);
  }
}

// ---------- Photo ----------

const MAX_PHOTO_SIDE = 1024;
const MAX_PHOTO_CHARS = 1900000; // server limit is about 2,000,000 characters of base64
const TAKE_PHOTO_WORDS = [
  "take photo", "take a photo", "take picture", "take a picture", "capture", "click", "snap",
  "cheese", "photo le", "photo tegi", "फोटो लो", "फोटो ले", "फोटो खींच", "खींचो",
  "ಫೋಟೋ ತೆಗೆ", "ಫೋಟೋ", "ಕ್ಲಿಕ್",
];
const RETAKE_WORDS = ["retake", "again", "another", "fir se", "phir se", "matte", "दोबारा", "फिर से", "ಮತ್ತೆ"];
const SKIP_WORDS = ["skip", "cancel", "no photo", "not now", "छोड़", "ಬೇಡ"];

// Re-encoding through a canvas shrinks the picture and drops EXIF data (such as GPS tags).
function toJpegDataUrl(source, width, height) {
  const scale = Math.min(1, MAX_PHOTO_SIDE / Math.max(width, height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  let quality = 0.8;
  let url = canvas.toDataURL("image/jpeg", quality);
  while (url.length > MAX_PHOTO_CHARS && quality > 0.4) {
    quality -= 0.1;
    url = canvas.toDataURL("image/jpeg", quality);
  }
  return url;
}

function fileToJpegDataUrl(file) {
  return new Promise((resolve) => {
    const objectUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(objectUrl);
      resolve(toJpegDataUrl(img, img.naturalWidth, img.naturalHeight));
    };
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      resolve(null);
    };
    img.src = objectUrl;
  });
}

function setPhoto(url) {
  state.photo = url || null;
  const box = $("photo-box");
  const img = $("card-photo");
  if (state.photo) {
    img.src = state.photo;
    box.classList.remove("hidden");
  } else {
    img.removeAttribute("src");
    box.classList.add("hidden");
  }
}

// Opens the camera screen. Resolves with a JPEG data URL, or null if the user skipped.
// Voice ("take photo", "yes", "retake", "skip") and the buttons both work.
function openCamera(session) {
  return new Promise((resolve) => {
    const overlay = $("camera-overlay");
    const video = $("camera-video");
    const shotImg = $("camera-shot");
    const cam = { stage: "live", shot: null, stream: null, done: false, announce: null };
    state.cam = cam;

    const stopStream = () => {
      if (cam.stream) cam.stream.getTracks().forEach((track) => track.stop());
      cam.stream = null;
      video.srcObject = null;
    };
    const interruptListening = () => {
      try { state.recognition?.abort(); } catch { /* ignore */ }
    };
    const setStage = (stage) => {
      cam.stage = stage;
      const live = stage === "live";
      video.classList.toggle("hidden", !live || !cam.stream);
      shotImg.classList.toggle("hidden", live);
      $("cam-live-row").classList.toggle("hidden", !live);
      $("cam-preview-row").classList.toggle("hidden", live);
      $("btn-cam-app").classList.toggle("hidden", !live || !!cam.stream);
      $("camera-hint").textContent = live ? t().camHintLive : t().camHintPreview;
    };
    const showShot = (url) => {
      cam.shot = url;
      shotImg.src = url;
      setStage("preview");
      cam.announce = t().camHintPreview;
      interruptListening();
    };

    cam.finish = (photo) => {
      if (cam.done) return;
      cam.done = true;
      stopStream();
      overlay.classList.add("hidden");
      if (state.cam === cam) state.cam = null;
      interruptListening();
      resolve(photo);
    };
    cam.take = () => {
      if (cam.done || cam.stage !== "live") return;
      if (!cam.stream || !video.videoWidth) {
        cam.announce = t().camDenied;
        interruptListening();
        return;
      }
      showShot(toJpegDataUrl(video, video.videoWidth, video.videoHeight));
    };
    cam.use = () => cam.finish(cam.shot);
    cam.retake = () => {
      if (cam.done) return;
      cam.shot = null;
      setStage("live");
      cam.announce = t().camHintLive;
      interruptListening();
    };
    cam.fromFile = async (file) => {
      const url = await fileToJpegDataUrl(file);
      if (url && !cam.done) showShot(url);
    };

    overlay.classList.remove("hidden");
    setStage("live");

    (async () => {
      try {
        cam.stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        });
        if (cam.done) { stopStream(); return; }
        video.srcObject = cam.stream;
        await video.play();
      } catch {
        cam.stream = null; // no camera, no permission, or not a secure page: use the fallback button
      }
      if (cam.done) return;
      setStage("live");
      await say(cam.stream ? t().camHintLive : t().camDenied);

      while (!cam.done) {
        if (session !== state.session) { cam.finish(null); return; }
        const text = await listen();
        if (cam.done) return;
        if (session !== state.session) { cam.finish(null); return; }
        if (cam.announce) {
          const line = cam.announce;
          cam.announce = null;
          await say(line);
          if (text === null) continue;
        }
        if (text === null) { await delay(300); continue; }

        const lowered = text.toLowerCase();
        if (cam.stage === "live") {
          if (TAKE_PHOTO_WORDS.some((w) => lowered.includes(w))) cam.take();
          else if (SKIP_WORDS.some((w) => lowered.includes(w)) || parseYesNo(text) === "no") { cam.finish(null); return; }
          else cam.announce = t().camHintLive;
        } else if (RETAKE_WORDS.some((w) => lowered.includes(w))) {
          cam.retake();
        } else {
          const answer = parseYesNo(text);
          if (answer === "yes") { cam.use(); return; }
          if (answer === "no") cam.retake();
          else cam.announce = t().camHintPreview;
        }
      }
    })();
  });
}

// The photo question is answered (yes and photo taken, yes and skipped, or no): move on to the
// read-back and the "submit?" question.
async function afterPhotoStep(session) {
  state.photoDecided = true;
  return respond(state.draft, session);
}

// ---------- Conversation ----------

function stopConversation() {
  state.session += 1;
  if (state.cam) state.cam.finish(null);
  if (state.recognition) {
    try { state.recognition.abort(); } catch { /* ignore */ }
    state.recognition = null;
  }
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  setMic(false);
}

async function respond(draft, session) {
  if (session !== state.session) return "stop";

  // Confirmed private property: say so, end the conversation and go back to the home page.
  if (draft.privacy_check === "private") {
    state.draft = null;
    state.phase = "idle";
    await say(draft.followup_question || t().tooMany);
    if (session !== state.session) return "stop";
    stopConversation();
    closePopup();
    resetUi();
    return "stop";
  }

  if (draft.unsupported) {
    state.draft = null;
    state.retries += 1;
    if (state.retries > MAX_RETRIES) {
      state.phase = "idle";
      await say(t().giveUp);
      return "stop";
    }
    await say(t().unsupported);
    return "continue";
  }

  if (draft.is_noisy) {
    state.draft = null;
    state.retries += 1;
    if (state.retries > MAX_RETRIES) {
      state.phase = "idle";
      await say(t().giveUp);
      return "stop";
    }
    await say(t().noisy);
    return "continue";
  }

  state.draft = draft;
  state.retries = 0;

  if (draft.needs_confirmation && draft.category) {
    state.phase = "verifying";
    state.confirmMisses = 0;
    renderDraft(draft);
    focusCard($("card"));
    await say(t().verify(categoryName(draft.category)));
    return "continue";
  }

  if (draft.is_complete) {
    state.pending = null;
    state.confirmMisses = 0;
    // Demo mode has no camera step: its scripted answers are for the submit question.
    if (!state.photoDecided && !state.demoQueue) {
      state.phase = "photoAsk";
      renderDraft(draft);
      focusCard($("card"));
      await say(t().photoAsk);
      return "continue";
    }
    state.phase = "confirming";
    renderDraft(draft);
    focusCard($("card"));
    await say(draft.spoken_summary || "");
    return "continue";
  }

  state.phase = "collecting";
  renderDraft(draft);
  const next = draft.missing_fields[0] || null;
  // Asked for the location and still do not have it: just ask them to repeat it, a few times,
  // instead of telling them to start over.
  if (next === "location" && state.pending === "location") {
    state.locationMisses += 1;
    if (state.locationMisses > MAX_RETRIES) {
      state.phase = "idle";
      await say(t().locationGiveUp);
      return "stop";
    }
    // When the place was refused (private property, "here"), the server's own explanation fits
    // better than a plain "repeat that".
    await say(draft.location_hint ? draft.followup_question : t().locationRetry);
    return "continue";
  }
  // "Public or private?" that is still unanswered: ask it again, a few times.
  if (next === "privacy" && state.pending === "privacy") {
    state.privacyMisses += 1;
    if (state.privacyMisses > MAX_RETRIES) {
      state.phase = "idle";
      await say(t().tooMany);
      return "stop";
    }
    await say(draft.followup_question);
    return "continue";
  }
  // The ward, location and privacy questions have their own limits, so they never count toward
  // the general question limit (which would otherwise end a nearly complete complaint).
  const ownLimit = next === "ward" || next === "location" || next === "privacy";
  if (!ownLimit && state.questions >= MAX_QUESTIONS) {
    state.phase = "idle";
    await say(t().tooMany);
    return "stop";
  }
  if (!ownLimit) state.questions += 1;
  state.pending = draft.missing_fields[0] || null;
  await say(draft.followup_question || t().retry);
  return "continue";
}

async function handleVerifyAnswer(yes, session) {
  if (yes) {
    state.draft.needs_confirmation = false;
    return respond(state.draft, session);
  }
  try {
    const draft = await analyze("", "category", { correcting: "category" });
    return respond(draft, session);
  } catch {
    await say(t().retry);
    return "continue";
  }
}

async function runLoop(session) {
  while (session === state.session) {
    const text = await listen();
    if (session !== state.session) return;

    if (text === null) {
      state.retries += 1;
      if (state.retries > MAX_RETRIES) {
        state.phase = "idle";
        await say(t().giveUp);
        return;
      }
      await say(state.phase === "collecting" && state.pending === "location" ? t().locationRetry : t().retry);
      continue;
    }
    state.retries = 0;
    setHeard(text);

    if (state.phase === "verifying") {
      const answer = parseYesNo(text);
      if (answer === "unclear") {
        state.confirmMisses += 1;
        if (state.confirmMisses >= 2) {
          await say(t().tapButton);
          return;
        }
        await say(t().yesNo);
        continue;
      }
      if ((await handleVerifyAnswer(answer === "yes", session)) === "stop") return;
      continue;
    }

    if (state.phase === "photoAsk") {
      // "take photo" answers the question too, not just "yes".
      const wantsPhoto = TAKE_PHOTO_WORDS.some((w) => text.toLowerCase().includes(w));
      const answer = wantsPhoto ? "yes" : parseYesNo(text);
      if (answer === "unclear") {
        state.confirmMisses += 1;
        if (state.confirmMisses >= 2) {
          await say(t().tapButton);
          return;
        }
        await say(t().photoAsk);
        continue;
      }
      if (answer === "yes") {
        const photo = await openCamera(session);
        if (session !== state.session) return;
        if (photo) {
          setPhoto(photo);
          await say(t().photoAttached);
        }
      }
      if ((await afterPhotoStep(session)) === "stop") return;
      continue;
    }

    if (state.phase === "confirming") {
      const answer = parseYesNo(text);
      if (answer === "yes") {
        await submitComplaint();
        return;
      }
      if (answer === "no") {
        beginFresh();
        await say(t().restart);
        continue;
      }
      state.confirmMisses += 1;
      if (state.confirmMisses >= 2) {
        await say(t().tapButton);
        return;
      }
      await say(t().yesNo);
      continue;
    }

    if (state.phase === "collecting" && state.pending === "location" && isUseLocationCommand(text)) {
      await useMyLocation();
      return;
    }

    const command = await handleCommand(text, session);
    if (command === "cancel") return;
    if (command === "restart") continue;

    const answered = (await answerEscalation(text)) || (await answerStatusQuery(text));
    if (answered === "listen") continue;
    if (answered) {
      state.phase = "idle";
      return;
    }

    let draft;
    try {
      draft = await analyze(text, state.pending);
    } catch {
      await say(t().retry);
      continue;
    }
    if ((await respond(draft, session)) === "stop") return;
  }
}

function beginFresh() {
  state.photoDecided = false;
  setPhoto(null);
  $("photo-row").classList.add("hidden");
  state.phase = "collecting";
  state.draft = null;
  state.questions = 0;
  state.locationMisses = 0;
  state.privacyMisses = 0;
  state.retries = 0;
  state.pending = null;
  state.confirmMisses = 0;
  $("card").classList.add("hidden");
  $("confirm-row").classList.add("hidden");
  $("review-row").classList.add("hidden");
}

async function startConversation() {
  stopConversation();
  resetUi();
  beginFresh();
  const session = state.session;
  await say(t().greet);
  if (session !== state.session) return;
  runLoop(session);
}

// ---------- Review corrections ----------

async function correctByVoice(field) {
  stopConversation();
  const session = state.session;
  state.questions = 0;
  state.locationMisses = 0;
  state.privacyMisses = 0;
  state.retries = 0;
  state.demoQueue = null;
  await say(field === "location" ? t().askLocation : t().askCategory);
  if (session !== state.session) return;

  const text = await listen();
  if (session !== state.session) return;
  if (text === null) {
    await say(t().retry);
    runLoop(session);
    return;
  }
  setHeard(text);
  if (field === "location") state.gps = { latitude: null, longitude: null };
  try {
    const draft = await analyze(text, field, { correcting: field });
    if ((await respond(draft, session)) === "continue") runLoop(session);
  } catch {
    await say(t().retry);
    runLoop(session);
  }
}

async function applyTypedCorrection() {
  const category = $("edit-category").value;
  const location = $("edit-location").value.trim();
  if (!category && !location) return;

  stopConversation();
  const session = state.session;
  state.questions = 0;
  state.locationMisses = 0;
  state.privacyMisses = 0;
  state.retries = 0;
  const extra = {};
  if (category) extra.manual_category = category;
  if (location) {
    extra.manual_landmark = location;
    extra.correcting = "location";
    state.gps = { latitude: null, longitude: null };
  }
  try {
    const draft = await analyze("", null, extra);
    $("edit-category").value = "";
    $("edit-location").value = "";
    $("type-panel").classList.add("hidden");
    if ((await respond(draft, session)) === "continue") runLoop(session);
  } catch {
    await say(t().retry);
    runLoop(session);
  }
}

// ---------- Recent complaints (read-only) ----------

const CATEGORY_ICON = {
  water_leak: "💧", pothole: "🕳️", garbage: "🗑️", sewage: "🚰",
  streetlight: "💡", power_outage: "⚡", drainage: "🌊", traffic_signal: "🚦",
};
const STATUS_CLASS = {
  REGISTERED: "st-registered",
  ACKNOWLEDGED: "st-acknowledged",
  IN_PROGRESS: "st-in_progress",
  RESOLVED: "st-resolved",
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatDate(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString(LOCALE[state.lang], {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  });
}

const isDesktop = () => window.matchMedia("(min-width: 960px)").matches;

const STATUS_FLOW = ["REGISTERED", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED"];

function timelineEl(item) {
  const wrap = el("div", "mb-5");
  wrap.appendChild(el("p", "text-xs font-extrabold muted mb-3 uppercase tracking-wider", t().timelineTitle));
  const reached = Math.max(0, STATUS_FLOW.indexOf(item.status));
  const when = {};
  (item.timeline || []).forEach((e) => { when[e.status] = e.at; });
  const list = el("ol", "tl");
  STATUS_FLOW.forEach((status, i) => {
    const stepState = i < reached ? "done" : i === reached ? "current" : "todo";
    const li = el("li", `tl-step ${stepState}`);
    const dot = el("span", "tl-dot");
    if (stepState === "done") dot.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';
    li.appendChild(dot);
    const text = el("div", "");
    const labelRow = el("div", "tl-label-row");
    labelRow.appendChild(el("p", "tl-label", t().statuses[status] || status));
    if (status === "RESOLVED" && item.status === "RESOLVED" && item.resolution) {
      const more = el("button", "tl-details-btn", t().viewDetails);
      more.type = "button";
      more.addEventListener("click", () => openResolution(item));
      labelRow.appendChild(more);
    }
    text.appendChild(labelRow);
    text.appendChild(el("p", "tl-date", when[status] ? formatDate(when[status]) : "—"));
    li.appendChild(text);
    list.appendChild(li);
  });
  wrap.appendChild(list);
  return wrap;
}

// Shows the approved reminder (if any) under the progress timeline.
function escalationEl(item) {
  if (!item.escalation) return null;
  const box = el("div", "p-3 rounded-2xl border mb-5");
  box.style.background = "var(--bg)";
  box.style.borderColor = "var(--line)";
  box.appendChild(el("p", "text-xs font-extrabold uppercase tracking-wide muted", t().reminderSent));
  box.appendChild(el("p", "text-sm muted", formatDate(item.escalation.created_at)));
  box.appendChild(el("p", "text-base mt-1", item.escalation.message));
  return box;
}

// What the status means, the latest update and who is responsible, before the full timeline.
function statusSummary(item) {
  const box = el("div", "status-summary");
  box.appendChild(el("p", "status-help", (t().statusHelp || {})[item.status] || ""));
  const events = item.timeline || [];
  const last = events[events.length - 1];
  const rows = el("dl", "status-rows");
  const row = (label, value, cls = "") => {
    rows.appendChild(el("dt", "", label));
    rows.appendChild(el("dd", cls, value));
  };
  // What the user said is the report's description, so it lives here instead of in its own box.
  row(t().reportDescription, item.transcript ? `“${item.transcript}”` : "—", "status-desc");
  if (last) row(t().latestUpdate, `${t().statuses[last.status] || last.status} · ${formatDate(last.at)}`);
  row(t().lblDept, item.department.agency_name);
  box.appendChild(rows);
  const more = el("button", "more-details-btn", t().moreDetails);
  more.type = "button";
  more.addEventListener("click", () => openDetails(item));
  box.appendChild(more);
  return box;
}

function sampleTag() {
  return el("span", "tag-sample", t().sample);
}

function historyCard(item) {
  const selected = item.reference_id === state.selectedRef;
  const card = el("li", `card hist-item p-4 fade-in${selected ? " selected" : ""}`);
  card.tabIndex = 0;
  card.setAttribute("role", "button");
  card.setAttribute("aria-pressed", selected ? "true" : "false");
  const select = () => {
    state.selectedRef = item.reference_id;
    renderHistory();
      };
  card.addEventListener("click", select);
  card.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(); }
  });

  const top = el("div", "flex items-start justify-between gap-3");
  const left = el("div", "flex items-center gap-3 min-w-0");
  left.appendChild(
    el("div", `hist-icon cat-${item.category} w-11 h-11 shrink-0 rounded-xl flex items-center justify-center text-xl`,
      CATEGORY_ICON[item.category] || "📋")
  );
  const titles = el("div", "min-w-0");
  titles.appendChild(el("p", "text-lg font-bold truncate", categoryName(item.category)));
  titles.appendChild(el("p", "text-base muted truncate", placeText(item)));
  left.appendChild(titles);
  top.appendChild(left);
  top.appendChild(el("span", `st shrink-0 ${STATUS_CLASS[item.status] || ""}`, t().statuses[item.status] || item.status));
  card.appendChild(top);

  const meta = el("div", "flex items-center gap-2 mt-2");
  meta.appendChild(el("p", "text-sm muted", formatDate(item.created_at)));
  if (item.is_sample) meta.appendChild(sampleTag());
  card.appendChild(meta);
  card.appendChild(el("p", "hist-ref", item.reference_id));
  return card;
}

function placeText(item) {
  const loc = item.location || {};
  return [loc.landmark, loc.area].filter(Boolean).join(", ") ||
    (loc.latitude !== null && loc.latitude !== undefined ? t().gpsPlace : "—");
}

function detailRow(label, value) {
  const row = el("div", "");
  row.appendChild(el("p", "text-xs font-bold uppercase tracking-wide muted", label));
  row.appendChild(el("p", "text-base font-bold mt-0.5", value));
  return row;
}

// How long a fix took, in whole days (or hours when under two days).
function formatDuration(hours) {
  if (hours < 48) return t().resHours(Math.max(1, Math.round(hours)));
  const days = Math.round((hours / 24) * 10) / 10;
  return t().resDays(days);
}

// What the department reports after fixing a problem: when, how long, who and how to reach them,
// with the reported photo next to the after-repair photo.
function renderResolutionPopup(item) {
  const res = item.resolution;
  $("rp-eyebrow").textContent = item.reference_id;
  $("rp-title").textContent = t().resTitle;
  $("rp-sub").textContent = `${categoryName(item.category)} · ${formatDate(res.resolved_at)}`;
  $("rp-close").setAttribute("aria-label", t().popupClose);
  $("rp-close-btn").textContent = t().popupClose;
  const body = $("rp-body");
  body.replaceChildren();

  const stats = el("div", "res-stats");
  const stat = (label, value, note) => {
    const box = el("div", "res-stat");
    box.appendChild(el("p", "res-stat-label", label));
    box.appendChild(el("p", "res-stat-value", value));
    if (note) box.appendChild(el("p", "res-stat-note", note));
    return box;
  };
  stats.appendChild(stat(t().timeTaken, formatDuration(res.hours_taken), `${t().serviceTarget}: ${formatDuration(res.target_hours)}`));
  stats.appendChild(stat(t().resolvedOn, formatDate(res.resolved_at)));
  body.appendChild(stats);

  const grid = el("div", "grid gap-3.5");
  const fixed = detailRow(t().resFixedBy, res.fixed_by_name);
  fixed.appendChild(el("p", "text-sm res-sub", res.fixed_by_role));
  grid.appendChild(fixed);
  grid.appendChild(detailRow(t().resContact, res.fixed_by_phone));
  grid.appendChild(detailRow(t().resTeam, res.team));
  grid.appendChild(detailRow(t().resOffice, res.office_name));
  const help = el("div", "");
  help.appendChild(el("p", "text-xs font-bold uppercase tracking-wide muted", t().resHelpline));
  const call = el("a", "res-call", res.office_helpline);
  call.href = `tel:${res.office_helpline}`;
  help.appendChild(call);
  grid.appendChild(help);
  grid.appendChild(detailRow(t().resVerifiedBy, res.verified_by));
  grid.appendChild(detailRow(t().resWorkDone, res.work_done));
  body.appendChild(grid);

  const photos = el("div", "res-photos");
  const photo = (url, caption) => {
    const fig = el("figure", "res-photo");
    const img = el("img", "");
    img.loading = "lazy";
    img.alt = caption;
    img.src = url;
    fig.appendChild(img);
    fig.appendChild(el("figcaption", "", caption));
    return fig;
  };
  const ref = encodeURIComponent(item.reference_id);
  if (item.has_photo) photos.appendChild(photo(`/api/complaints/${ref}/photo`, t().resBefore));
  if (res.has_photo) photos.appendChild(photo(`/api/complaints/${ref}/resolution/photo`, t().resAfter));
  if (photos.children.length) {
    photos.classList.toggle("single", photos.children.length === 1);
    body.appendChild(photos);
  }
  if (item.is_sample) body.appendChild(el("p", "res-note", t().resSampleNote));
}

function openResolution(item) {
  closeDetails();
  state.resolutionItem = item;
  renderResolutionPopup(item);
  $("popup-layer").classList.remove("hidden");
  $("voice-popup").classList.add("hidden");
  $("details-popup").classList.add("hidden");
  $("resolution-popup").classList.remove("hidden");
  document.body.classList.add("popup-open");
  $("rp-close").focus();
}

function closeResolution() {
  if (!state.resolutionItem) return;
  state.resolutionItem = null;
  $("resolution-popup").classList.add("hidden");
  $("popup-layer").classList.add("hidden");
  document.body.classList.remove("popup-open");
}

// The full details of a report open in a popup: the facts, the photo and the map.
function renderDetailsPopup(item) {
  $("dp-eyebrow").textContent = item.reference_id;
  $("dp-title").textContent = categoryName(item.category);
  $("dp-sub").textContent = formatDate(item.created_at);
  $("dp-close").setAttribute("aria-label", t().popupClose);
  $("dp-close-btn").textContent = t().popupClose;
  const body = $("dp-body");
  body.replaceChildren();

  const grid = el("div", "grid gap-3.5");
  grid.appendChild(detailRow(t().lblLocation, placeText(item)));
  grid.appendChild(detailRow(t().lblGoesTo, [item.department.agency_name, wardText(item.department)].filter(Boolean).join(" • ")));
  if (item.department.helpline) {
    const help = el("div", "");
    help.appendChild(el("p", "text-xs font-bold uppercase tracking-wide muted", t().resHelpline));
    const call = el("a", "res-call", item.department.helpline);
    call.href = `tel:${item.department.helpline}`;
    help.appendChild(call);
    grid.appendChild(help);
  }
  grid.appendChild(detailRow(t().lblUrgency, t().urgency[item.severity] || item.severity));
  const prio = priorityLevel(item.priority);
  if (prio) grid.appendChild(detailRow(t().prioLabel, prio));
  body.appendChild(grid);

  if (item.has_photo) {
    const img = el("img", "rounded-2xl border w-full object-cover");
    img.style.maxHeight = "18rem";
    img.style.borderColor = "var(--line)";
    img.loading = "lazy";
    img.alt = t().photoLabel;
    img.src = `/api/complaints/${encodeURIComponent(item.reference_id)}/photo`;
    body.appendChild(img);
  }

  const loc = item.location || {};
  if (loc.latitude !== null && loc.latitude !== undefined && loc.longitude !== null && loc.longitude !== undefined) {
    const lat = loc.latitude, lon = loc.longitude;
    const frame = document.createElement("iframe");
    frame.className = "map-frame";
    frame.loading = "lazy";
    frame.title = t().lblLocation;
    frame.src =
      "https://www.openstreetmap.org/export/embed.html?bbox=" +
      `${lon - 0.004}%2C${lat - 0.003}%2C${lon + 0.004}%2C${lat + 0.003}` +
      `&layer=mapnik&marker=${lat}%2C${lon}`;
    body.appendChild(frame);
  }
}

function openDetails(item) {
  closeResolution();
  state.detailsItem = item;
  renderDetailsPopup(item);
  $("popup-layer").classList.remove("hidden");
  $("voice-popup").classList.add("hidden");
  $("resolution-popup").classList.add("hidden");
  $("details-popup").classList.remove("hidden");
  document.body.classList.add("popup-open");
  $("dp-close").focus();
}

function closeDetails() {
  if (!state.detailsItem) return;
  state.detailsItem = null;
  $("details-popup").classList.add("hidden");
  $("popup-layer").classList.add("hidden");
  document.body.classList.remove("popup-open");
}

function renderDetail(item) {
  const pane = $("detail-pane");
  pane.replaceChildren();
  if (!item) {
    pane.classList.add("hidden");
    return;
  }
  pane.classList.remove("hidden");

  const head = el("div", "flex items-start justify-between gap-3 mb-4");
  const left = el("div", "flex items-center gap-3 min-w-0");
  left.appendChild(el("div", `hist-icon cat-${item.category} w-12 h-12 shrink-0 rounded-2xl flex items-center justify-center text-2xl`, CATEGORY_ICON[item.category] || "📋"));
  const titles = el("div", "min-w-0");
  titles.appendChild(el("p", "detail-ref", item.reference_id));
  titles.appendChild(el("p", "text-xl font-extrabold truncate", categoryName(item.category)));
  const dateRow = el("div", "flex items-center gap-2");
  dateRow.appendChild(el("p", "text-sm muted", formatDate(item.created_at)));
  if (item.is_sample) dateRow.appendChild(sampleTag());
  titles.appendChild(dateRow);
  left.appendChild(titles);
  head.appendChild(left);
  head.appendChild(el("span", `st shrink-0 ${STATUS_CLASS[item.status] || ""}`, t().statuses[item.status] || item.status));
  pane.appendChild(head);
  pane.appendChild(statusSummary(item));
  pane.appendChild(timelineEl(item));
  const reminder = escalationEl(item);
  if (reminder) pane.appendChild(reminder);

  const close = el("button", "close-mobile mt-4 btn-outline !h-11 w-full", t().close);
  close.type = "button";
  close.addEventListener("click", () => {
    state.selectedRef = null;
    renderHistory();
  });
  pane.appendChild(close);
}

function renderHistory() {
  const mine = new Set(myRefs());
  const allItems = (state.historyItems || []).filter((i) => i.is_sample || mine.has(i.reference_id));
  const q = ($("history-search")?.value || "").trim().toLowerCase();
  const items = allItems.filter((item) => {
    if (!q) return true;
    const hay = `${item.reference_id} ${item.category} ${categoryName(item.category)} ${placeText(item)}`.toLowerCase();
    return hay.includes(q);
  });

  $("history-empty").classList.toggle("hidden", allItems.length > 0);
  $("history-grid").classList.toggle("hidden", allItems.length === 0);
  if (!allItems.length) return;

  if (state.selectedRef && !items.some((i) => i.reference_id === state.selectedRef)) {
    state.selectedRef = items[0]?.reference_id || null;
  }
  if (!state.selectedRef && isDesktop() && items.length) state.selectedRef = items[0].reference_id;

  const list = $("recent-list");
  list.replaceChildren();
  items.forEach((item) => list.appendChild(historyCard(item)));
  const selectedItem = items.find((i) => i.reference_id === state.selectedRef);
  $("history-grid").classList.toggle("has-detail", !!selectedItem);
  renderDetail(selectedItem);
  if (selectedItem && !isDesktop()) window.scrollTo({ top: 0 });
}

async function loadRecentComplaints() {
  const res = await fetch("/api/complaints?limit=30");
  if (!res.ok) return;
  state.historyItems = await res.json();
  renderHistory();
}


// ---------- Redesign: hero copy and the voice / type popups ----------

function renderRedesignCopy() {
  const set = (id, text) => { const n = $(id); if (n) n.textContent = text; };
  set("page-eyebrow", t().pageEyebrow);
  set("hero-eyebrow", t().heroEyebrow);
  set("hero-title", t().heroTitle);
  set("hero-example", t().heroExample);
  set("tap-speak-label", t().tapSpeak);
  set("how-foot-text", t().howFoot);
  set("how-reports-label", t().howReports);
  set("vp-step", t().vpStep);
  set("vp-sub", t().vpSub);
  $("vp-close")?.setAttribute("aria-label", t().popupClose);
  refreshVoicePopup();
}

const popup = { open: null, opener: null };

function popupState() {
  if (state.processing) return [t().vpThinking, ""];
  if (state.listening) return [t().vpState, state.demoQueue ? t().vpStateDemo : t().vpStateLive];
  if (state.assistantText) return [t().vpSpeaking, ""];
  return [t().vpPaused, ""];
}

// Keeps the popup in step with the existing conversation state (mic, assistant line, heard text).
function refreshVoicePopup() {
  const pop = $("voice-popup");
  if (!pop || pop.classList.contains("hidden")) return;
  const [name, sub] = popupState();
  $("vp-title").textContent = state.listening ? t().vpTitle : name;
  $("vp-state").textContent = name;
  $("vp-state-sub").textContent = sub;
  $("vp-line").textContent = state.assistantText || "";
  $("vp-heard").textContent = $("heard-line")?.textContent || "";
  pop.classList.toggle("is-listening", !!state.listening);
}

function openPopup() {
  const layer = $("popup-layer");
  if (!popup.open) popup.opener = document.activeElement;
  layer.classList.remove("hidden");
  const pop = $("voice-popup");
  pop.classList.remove("hidden", "rise");
  void pop.offsetWidth;
  pop.classList.add("rise");
  document.body.classList.add("popup-open");
  popup.open = "voice";
  refreshVoicePopup();
  $("vp-close").focus();
}

function closePopup(restoreFocus = true) {
  if (!popup.open) return;
  $("popup-layer").classList.add("hidden");
  $("voice-popup").classList.add("hidden");
  document.body.classList.remove("popup-open");
  popup.open = null;
  if (restoreFocus && popup.opener && document.contains(popup.opener)) popup.opener.focus();
  popup.opener = null;
}

function startVoiceFromPopup() {
  state.demoQueue = null;
  openPopup();
  startConversation();
}

// Close the popup and show the complaint card whenever the app has something to review or confirm.
function maybeCloseForReview() {
  if (popup.open && (state.phase === "confirming" || state.phase === "verifying" || state.phase === "photoAsk")) {
    closePopup(false);
  }
}

$("btn-tap-speak")?.addEventListener("click", startVoiceFromPopup);
// Closing the listening popup abandons the conversation, so the page goes back to normal.
function abandonVoiceConversation() {
  stopConversation();
  state.phase = "idle";
  state.draft = null;
  closePopup();
  resetUi();
}

$("vp-close")?.addEventListener("click", abandonVoiceConversation);
$("btn-how-reports")?.addEventListener("click", () => showTab("history"));
const goHome = () => showTab("home");
$("brand-home")?.addEventListener("click", goHome);
$("brand-home")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); goHome(); }
});

// Escape closes; Tab stays inside the open popup.
document.addEventListener("keydown", (e) => {
  if (!popup.open) return;
  if (e.key === "Escape") {
    abandonVoiceConversation();
    return;
  }
  if (e.key !== "Tab") return;
  const items = [...$("voice-popup").querySelectorAll("button")].filter((n) => !n.disabled);
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
});

// ---------- Tabs ----------

function showTab(name) {
  $("view-home").classList.toggle("hidden", name !== "home");
  $("view-history").classList.toggle("hidden", name !== "history");
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === name);
  });
  if (name === "history") loadRecentComplaints();
  window.scrollTo({ top: 0 });
}

// Saying "use my location" while asked for the location means "use the GPS", the same as
// tapping the button: it must never be saved as the place itself.
const LOCATION_COMMANDS = [
  "my location", "current location", "use gps", "my gps", "meri location", "meri lokesan",
  "nanna location", "nanna sthala",
  "मेरी लोकेशन", "मेरा स्थान", "लोकेशन का इस्तेमाल", "जीपीएस",
  "ನನ್ನ ಸ್ಥಳ", "ನನ್ನ ಲೊಕೇಶನ್", "ನನ್ನ ಲೋಕೇಶನ್", "ಜಿಪಿಎಸ್", "ಲೊಕೇಶನ್ ಬಳಸಿ",
];

function isUseLocationCommand(text) {
  const lowered = text.toLowerCase();
  const words = lowered.split(/[^\p{L}\p{M}]+/u).filter(Boolean);
  if (words.length > 6) return false; // a real place name is never a command
  return words.includes("gps") || LOCATION_COMMANDS.some((p) => lowered.includes(p));
}

// ---------- Events ----------

document.querySelectorAll(".lang-btn").forEach((btn) => {
  btn.addEventListener("click", () => applyLanguage(btn.dataset.lang));
});

$("btn-copy-ref")?.addEventListener("click", async () => {
  const ref = $("receipt-ref").textContent.trim();
  if (!ref) return;
  try {
    await navigator.clipboard.writeText(ref);
    const btn = $("btn-copy-ref");
    const prev = btn.textContent;
    btn.textContent = "Copied!";
    setTimeout(() => { btn.textContent = prev; }, 1500);
  } catch { /* clipboard unavailable */ }
});

$("history-search")?.addEventListener("input", () => renderHistory());

$("btn-mic").addEventListener("click", () => {
  if (state.recognition) {
    stopConversation();
    state.phase = "idle";
    return;
  }
  state.demoQueue = null;
  openPopup();
  startConversation();
});

$("btn-demo").addEventListener("click", () => {
  state.demoQueue = [...DEMO_SCRIPTS[state.lang]];
  openPopup();
  startConversation();
});

$("btn-reset").addEventListener("click", () => {
  stopConversation();
  state.demoQueue = null;
  state.gps = { latitude: null, longitude: null };
  state.phase = "idle";
  state.draft = null;
  resetUi();
  // Inside the listening popup, starting over means listening again from the greeting.
  if (popup.open === "voice") startConversation();
});

async function verifyFromButton(yes) {
  stopConversation();
  const session = state.session;
  if ((await handleVerifyAnswer(yes, session)) === "continue") runLoop(session);
}

$("btn-confirm").addEventListener("click", () => {
  if (state.phase === "verifying") verifyFromButton(true);
  else submitComplaint();
});

$("btn-no").addEventListener("click", async () => {
  if (state.phase === "verifying") {
    verifyFromButton(false);
    return;
  }
  stopConversation();
  beginFresh();
  const session = state.session;
  await say(t().restart);
  if (session === state.session) runLoop(session);
});

async function useMyLocation() {
  if (!navigator.geolocation) {
    $("mic-status").textContent = t().gpsFail;
    return;
  }
  stopConversation();
  const session = state.session;
  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      if (session !== state.session) return;
      const lat = pos.coords.latitude;
      const lon = pos.coords.longitude;
      state.gps = { latitude: lat, longitude: lon };
      if (state.phase === "idle") beginFresh();
      speak(t().gpsOk);

      const place = await reverseGeocodePlace(lat, lon);
      if (session !== state.session) return;

      const extra = {};
      if (place?.landmark && !state.draft?.location?.landmark) {
        extra.manual_landmark = place.landmark;
      }
      if (place?.area && !state.draft?.location?.area) {
        extra.manual_area = place.area;
      }

      try {
        const draft = await analyze("", state.pending, extra);
        if ((await respond(draft, session)) === "continue") runLoop(session);
      } catch {
        await say(t().retry);
      }
    },
    async () => {
      if (session !== state.session) return;
      await say(t().gpsFail);
      runLoop(session);
    }
  );
}

$("btn-gps").addEventListener("click", useMyLocation);

$("btn-change-category").addEventListener("click", () => correctByVoice("category"));
$("btn-change-location").addEventListener("click", () => correctByVoice("location"));
$("btn-type-toggle").addEventListener("click", () => {
  $("type-panel").classList.toggle("hidden");
});
$("btn-type-apply").addEventListener("click", applyTypedCorrection);

$("btn-refresh-list").addEventListener("click", loadRecentComplaints);
$("btn-report-first").addEventListener("click", () => showTab("home"));
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => showTab(btn.dataset.tab));
});

$("dp-close")?.addEventListener("click", closeDetails);
$("dp-close-btn")?.addEventListener("click", closeDetails);
$("rp-close")?.addEventListener("click", closeResolution);
$("rp-close-btn")?.addEventListener("click", closeResolution);
$("popup-layer")?.addEventListener("click", (e) => {
  if (e.target === $("popup-layer")) { closeDetails(); closeResolution(); }
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDetails(); closeResolution(); } });

// Camera screen buttons (the same actions the voice commands trigger).
$("btn-cam-take").addEventListener("click", () => state.cam?.take());
$("btn-cam-use").addEventListener("click", () => state.cam?.use());
$("btn-cam-retake").addEventListener("click", () => state.cam?.retake());
$("btn-cam-skip").addEventListener("click", () => state.cam?.finish(null));
$("btn-cam-app").addEventListener("click", () => $("camera-file").click());
$("camera-file").addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = "";
  if (file) state.cam?.fromFile(file);
});

// Tap versions of the "attach a picture?" question.
$("btn-photo-yes").addEventListener("click", async () => {
  stopConversation();
  const session = state.session;
  const photo = await openCamera(session);
  if (session !== state.session) return;
  if (photo) {
    setPhoto(photo);
    await say(t().photoAttached);
  }
  if ((await afterPhotoStep(session)) === "continue") runLoop(session);
});
$("btn-photo-skip").addEventListener("click", async () => {
  stopConversation();
  const session = state.session;
  if ((await afterPhotoStep(session)) === "continue") runLoop(session);
});

applyLanguage("kn");
loadRecentComplaints();