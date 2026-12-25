from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env", override=False)

TTS_MODEL_PUBLIC_LABEL = "Sarvam's latest TTS model"


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    data_dir: Path
    db_path: Path
    audio_dir: Path
    presets_path: Path
    frontend_dist_dir: Path
    sarvam_tts_speaker_default: str
    daily_credit_cap: float
    total_credit_cap: float
    rate_limit_per_min: int
    session_cap: int
    app_version: str

    @property
    def sarvam_api_key(self) -> str:
        return os.environ.get("SARVAM_API_KEY", "").strip()

    @property
    def sarvam_tts_model(self) -> str:
        return os.environ.get("SARVAM_TTS_MODEL", "").strip()

    @property
    def has_api_key(self) -> bool:
        return bool(self.sarvam_api_key)

    @property
    def has_tts_model(self) -> bool:
        return bool(self.sarvam_tts_model)

    def env_presence(self) -> dict[str, str]:
        return {
            "SARVAM_API_KEY": "present" if self.has_api_key else "missing",
            "SARVAM_TTS_MODEL": "present" if self.has_tts_model else "missing",
            "SARVAM_TTS_SPEAKER_DEFAULT": "present" if bool(self.sarvam_tts_speaker_default) else "missing",
        }


def load_settings() -> Settings:
    raw_data = os.environ.get("VAANIOPS_DATA_DIR", "data")
    data_dir = Path(raw_data) if Path(raw_data).is_absolute() else REPO_ROOT / raw_data
    return Settings(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        db_path=data_dir / "vaaniops.db",
        audio_dir=data_dir / "audio",
        presets_path=REPO_ROOT / "presets" / "presets.json",
        frontend_dist_dir=REPO_ROOT / "frontend" / "dist",
        sarvam_tts_speaker_default=os.environ.get("SARVAM_TTS_SPEAKER_DEFAULT", "aparna_hi_customer").strip(),
        daily_credit_cap=float(os.environ.get("VAANIOPS_DAILY_CREDIT_CAP", "150")),
        total_credit_cap=float(os.environ.get("VAANIOPS_TOTAL_CREDIT_CAP", "900")),
        rate_limit_per_min=int(os.environ.get("VAANIOPS_RATE_LIMIT_PER_MIN", "12")),
        session_cap=int(os.environ.get("VAANIOPS_SESSION_CAP", "30")),
        app_version=os.environ.get("VAANIOPS_APP_VERSION", "day1-dev"),
    )


settings = load_settings()
