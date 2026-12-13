# NammaVoice — Speak. Report. Resolve.

A voice-first civic complaints assistant for **Bengaluru**. Residents report a problem by speaking
in **Kannada, Hindi, English, or a mix** ("Namma street alli neeru leak aagthide"). The app
asks short follow-up questions, finds the location, says which department it goes to, reads the
complaint back for approval, and only then files it and gives a reference ID.

Built for a voice-first hackathon prototype. It runs **with no secret keys**.

**Launch scope:** Bengaluru · potholes, garbage, water leaks, sewage, streetlights · Kannada, Hindi, English.

> This is a prototype. It does **not** connect to any real government system. Department names,
> helpline numbers and SLAs are **placeholder data**, and complaints are stored locally.

---

## Quick start

You need Python 3.12 (or Docker). **No `.env` file and no API key are required.**

### Option A: Python

```bash
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

python -m pip install -r requirements.txt
python -m uvicorn app:app --port 3000
```

Open **http://localhost:3000** in **Chrome** (or Edge).

> On Windows, if `pip.exe` is blocked by a device policy, use `python -m pip ...` as above.

### Option B: Docker

```bash
docker compose up --build
```

Open **http://localhost:3000**.

### Try it

1. Click **Demo mode**. It plays a short scripted conversation in the language you selected,
   so the whole flow works with no microphone.
2. Or tap the big mic and speak. Try: *"Water is leaking on my street"*, then answer the
   follow-up with *"near the bus stop"*, then say *"yes"* (or *haan* / *houdu*).
3. Open the **History** tab to see your complaint and the three sample complaints with their
   status timelines.

Whether AI mode is on is shown on each complaint card ("Understood with AI" or "Basic matching") and at `/api/config`.

---

## What it does

- **Voice conversation loop.** The app speaks, listens, asks at most **two** follow-up questions
  (problem type, location), then reads the complaint card aloud.
- **Explicit approval.** Nothing is filed until the user says *yes / haan / houdu* or taps the
  big green button.
- **Department routing.** The category maps to a department, which is said aloud
  ("This goes to the water board"). The table is in `nammavoice/departments.py`.
- **Location.** Browser GPS (with a nearby place name looked up through OpenStreetMap Nominatim),
  or a landmark the user says ("near the bus stop"). It never guesses a location silently.
- **Corrections.** After the card is read, the user can change the problem or location by voice.
  A small typed fallback exists for people who cannot use voice right now.
- **Voice for History.** Saying "read my complaints" reads out this device's complaints (newest
  first, up to three, with their status) and opens the History tab.
- **Optional photo.** Before the final read-back the app asks "Do you want to attach a picture?". On yes it opens the camera (by voice: "take photo", "yes", "retake", "skip", or the buttons), shows a preview, and attaches the picture. The browser shrinks it to a JPEG and drops EXIF data (such as GPS tags). Photos are stored as files on disk, not in the database, and are not sent to any AI service.
- **Resolution details (demo).** For a resolved report, My reports shows a View details button next to Resolved: when it was fixed, how long it took against the service target, who fixed it and how to reach them, who checked it, what was done, and the reported photo next to the after-repair photo. Only the sample pothole report has these details, and they are fictional; real ones would come from the department.
- **Duplicate detection.** Before asking for approval, the app says how many other open complaints
  of the same kind were reported at the same place (GPS within 150 m, or the same landmark),
  for example "2 others have reported this nearby". The count is also shown on the complaint card.
- **Reference ID and tracking.** Confirmed complaints are saved (SQLite) with an ID such as
  `NV-BLR-BWSSB-20261128-AB12`. The **History** tab shows a status timeline
  (Registered → Acknowledged → In progress → Resolved) and a map for complaints with GPS.
- **Three languages everywhere.** Interface text, spoken replies and follow-up questions follow
  the selected language.
- **Noise and failure handling.** Unclear audio gets a gentle "please say it again", with
  retries, instead of a guess.

### AI mode vs Basic mode

| | Basic mode (default) | AI mode |
|---|---|---|
| Needs | nothing | `GEMINI_API_KEY` |
| Understands | multilingual keyword and landmark matching | Gemini structured extraction for code-mixed speech |
| Unsure about the problem type | n/a | asks "I think this is: … Is that right?" |
| On any failure | n/a | falls back to Basic mode automatically |

The complaint card shows a small tag: **Understood with AI** or **Basic matching**.

To enable AI mode, create a `.env` file next to `app.py` (it is git-ignored):

```
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=<a current model name from Google AI Studio>
```

Restart the server. See `.env.example`. If you get "Basic matching" even with a key, check the
model name first and look for an `LLM call failed` line in the server log.

---

## Browser notes

- **Use Chrome or Edge.** Speech recognition is Chrome-centric and is unreliable in Firefox and Safari.
- The microphone works on `localhost` or over HTTPS.
- **Spoken replies need a text-to-speech voice for the language.** Kannada voices are missing on
  many desktop setups (Microsoft Edge and Chrome on Android usually have one). If a voice is
  missing, the app shows the text and a small note ("No voice installed for this language")
  instead of speaking in the wrong language. To check, open DevTools and run
  `speechSynthesis.getVoices().map(v => v.lang)`.
- An internet connection is needed for fonts, styling, the map, GPS place-name lookup and
  (in Chrome) speech recognition.

---

## Privacy and third-party services

| Service | When | What is sent |
|---|---|---|
| Google Gemini API | only if `GEMINI_API_KEY` is set | the spoken transcript |
| OpenStreetMap Nominatim | when the user taps *Use my location* | GPS coordinates |
| OpenStreetMap map embed | History detail of a complaint that has GPS | the map area for those coordinates |
| Camera | when the user says yes to adding a photo | nothing leaves the device until the complaint is filed; then the photo is saved on this server |
| Browser speech recognition | when the mic is used | audio, handled by the browser vendor (Chrome uses Google) |
| Google Fonts, Tailwind CDN | page load | normal browser requests |

With no key set, the server sends nothing to any AI service. Complaints are stored in a local
SQLite file (`nammavoice.db`, git-ignored).

---

## Configuration

All optional.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | unset | enables AI mode |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model name (use a current one) |
| `NAMMAVOICE_DB_PATH` | `./nammavoice.db` | where the SQLite file lives |
| `NAMMAVOICE_SEED` | on | set to `0` to skip the three sample complaints |
| `NAMMAVOICE_PHOTO_DIR` | `photos/` next to the database | where attached photos are saved (git-ignored) |

---

## Project structure

```
app.py                     FastAPI app and API routes
nammavoice/
  extractor.py             keyword/landmark extraction (Basic mode)
  llm.py                   Gemini extraction with automatic fallback
  followup.py              complaint draft, follow-up questions, spoken summary
  departments.py           category -> department table (placeholder data)
  duplicates.py            counts similar open complaints nearby
  zones.py                 which city corporation and ward a place falls in (GPS polygons, then place names)
  data/gba_wards.csv       369 GBA wards: corporation > zone > division > sub-division > ward
  data/ward_boundaries.json  ward polygons for exact GPS-to-ward lookup
scripts/build_ward_boundaries.py   rebuilds that JSON from the boundary parquet (needs pyarrow)
  priority.py              explainable 0-100 priority score
  status.py                spoken status lookup ("what happened to my complaint?")
  storage.py               SQLite storage, reference IDs, status timeline, sample data
templates/index.html       page and styles
static/app.js              voice loop, translations, History UI
tests/                     pytest suite
Dockerfile, docker-compose.yml, .env.example, requirements.txt
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/config` | whether AI mode is on |
| POST | `/api/analyze` | add a spoken turn to a complaint draft; returns the next question or the summary |
| POST | `/api/complaints/confirm` | file a complete draft (optional `photo`: base64 JPEG, max about 1.5 MB); returns the reference ID |
| GET | `/api/complaints/{id}/photo` | the attached photo, if any |
| GET | `/api/complaints/{id}/resolution/photo` | the after-repair photo of a resolved complaint, if any |
| GET | `/api/complaints` | list complaints with status timelines; `?sort=priority` gives the open work queue, most urgent first |
| GET | `/api/complaints/{id}` | one complaint |
| GET | `/api/departments` | the (placeholder) routing table |
| POST | `/api/status/query` | answer a spoken "what happened to my complaint?" for the complaints this browser filed (sent as `reference_ids`) |
| POST | `/api/complaints/{id}/escalate` | after the user approves (or declines) a reminder for a complaint with no update for 7+ days |

## Benchmark

`python benchmarks/run_benchmark.py` scores the understanding step on 70 test sentences in Kannada, Hindi, English and code-mixed speech. Results and known gaps are in [`docs/BENCHMARK.md`](docs/BENCHMARK.md).

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests never call the real Gemini API, even if a key is set in your environment.

---

## Not built yet

- Real government portal integration, user accounts and admin dashboards (out of scope)
