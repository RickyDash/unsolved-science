"""Universal plugin-based Verifier Architecture for all 6 scientific domains."""
from verifiers.base import DomainVerifier, VerificationResult
from verifiers.registry import PLUGINS, resolve_plugin

__all__ = ["DomainVerifier", "VerificationResult", "PLUGINS", "resolve_plugin"]
