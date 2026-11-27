"""Service entry points for patient queue management."""

from crud.queue import (
    create_token,
    get_token_by_id,
    get_all_tokens,
    update_token,
)

__all__ = [
    "create_token",
    "get_token_by_id",
    "get_all_tokens",
    "update_token",
]