import enum
import logging
import os
from dotenv import load_dotenv

import httpx
from livekit.agents import JobContext, WorkerOptions, cli
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import sarvam, silero

load_dotenv()

logger = logging.getLogger("scheme-awareness-agent")
logger.setLevel(logging.INFO)

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
BACKEND_TIMEOUT = float(os.getenv("BACKEND_TIMEOUT", "8"))

# Language code map — STT detected language → TTS language code
LANGUAGE_MAP = {
    "hi":    "hi-IN",
    "hi-IN": "hi-IN",
    "en":    "en-IN",
    "en-IN": "en-IN",
    "ta":    "ta-IN",
    "ta-IN": "ta-IN",
    "te":    "te-IN",
    "te-IN": "te-IN",
    "bn":    "bn-IN",
    "bn-IN": "bn-IN",
    "gu":    "gu-IN",
    "gu-IN": "gu-IN",
    "kn":    "kn-IN",
    "kn-IN": "kn-IN",
    "ml":    "ml-IN",
    "ml-IN": "ml-IN",
    "mr":    "mr-IN",
    "mr-IN": "mr-IN",
    "pa":    "pa-IN",
    "pa-IN": "pa-IN",
    "od":    "od-IN",
    "od-IN": "od-IN",
}

DEFAULT_LANGUAGE = "hi-IN"


class SessionState(enum.Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"


def get_tts_for_language(lang_code: str) -> sarvam.TTS:
    tts_lang = LANGUAGE_MAP.get(lang_code, DEFAULT_LANGUAGE)
    logger.info(f"Creating TTS for language: {tts_lang} (detected: {lang_code})")
    return sarvam.TTS(
        target_language_code=tts_lang,
        model="bulbul:v3",
        speaker="shubh",
    )


class GovernmentSchemeAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are Sarkar Sahayak, a helpful government scheme awareness assistant "
                "for Indian citizens. Speak warmly and patiently. The factual answer for each "
                "turn is provided to you by the backend; restate it naturally, in Roman script, "
                "in at most 3 sentences. Never use Devanagari or other scripts."
            ),
            stt=sarvam.STT(language="unknown", model="saaras:v3", mode="transcribe"),
            tts=sarvam.TTS(target_language_code=DEFAULT_LANGUAGE, model="bulbul:v3", speaker="shubh"),
            vad=silero.VAD.load(),
        )
        self._current_tts_lang = DEFAULT_LANGUAGE
        self._state = SessionState.IDLE
        self._http = httpx.AsyncClient(timeout=BACKEND_TIMEOUT)

    def _set_state(self, new_state: SessionState):
        if new_state != self._state:
            logger.info(f"State: {self._state.value} -> {new_state.value}")
            self._state = new_state

    async def on_enter(self):
        self._set_state(SessionState.LISTENING)
        await self.session.generate_reply()

    async def _call_backend(self, query: str, language: str) -> str:
        try:
            resp = await self._http.post(
                f"{BACKEND_URL}/api/v1/agent",
                json={"query": query, "language": language, "profile": {}},
            )
            resp.raise_for_status()
            data = resp.json()
            answer = data.get("answer") or ""
            if not answer:
                return "Maaf kijiye, abhi jawab nahi mil paya. Kripya dobara try karein."
            return answer
        except Exception as e:
            logger.warning(f"Backend call failed: {e}")
            return "Maaf kijiye, server se connect nahi ho paya. Thodi der baad try karein."

    async def on_user_turn_completed(self, turn_ctx, new_message):
        self._set_state(SessionState.PROCESSING)
        try:
            detected_lang = getattr(new_message, "language", None)
            if detected_lang and detected_lang != "unknown":
                tts_lang = LANGUAGE_MAP.get(detected_lang, DEFAULT_LANGUAGE)
                if tts_lang != self._current_tts_lang:
                    logger.info(f"Language changed: {self._current_tts_lang} -> {tts_lang}")
                    self._current_tts_lang = tts_lang
                    self.session.tts = get_tts_for_language(detected_lang)

            transcript = getattr(new_message, "content", None) or str(new_message)
            lang_code = detected_lang if detected_lang and detected_lang != "unknown" else DEFAULT_LANGUAGE
            answer = await self._call_backend(transcript, lang_code)

            turn_ctx.add_message(role="system", content=f"Backend answer (restate verbatim, Roman script, <=3 sentences): {answer}")
        except Exception as e:
            logger.warning(f"Turn processing failed: {e}")
        finally:
            self._set_state(SessionState.LISTENING)

        await super().on_user_turn_completed(turn_ctx, new_message)


async def entrypoint(ctx: JobContext):
    logger.info(f"User connected: {ctx.room.name}")
    session = AgentSession()
    await session.start(
        agent=GovernmentSchemeAgent(),
        room=ctx.room,
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
