from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)


class UserCreate(RegisterRequest):
    role: str = Field(pattern="^(ADMIN|OFFICER|RESPONDER|VIEWER)$")


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    role: str
    active: bool


class CameraCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=180)
    source_type: str = Field(default="UPLOAD", pattern="^(UPLOAD|RTSP)$")
    source_uri: str | None = Field(default=None, max_length=500)


class ZoneCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)
    x2: float = Field(ge=0, le=1)
    y2: float = Field(ge=0, le=1)


class VerifyRequest(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class SeverityRequest(BaseModel):
    severity: str = Field(pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    reason: str = Field(min_length=3, max_length=1000)


class StatusRequest(BaseModel):
    status: str = Field(pattern="^(RESPONDING|RESOLVED|CLOSED)$")
    note: str | None = Field(default=None, max_length=2000)


class AssignmentCreate(BaseModel):
    responder_id: int


class AssignmentUpdate(BaseModel):
    status: str = Field(pattern="^(ACKNOWLEDGED|DECLINED|RESPONDING|RESOLVED)$")
    note: str | None = Field(default=None, max_length=2000)


class NoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class DetectionSettings(BaseModel):
    detection_confidence: float = Field(ge=0.05, le=0.99)
    crowd_threshold: int = Field(ge=2, le=500)
    frame_interval: int = Field(ge=1, le=300)


class IncidentCreate(BaseModel):
    category: str = Field(pattern="^(FIRE|SMOKE|FIGHTING|FALL|CROWD|RESTRICTED_ENTRY|ACCIDENT|UNUSUAL_ACTIVITY|POTENTIAL_WEAPON|EXPLOSION)$")
    severity: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    description: str = Field(min_length=3, max_length=2000)
    location: str = Field(min_length=2, max_length=180)
