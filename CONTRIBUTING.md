# Contributing to EchoCRM

Thank you for your interest in contributing to EchoCRM!

## Development Setup

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run tests:
```bash
PYTHONPATH=. pytest -v
```

### 2. Mobile App (Expo React Native — iOS, Android & Web)
```bash
cd mobile
npm install
npm start
```

## Pull Requests
1. Fork the repository and create a feature branch (`git checkout -b feat/my-feature`).
2. Add or update tests in `backend/tests/` and ensure `npm run typecheck` passes in `mobile/`.
3. Open a pull request with a clear description of the change.
