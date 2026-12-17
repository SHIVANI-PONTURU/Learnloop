"""Central configuration for LearnLoop."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    """Runtime configuration, loaded from env / .env with sensible defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="LEARNLOOP_",
        extra="ignore",
    )

    domain: str = "intro_python"
    mode: str = "individual"
    language: str = "python"

    provider: str = "bedrock"
    aws_region: str = Field(
        default="us-east-1",
        validation_alias=AliasChoices("LEARNLOOP_AWS_REGION", "AWS_REGION"),
    )

    model: str = "global.anthropic.claude-opus-4-6-v1"
    primary_backend: str = "bedrock"

    fallback_model: str = "global.anthropic.claude-sonnet-4-6"
    fallback_backend: str = "bedrock"

    max_tokens: int = 4096

    thinking: str = "off"
    effort: str = "high"

    sandbox: str = "docker"
    sandbox_image: str = "python:3.12-slim"
    sandbox_timeout_s: float = 5.0
    sandbox_memory: str = "256m"
    sandbox_cpus: str = "1.0"
    sandbox_pids: int = 128

    engine: str = "studio"
    bid_mode: str = "batched"
    bid_provider: str = "bid_model"
    bid_model: str = "global.anthropic.claude-sonnet-4-6"
    winner_polish: bool = False
    arbitration_mode: str = "rule"
    speak_threshold: float = 0.45
    step_cap: int = 8
    motivator_cooldown: int = 4
    max_session_llm_calls: int = 400

    database_url: str = "postgresql+psycopg://learnloop:learnloop@localhost:5432/learnloop"
    db_sqlite_fallback: bool = True
    require_auth: bool = True
    auth_session_ttl_hours: int = 336
    resend_api_key: str = ""
    mail_from: str = "LearnLoop <onboarding@resend.dev>"
    app_base_url: str = "http://127.0.0.1:8000"
    cookie_secure: bool = False

    deployment_env: str = "local"
    metrics_enabled: bool = False
    metrics_namespace: str = "LearnLoop"

    mutual_modelling: bool = True
    belief_step: float = 0.12
    belief_confidence_damping: float = 0.6

    memory_enabled: bool = True
    memory_sessions_in_context: int = 3
    memory_llm_summary: bool = True
    memory_summary_model: str = "google.gemma-3-12b-it"
    memory_summary_max_tokens: int = 220

    rails_enabled: bool = True
    planner_approval_gate: bool = True
    dismiss_turns: int = 6

    project_facilitation: bool = True
    project_min_discussion_turns: int = 3

    web_search_enabled: bool = True
    tavily_api_key: str = ""
    web_search_max_results: int = 5
    web_search_timeout_s: float = 8.0

    invite_ttl_hours: int = 336

    agentic_tests: bool = True
    agentic_test_cases: int = 4

    silence_rescue: bool = True
    solver_direct_answer: bool = True

    coordinator_facilitation: bool = True
    challenge_nudges: bool = True
    challenge_nudge_every: int = 4
    challenge_nudge_max: int = 2

    data_dir: Path = PROJECT_ROOT / "data"
    traces_dir: Path = PROJECT_ROOT / "data" / "traces"
    costs_dir: Path = PROJECT_ROOT / "data" / "costs"
    models_dir: Path = PROJECT_ROOT / "data" / "models"
    memory_dir: Path = PROJECT_ROOT / "data" / "memory"
    careers_dir: Path = PROJECT_ROOT / "data" / "careers"
    settings_dir: Path = PROJECT_ROOT / "data" / "settings"
    projects_dir: Path = PROJECT_ROOT / "data" / "projects"

    log_level: str = "INFO"

    def ensure_dirs(self) -> None:
        """Create runtime directories if they do not yet exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        self.costs_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.careers_dir.mkdir(parents=True, exist_ok=True)
        self.settings_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    """Return a freshly-loaded Settings instance."""
    return Settings()
