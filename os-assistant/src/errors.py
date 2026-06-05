from __future__ import annotations


class RAGError(Exception):
    """Base exception for the teaching assistant pipeline."""


class StrictModeUnavailableError(RAGError):
    """Raised when a required model-backed capability is unavailable in strict mode."""


class SessionNotFoundError(RAGError):
    """Raised when a requested session does not exist."""


class InsufficientEvidenceError(RAGError):
    """Raised when retrieval returns weak or missing evidence in strict mode."""


class ConfigurationError(RAGError):
    """Raised when required configuration or source roots are missing."""
