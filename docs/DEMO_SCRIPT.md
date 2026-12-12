# NammaVoice: 3-Minute Demo Script

Every phrase below was checked against the running app. Typed input goes in the text box on the Home tab and behaves exactly like speech.

## Before you go on stage

1. `git pull`, then start fresh so the seeded samples are intact and unescalated:
   ```bash
   # stop the server first
   rm -f nammavoice.db
   python -m uvicorn app:app --port 3000
   ```
2. Open **http://localhost:3000** in **Chrome**. Allow the microphone. Hard-reload (**Ctrl+Shift+R**).
3. Pick **Kannada** in the language buttons.
4. Open the **History** tab, open the **Garbage** sample (Koramangala park, 8 days old), and **read out or copy its reference ID** (it ends in `SMP3`). You will need it in Step 5. The date inside it depends on when the database was created.
5. Open a second **private window** at the same address and leave it on the Home tab (used in Step 4).
6. Have **Demo mode** ready as a fallback if the room is noisy or the mic fails.

**Rule of thumb:** if speech recognition misfires twice in a row, switch to typing the same sentence. Do not apologise, just continue.

---

## The script

### 0:00 | The hook (say this out loud)

> "In Bengaluru, reporting a pothole means finding the right app, typing in English, and never hearing back. NammaVoice lets you just talk. Watch."

### 0:15 | Step 1: File a complaint in Kannada, by voice

**Say (Kannada selected):** *"Namma street alli neeru leak aagthide"*

- App asks where it is.

**Say:** *"bus stop hattira"*

- App reads the complaint back and says it goes to the water board. Nothing is filed yet.

**Say:** *"houdu"* (yes)

- Reference ID appears.

> **Point out:** code-mixed Kannada and English understood; it asked only one question; **nothing was filed until I said yes.**

### 1:00 | Step 2: Duplicates (switch to English)

**Type or say:** *"water leak near the bus stop"*

- The read-back now adds: **"1 other person has reported this nearby."**
- Say **"no"** or **"cancel"** to stop without filing.

> **Point out:** turns scattered complaints into a signal the department can act on.

### 1:30 | Step 3: It asks when it is unsure, and says when it cannot help

**Type:** *"water overflow near the market"*

- App asks: **"Is it a leaking water pipe, or a drain or sewage problem?"** Answer **"pipe"**.

**Type:** *"stray dogs are barking all night"*

- App says it cannot handle that yet and lists what it can.

> **Point out:** it does not guess, and it does not pretend.

### 2:00 | Step 4: Status and my complaints (privacy)

**Say:** *"what happened to my complaint?"*

- App answers: your water leak complaint is registered, with the water board.

**Say:** *"read my complaints"*

- App reads your list and opens the History tab.

**Switch to the private window and say:** *"what happened to my complaint?"*

- App says it could not find one. **Another device's complaints are never reported.**

> **Point out:** the server never reveals someone else's complaint.

### 2:25 | Step 5: Follow-through (escalation)

**Say or type** (use the ID you noted): *"what happened to my complaint NV-BLR-BSWML-<date>-SMP3"*

- App says the garbage complaint is 8 days old with no update, and **offers to send a reminder**.

**Say:** *"yes"*

- App confirms. Open the Garbage complaint in History: a **"Reminder sent to the department"** box appears.

> **Point out:** it only sends on an explicit yes, and only once per complaint. The user is never left wondering.

### 2:50 | Close

> "Voice for the whole loop: file it, check it, chase it. In the language people actually speak. Built to work with no API key, and to fail gracefully when anything goes wrong."

---

## If something goes wrong

| Problem | Do this |
|---|---|
| Mic does not respond | Type the same sentence in the text box |
| Misheard twice | Type it; mention that speech accuracy for Kannada is the known risk |
| Page looks stale or a feature is missing | Hard-reload with Ctrl+Shift+R |
| Escalation offer does not appear | The sample may already be escalated or the DB was not reset. Stop the server, `rm nammavoice.db`, restart |
| Total failure | Click **Demo mode**; it plays the whole filing flow with no microphone |

## What is not demoed on purpose
The reminder is saved locally and does not reach a real department, and department data is placeholder. Say so if asked. The pitch document lists the risks and next steps.

---

Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
