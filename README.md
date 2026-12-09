# EchoCRM — Open-Source Voice-to-Action Personal CRM

> **Speak for 15 seconds after any call, meetup, or coffee chat.** EchoCRM automatically extracts the contact, company, role, tags, warmth, and follow-up date — and pre-drafts your email, SMS, or WhatsApp message.

Built full-stack with **FastAPI + SQLite** (backend) and **Expo React Native + TypeScript** (native **iOS**, **Android**, and **Web**).

---

## Features

- **Voice-to-Action Capture:** Tap to record audio (`expo-av`) or dictate/type a quick note.
- **Smart Dual-Mode NLP Engine:**
  - Works **100% offline / zero-API-key** out of the box using the built-in deterministic parser (extracts names, companies, roles, emails, phone numbers, relative dates like *"next Tuesday"* / *"in 3 days"*, warmth, tags, and personalized follow-up drafts).
  - Automatically upgrades to **OpenAI Whisper + GPT-4o-mini** when `OPENAI_API_KEY` is set.
- **Zero-Duplicate Contact Management:** Automatically matches existing contacts by name and appends new interactions to their timeline.
- **Follow-Up Command Center:** Pending/Completed tabs, `+2d` Snooze, one-tap **Send Draft** (`mailto:`, `sms:`, `whatsapp`, `tel:`), and `.ics` calendar export.
- **Self-Hostable & Privacy-First:** Single SQLite file + Docker Compose support, plus configurable API server URL right inside the mobile app's Settings screen.

---

## Project Structure

```text
├── backend/                     # FastAPI REST API + SQLite + NLP Engine + Pytest
│   ├── app/
│   │   ├── main.py              # FastAPI app & health check
│   │   ├── nlp.py               # OpenAI Whisper/GPT + offline local NLP parser
│   │   ├── database.py          # SQLite schema & serializers
│   │   ├── auth.py              # PBKDF2 password hashing + JWT auth
│   │   └── routes/              # auth, voice, contacts, followups, dashboard
│   ├── tests/test_api.py        # End-to-end automated API tests
│   └── Dockerfile
├── mobile/                      # Expo React Native (iOS, Android & Web)
│   ├── app.json                 # iOS & Android permissions & bundle IDs
│   ├── eas.json                 # EAS Build profiles (APK, AAB, IPA)
│   ├── App.tsx                  # Bottom-tab navigator & auth gate
│   └── src/                     # Typed API client, screens, theme
├── .github/workflows/
│   ├── ci.yml                   # Automated pytest + TypeScript CI
│   └── release-mobile.yml       # Automated Android APK + Expo EAS iOS/Android builds
└── docker-compose.yml
```

---

## Quick Start (Local)

### 1. Start the Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Interactive API docs are live at `http://localhost:8000/docs`.

### 2. Start the Mobile App (iOS / Android / Web)
> Requires [Node.js 20+](https://nodejs.org/).
```bash
cd mobile
npm install
npm start
```
Scan the QR code with **Expo Go** on iOS or Android, or press `a` (Android), `i` (iOS), or `w` (Web).

---

## Publish to GitHub & Build iOS / Android Installers

### Step 1: Push to a Public GitHub Repository
```bash
git init
git add .
git commit -m "Initial release: EchoCRM full-stack Voice-to-Action Personal CRM"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/echocrm.git
git push -u origin main
```

### Step 2: Generate a Downloadable Android `.apk` Automatically (Free)
Push a version tag — GitHub Actions (`.github/workflows/release-mobile.yml`) will compile the native Android APK and attach it to your **GitHub Releases** page for direct download:
```bash
git tag v1.0.0
git push origin v1.0.0
```

### Step 3: Build & Distribute for iOS (`.ipa` / TestFlight / App Store) & Google Play (`.aab`)
1. Create a free [Expo account](https://expo.dev) and generate an access token (`EXPO_TOKEN`).
2. Add `EXPO_TOKEN` in your GitHub repo under **Settings → Secrets and variables → Actions**.
3. Run the **Build & Release iOS and Android** GitHub Action (or run locally: `cd mobile && npx eas-cli build --platform all --profile preview`).
4. For public **iOS App Store / TestFlight** distribution, connect your Apple Developer account during `eas build --platform ios --profile production` and `eas submit --platform ios`.

---

## License

MIT — see [LICENSE](./LICENSE).
