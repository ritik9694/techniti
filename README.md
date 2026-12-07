# TechNiti India — Next-Generation Exam Preparation & Learning Ecosystem

**Tagline:** *Learn Smart. Stay Ahead.*

A full-stack EdTech platform built with **React 18 + Vite + Tailwind CSS + Three.js** on the frontend and **Python Flask + PostgreSQL + JWT RBAC** on the backend.

## Project Structure

```text
techniti/
├── index.html
├── package.json
├── vite.config.js
├── tailwind.config.js
├── postcss.config.js
├── .env.example
├── build_zip.py
├── src/
│   ├── main.jsx
│   ├── index.css
│   ├── App.jsx
│   └── services/
│       └── api.js
└── backend/
    ├── app.py
    ├── requirements.txt
    └── .env.example
```

## Quick Start (Local Development)

### 1. Start the Python Flask Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```
- Backend runs on `http://localhost:5000` (auto-creates tables and seeds default Admin `admin@technitiindia.in` / `Admin@2026`).

### 2. Start the React Frontend
```bash
# In a new terminal from the project root
npm install
cp .env.example .env
npm run dev
```
- Frontend runs on `http://localhost:5173`.

### 3. Build ZIP Archive Locally
```bash
python build_zip.py
```
Generates `techniti-india-fullstack.zip` cleanly.