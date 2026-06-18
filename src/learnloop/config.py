"""Central configuration for LearnLoop.

Every tunable lives here so each phase reads from one place. Values can be
overridden via a ``.env`` file or environment variables prefixed with
``LEARNLOOP_`` (see ``.env.example``).

The model runs on **Amazon Bedrock**. AWS credentials are NOT stored here — the
Bedrock SDK resolves them from the standard AWS chain (``AWS_ACCESS_KEY_ID`` /
``AWS_SECRET_ACCESS_KEY`` env vars or ``~/.aws/credentials``). Only the region is
read here, because the Bedrock SDK does not read it from ``~/.aws/config``.
"""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = two levels up from src/learnloop/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load .env file into os.environ so the AWS/Bedrock SDK can resolve credentials
load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    """Runtime configuration, loaded from env / .env with sensible defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="LEARNLOOP_",
        extra="ignore",
    )

    # --- Domain & mode (Phase 0 scope decisions) ---
    domain: str = "intro_python"
    mode: str = "individual"  # "individual" | "dyad"

    # --- Provider: Amazon Bedrock ---
    provider: str = "bedrock"
    # Region also honours a plain AWS_REGION so it matches your AWS setup.
    aws_region: str = Field(
        default="us-east-1",
        validation_alias=AliasChoices("LEARNLOOP_AWS_REGION", "AWS_REGION"),
    )

    # Primary model (tried first) and its Bedrock backend.
    #   backend "bedrock" -> legacy InvokeModel endpoint (global. IDs; broadly accessible)
    #   backend "mantle"  -> "Claude in Amazon Bedrock" endpoint (Opus 4.8/4.7/Fable).
    #                        NOTE: Opus 4.8 needs per-account AWS use-case approval. Until
    #                        granted, Opus 4.6 (legacy) is the main model; once approved set
    #                        model="anthropic.claude-opus-4-8" + primary_backend="mantle".
    model: str = "global.anthropic.claude-opus-4-6-v1"
    primary_backend: str = "bedrock"

    # Fallback model (tried if the primary call errors) and its backend.
    fallback_model: str = "global.anthropic.claude-sonnet-4-6"
    fallback_backend: str = "bedrock"

    max_tokens: int = 4096

    # Reasoning controls (used by the tutor from Phase 1; off for the Phase 0 probe).
    thinking: str = "off"   # "off" | "adaptive"
    effort: str = "high"    # when thinking == "adaptive": low|medium|high|xhigh|max

    # --- Sandbox (Phase 3) ---
    # "docker"     -> hardened, isolated container (the secure default; needs Docker running)
    # "subprocess" -> the Phase 1 host runner: NO isolation, dev-only escape hatch
    sandbox: str = "docker"
    sandbox_image: str = "python:3.12-slim"
    sandbox_timeout_s: float = 5.0
    sandbox_memory: str = "256m"
    sandbox_cpus: str = "1.0"
    sandbox_pids: int = 128

    # --- Studio / orchestration (Phase 4) ---
    engine: str = "studio"          # "baseline" (single tutor) | "studio" (six agents)
    bid_mode: str = "batched"       # "batched" (1 call) | "per_agent" (1 call/agent, ablation)
    bid_provider: str = "bid_model" # "bid_model" (cheaper Sonnet) | "primary" (Opus)
    bid_model: str = "global.anthropic.claude-sonnet-4-6"
    winner_polish: bool = False     # optional extra Opus pass to refine the winning draft
    arbitration_mode: str = "rule"  # "rule" (deterministic, logged) | "llm" (deferred)
    speak_threshold: float = 0.45
    step_cap: int = 8
    motivator_cooldown: int = 4     # turns between Motivator interventions
    max_session_llm_calls: int = 400  # hard budget kill-switch

    # --- Paths ---
    data_dir: Path = PROJECT_ROOT / "data"
    traces_dir: Path = PROJECT_ROOT / "data" / "traces"

    # --- Logging ---
    log_level: str = "INFO"

    def ensure_dirs(self) -> None:
        """Create runtime directories if they do not yet exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.traces_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    """Return a freshly-loaded Settings instance."""
    return Settings()
