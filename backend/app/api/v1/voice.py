from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(prefix="/api/v1", tags=["voice"])


class VoiceTokenRequest(BaseModel):
    room_name: str
    participant_name: str
    participant_identity: str | None = None


class VoiceTokenResponse(BaseModel):
    token: str
    url: str


@router.post("/voice/token", response_model=VoiceTokenResponse)
async def voice_token(body: VoiceTokenRequest):
    settings = get_settings()
    if not (settings.LIVEKIT_URL and settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET):
        raise HTTPException(status_code=503, detail="LiveKit not configured")

    from livekit.api import AccessToken, VideoGrants

    identity = body.participant_identity or body.participant_name
    grant = VideoGrants(room_join=True, room=body.room_name)
    token = (
        AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(body.participant_name)
        .with_grants(grant)
        .to_jwt()
    )
    return VoiceTokenResponse(token=token, url=settings.LIVEKIT_URL)
