"""Errors that cross module boundaries.

Two layers:
- Transport errors, raised by ONE attempt (llm_api.send_chat, the HTTP call in ski_api_client):
  RateLimited, ServerError, CallTimeout. Only the retry loops catch these.
- Give-up errors, raised after the retry loop (gateway/ or tools/) stopped trying: LlmUnavailable, ToolError.
  Handlers catch these and fall back; they never see a transport error.
"""
from __future__ import annotations

from typing import Optional


class TransientError(Exception):
    """One attempt failed in a way worth retrying. retry_after_s is the server's hint, if it gave one."""
    retry_after_s: Optional[float] = None


class RateLimited(TransientError):
    def __init__(self, retry_after_s: Optional[float] = None):
        super().__init__(f"429, retry after {retry_after_s}")
        self.retry_after_s = retry_after_s


class ServerError(TransientError):
    def __init__(self, status: int, retry_after_s: Optional[float] = None):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.retry_after_s = retry_after_s


class CallTimeout(TransientError):
    pass


class LlmUnavailable(Exception):
    """No model text for this call. reason goes to fallback_reason:
    circuit_open | llm_timeout | rate_limited | llm_error | deadline"""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ToolError(Exception):
    """A tool gave up. reason: timeout | rate_limited | server_error | bad_args | deadline"""

    def __init__(self, tool: str, reason: str):
        super().__init__(f"{tool}: {reason}")
        self.tool = tool
        self.reason = reason
