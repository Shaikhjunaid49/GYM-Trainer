# AI Real-time GYM Coach

A local Streamlit workout trainer that uses your webcam, MediaPipe Pose Landmarker, and the Groq API (with gTTS voice output) to count reps, track form accuracy, and give real-time coaching cues.

## Features
- **5 Exercises**: Squats, Push-ups, Biceps Curls (Dumbbell), Shoulder Press, and Lunges
- **Live Rep & Form Tracking**: Angle and posture checks drawn directly on the webcam feed
- **AI Voice Coach**: Real-time coaching cues via Groq (`llama-3.3-70b-versatile`) + `gTTS` audio, with automatic static fallbacks if no API key is set
- **Workout History**: Local SQLite database (`data/gym.db`) tracking sessions, reps, and form accuracy per user

## Setup (Windows PowerShell)

1. **Create and activate a virtual environment** *(recommended)*:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Add your Groq API key**:
   Copy `.env.example` to `.env` and add your key:
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env`:
   ```env
   GROQ_API_KEY=your_actual_groq_api_key
   ```
   *(Optional fallback)* You can also place `GROQ_API_KEY = "your_actual_groq_api_key"` inside `.streamlit/secrets.toml`. The app checks `.env` / environment variables first, then `st.secrets`.

## Run the App

```powershell
.\.venv\Scripts\streamlit.exe run main.py
```
*(Or activate `.venv` first and run `streamlit run main.py`.)*
