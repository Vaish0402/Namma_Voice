# NammaVoice: Jury Pitch

**Speak. Report. Resolve.** A voice-first civic complaints assistant for Bengaluru, in Kannada, Hindi and English.

> Items marked **[VERIFY]** are claims or numbers I could not check from the code. Confirm or remove them before presenting.

---

## 30-second version

Reporting a pothole or a water leak in Bengaluru means finding the right app, typing in English, picking a category from a menu, and never hearing back. NammaVoice lets a resident just talk, in Kannada, Hindi, English or a mix: *"Namma street alli neeru leak aagthide."* It asks at most two short questions, says which department it goes to, reads the complaint back, files it only after the user says yes, and then follows up: it tells them the status by voice and offers to nudge the department when a complaint goes quiet.

---

## 1. Problem and market opportunity (25%)

**Who it is for.** Bengaluru residents who do not read or type comfortably in English: domestic workers, drivers, shopkeepers, elderly people, and anyone on a phone while walking. Kannada and Hindi speakers who can describe a problem aloud but will not fill out a form.

**The pain.**
- Existing channels are text- and form-first. A resident must know the right agency (water board, city corporation, electricity company), pick a category, and type an address.
- Complaints go into a void. There is no easy way to ask "what happened to it?" and nothing happens when it stalls.
- The same pothole is reported dozens of times with no sign anyone else did.

**Why voice wins here, not just "voice is nicer".**
- Speaking is the natural way to describe a place ("near the bus stop") and a problem. Typing a precise address in a second language is the hard part, and voice removes it.
- Code-mixed speech is how people actually talk. A form cannot take it; a voice flow can.
- It works for people who can speak but cannot comfortably read a menu.

**Opportunity.** Bengaluru is a first launch city; the same flow applies to any Indian city with a different department table and language set. **[VERIFY: add population and complaint-volume figures from a source you can cite. I have none from the code.]**

**Who pays / why it lasts.** Realistic buyers are city bodies and utilities that want cleaner, deduplicated, routed complaints, and civic-tech partners. Citizens do not pay. **[VERIFY: this is a hypothesis, not validated. Say so if asked.]**

---

## 2. Competitive edge and adoption (25%)

**Alternatives and where they fall short.** **[VERIFY: name the actual apps and helplines you compared against and check what they support today.]**
- Government complaint apps and portals: text/form-first, English-heavy, category menus.
- Helplines: voice, but a human queue, no written record, no status you can query.
- Generic voice assistants: not wired to departments, no filing, no follow-up.

**What is hard to copy (the moat is the workflow, not the speech engine).**
- **Code-mixed Kannada/Hindi/English understanding** with a rules fallback, so it works with no API key and degrades gracefully when the AI model is down.
- **Department routing and SLAs** per problem type, spoken back to the user.
- **The whole loop by voice:** file, check status, hear your list, approve a reminder. Not only the first step.
- **Deduplication:** "2 others have reported this nearby", which turns noise into a signal for the department.
- **Honest behaviour:** nothing is filed without a spoken or tapped yes; it never guesses a location silently; it says when it cannot handle a problem.

**Adoption.** No install, no account, no login: open a link, tap the mic. That is the lowest-friction path for a first-time user. A realistic route is a WhatsApp or phone-call front end on the same backend. **[Future work, not built.]**

---

## 3. Technical depth and relevance (25%)

What is built, all running without any secret key:

| Area | What it does |
|---|---|
| Voice loop | Speak, listen, at most two follow-ups, read back, explicit approval, reference ID |
| Understanding | Keyword and landmark matching in 3 languages; optional Gemini structured extraction; automatic fallback on any failure |
| Ambiguity handling | "Water overflow" fits pipe and drain equally, so it asks "pipe or drain?" instead of guessing |
| Safety nets | Noise gets a re-ask; unsupported problems get "I can't handle that, here is what I can"; cancel / start over work any time |
| Routing | Category maps to department, helpline and SLA, spoken in the user's language |
| Duplicates | Counts open, same-category complaints at the same place (GPS within 150 m or matching landmark) |
| Follow-through | Status by voice; "read my complaints"; a reminder offer after 7 silent days, sent only on a yes, once per complaint |
| Privacy by design | "My complaints" is per device. The server never reports someone else's complaint |
| Quality | 160 automated tests; fuzzed with hostile and oversized input; input caps and clamps |

**Honest limits.** Department data, helplines and SLAs are placeholders. Complaints are stored locally; nothing reaches a real government system. Browser speech recognition is best in Chrome and Edge and is less reliable for Kannada.

---

## 4. Risks and challenges (25%)

| Risk | How we handle it today | What we would do next |
|---|---|---|
| Speech recognition is weaker for Kannada and noisy streets | Re-ask on noise; typed fallback; Demo mode | Server-side speech-to-text (Whisper or Google STT) and a Kannada accuracy benchmark |
| The AI model is down or wrong | Rules-based fallback, automatic; low-confidence answers get an "is that right?" | Evaluate on a labelled set of real complaints |
| Misrouting a complaint | Read-back and explicit approval before filing; user can correct by voice | Measure routing accuracy against department feedback |
| No real government integration | Clearly labelled as a prototype | Pilot with one department API or a partner NGO |
| Abuse and spam (fake or repeated reports) | Input caps; per-device scoping; duplicates counted, not merged | Rate limiting, phone verification |
| Privacy (voice and location are sensitive) | No accounts, no audio stored, location only with consent | Retention policy, consent text, data minimisation |
| No accounts means "mine" = this browser | Documented limitation | Phone-number login for cross-device history |

---

## Anticipated jury questions

- **"Why not just a form?"** Because the people with the problem often cannot comfortably type the place and category in English. Voice removes the part that makes them give up.
- **"Is this a feature of an existing app?"** It could be, and that is a path to distribution. The differentiator is doing the whole loop by voice in the local language, including status and nudges.
- **"What if the speech recognition is wrong?"** It reads the complaint back and files nothing until the user agrees. Wrong understanding costs a correction, not a wrong filing.
- **"Who is the customer?"** Citizens use it free. City bodies and utilities benefit from routed, deduplicated reports. **[VERIFY: untested hypothesis.]**
- **"What would you build with 3 more months?"** Server-side speech, WhatsApp and phone front ends, one real department integration, and a measured Kannada accuracy benchmark.

---

Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
