"""Queue-management entry points for application views."""

from services.queue_service import (
    QUEUE_SETTINGS,
    assign_doctor,
    call_next,
    complete_token,
    create_token,
    expire_no_show_tokens,
    find_idle_doctors_with_waiting_patients,
    generate_token,
    get_token_by_id,
    get_all_tokens,
    get_queue,
    predict_waiting_time,
    skip_token,
    update_token,
)

__all__ = [
    "QUEUE_SETTINGS",
    "assign_doctor",
    "call_next",
    "complete_token",
    "create_token",
    "expire_no_show_tokens",
    "find_idle_doctors_with_waiting_patients",
    "generate_token",
    "get_token_by_id",
    "get_all_tokens",
    "get_queue",
    "predict_waiting_time",
    "skip_token",
    "update_token",
]
