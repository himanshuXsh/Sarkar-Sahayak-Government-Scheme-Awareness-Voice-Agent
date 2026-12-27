# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Sarkar Sahayak is a Hindi/multilingual real-time voice agent that helps Indian citizens discover and understand government welfare schemes. Two entry points:

- `scheme_awareness_agent.py` — LiveKit voice agent: Sarvam STT/TTS + Groq LLaMA + Silero VAD over WebRTC.
- `app.py` — Streamlit text chat UI using the same Groq LLaMA backend (no voice pipeline).

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run voice agent (dev mode)
python scheme_awareness_agent.py dev

# Run Streamlit UI (new terminal)
streamlit run app.py
```

No test suite or linter is configured. Requires a `.env` (see README) with `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `SARVAM_API_KEY`, `GROQ_API_KEY`.

## Architecture

**Voice pipeline** (`scheme_awareness_agent.py`): `GovernmentSchemeAgent(Agent)` wires STT (Sarvam `saaras:v3`, language `unknown` for auto-detect), LLM (Groq `openai/gpt-oss-20b`), TTS (Sarvam `bulbul:v3`), and Silero VAD. On each user turn, `on_user_turn_completed` reads the detected language from the message and swaps `session.tts` via `get_tts_for_language` when it changes; `LANGUAGE_MAP` maps STT language codes to TTS language codes. The agent's instructions are a single large system prompt (Roman-script output only, max 3 sentences, scheme knowledge embedded).

**Text UI** (`app.py`): Streamlit app with multilingual `UI_TEXT` dict (hi-IN/en-IN/etc.), scheme cards, quick questions, and chat powered by Groq directly.

## Notes

- `backend/` and `frontend/` directories are empty placeholders.
- The README references LLaMA 3.3 70B and speaker "simran", but the code uses `openai/gpt-oss-20b` and speaker `shubh` — code is authoritative.
- Agent runs as a LiveKit worker; test voice via agents-playground.livekit.io after starting it.
