NammaVoice — Bengaluru Civic Voice Assistant

Speak. Report. Resolve.

NammaVoice is a voice-first civic grievance assistant built for Bengaluru citizens. It lets residents report local civic issues—such as potholes, water leaks, uncollected garbage, sewage overflows, broken streetlights, power cuts, clogged drains, and faulty traffic signals—by speaking naturally in Kannada, Hindi, or English (including code-mixed phrasing), automatically extracts the problem and location, routes it to the right Bengaluru civic agency, and generates a trackable reference ID.

Key Features

Multilingual Voice-First Loop: Speaks prompts aloud and listens in Kannada (kn-IN), Hindi (hi-IN), and English (en-IN) with automatic follow-up questions (up to 2 turns) when problem details or location are missing.

Zero-Key Startup & Dual Extraction Modes:

Basic Mode (Default, No API Key Required): Starts immediately with zero secret keys or .env file using deterministic multilingual keyword and landmark extraction.

AI Mode (Optional): When GEMINI_API_KEY is provided, uses Gemini structured JSON output for nuanced and code-mixed understanding, automatically falling back to Basic Mode if the key is missing or an API call fails.

GPS + Reverse Geocoding & Typed Fallback: Captures browser GPS coordinates (navigator.geolocation), resolves nearby street/locality names via OpenStreetMap Nominatim, and includes direct text input, quick-issue tiles, and voice/typed correction controls.

Automated Civic Routing & Tracking: Maps complaints to the appropriate Bengaluru agency (BWSSB, GBA / Civic Road Cell, GBA Solid Waste, GBA Storm Water Drain, GBA Electrical, BESCOM, Bengaluru Traffic Police) with helpline numbers, SLA timelines, and SQLite persistence (NV-YYYYMMDD-XXXXXX).

Project Structure

namma_voice/
├── .env.example            # Optional environment variable template (no keys needed to run)
├── Dockerfile              # Python 3.12 container running FastAPI/Uvicorn on port 3000
├── docker-compose.yml      # Single-command startup exposing port 3000
├── requirements.txt        # Python dependencies
├── ai_extractor.py         # Optional Gemini structured extractor with safe None fallback
├── app.py                  # FastAPI backend, rule-based extractor, routing, and SQLite store
├── static/
│   └── app.js              # Multilingual voice loop, GPS reverse geocoding, and history UI
├── templates/
│   └── index.html          # High-contrast responsive UI
└── tests/
    └── test_nammavoice.py  # Automated tests for no-key startup, fallback, and persistence


Quick Start (Docker — Recommended)

NammaVoice starts cleanly with no .env file and no API keys required.

Clone the repository:

git clone <your-public-repo-url>
cd namma_voice


Start the application with Docker Compose:

docker compose up --build


Open in your browser:
Navigate to http://localhost:3000.

The top-right badge will show Basic mode when running without an API key.

Click Demo mode or tap the microphone (or type into the quick-input box) to test reporting and tracking a complaint.

Optional: Enabling AI Mode

To enable Gemini-powered extraction:

Copy .env.example to .env:

cp .env.example .env


Add your Google AI Studio key in .env:

GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.1-flash-lite


Restart the container:

docker compose up --build


The header badge will switch to AI mode. If the key is invalid, rate-limited, or removed, the backend seamlessly falls back to Basic mode.

Local Development & Running Tests

python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run automated tests
python -m pytest -v

# Start the development server
uvicorn app:app --host 0.0.0.0 --port 3000 --reload


Tech Stack

Backend: Python 3.12, FastAPI, Pydantic, Uvicorn, SQLite

Frontend: Jinja2, Tailwind CSS, Vanilla JavaScript, Web Speech API (SpeechRecognition & speechSynthesis), Browser Geolocation API + OpenStreetMap Nominatim

AI (Optional): Google GenAI SDK (google-genai) with structured JSON schema output

Deployment: Docker & Docker Compose
