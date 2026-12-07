"""Configuration: settings from .env, the system prompt and the approval policy."""

from backend.config.approval_policy import APPROVAL_POLICY
from backend.config.prompts import SYSTEM_PROMPT
from backend.config.settings import ROOT, Settings, settings

__all__ = ["APPROVAL_POLICY", "ROOT", "SYSTEM_PROMPT", "Settings", "settings"]
