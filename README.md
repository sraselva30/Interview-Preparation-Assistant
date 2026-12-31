# AI Interview Preparation Assistant

A full-stack web application that helps students prepare for technical interviews by generating topic-specific theory and coding questions and providing instant AI-powered answer reviews.

## Features

- **5 Technical Topics:** Java, Python, SQL, HTML, and AI and Machine Learning.
- **Difficulty & Length Control:** Choose Easy, Medium, or Hard and 1–10 questions per session.
- **One Question at a Time:** Interactive practice flow with Submit and Skip options.
- **Hidden Model Answers:** Model answers and explanations stay hidden until you submit or skip.
- **Safe Code Evaluation:** Code answers are evaluated by static AI review only—user code is never executed.
- **Detailed Feedback:** Score out of 10, what was correct, what was missing, model answer, explanation, and improvement tips.
- **Session Summary & History Dashboard:** View total score, weak areas, topic averages, and resume or delete past sessions.
- **Resilient & Mobile-Friendly UI:** Loading indicators, empty-answer validation, automatic retries on transient AI timeouts, and a Retry button if an error occurs.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database:** SQLite
- **Frontend:** HTML, CSS, vanilla JavaScript
- **AI:** Google Gemini API (`google-genai` SDK)

## Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/sraselva30/Interview-Preparation-Assistant.git
cd Interview-Preparation-Assistant
```

### 2. Create and activate a virtual environment (recommended)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies
```powershell
python -m pip install -r requirements.txt
```

### 4. Configure environment variables
Copy `.env.example` to `.env` and add your Google Gemini API key:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_EVAL_MODEL=gemini-3.1-flash-lite
LLM_TIMEOUT_SECONDS=60
DATABASE_PATH=interview_prep.db
```

### 5. Run the application
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8088
```
Then open **http://127.0.0.1:8088** in your browser.
