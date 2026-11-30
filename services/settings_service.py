"""Single access point for database and environment-backed settings."""

import json
import os
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.default_settings import DEFAULT_SETTINGS
from database.models import AppSetting, SettingValueType


load_dotenv()


def _environment_key(key: str) -> str:
    return "APP_SETTING_" + key.upper().replace(".", "_").replace("-", "_")


def _parse(value: str, value_type: SettingValueType) -> Any:
    if value_type == SettingValueType.INTEGER:
        return int(value)
    if value_type == SettingValueType.BOOLEAN:
        return value.strip().lower() in {"1", "true", "yes", "on"}
    if value_type == SettingValueType.JSON:
        return json.loads(value)
    return value


def _serialise(value: Any, value_type: SettingValueType) -> str:
    if value_type == SettingValueType.JSON:
        return json.dumps(value, sort_keys=True)
    if value_type == SettingValueType.BOOLEAN:
        return "true" if bool(value) else "false"
    return str(value)


def ensure_default_settings(db: Session, commit: bool = False) -> None:
    """Insert missing seed defaults without overwriting admin changes."""
    changed = False
    for key, value, value_type, description in DEFAULT_SETTINGS:
        if db.scalar(select(AppSetting.id).where(AppSetting.key == key)) is None:
            db.add(AppSetting(key=key, value=value, value_type=value_type, description=description))
            changed = True
    if changed:
        db.flush()
        if commit:
            db.commit()


def get_setting(db: Session, key: str) -> Any:
    """Read one setting, preferring an explicit environment override."""
    environment_value = os.getenv(_environment_key(key))
    setting = db.scalar(select(AppSetting).where(AppSetting.key == key))
    if setting is None:
        ensure_default_settings(db)
        setting = db.scalar(select(AppSetting).where(AppSetting.key == key))
    if setting is None:
        if environment_value is None:
            raise KeyError(f"Application setting is not configured: {key}")
        return environment_value
    raw_value = environment_value if environment_value is not None else setting.value
    return _parse(raw_value, setting.value_type)


def get_setting_row(db: Session, key: str) -> AppSetting | None:
    ensure_default_settings(db)
    return db.scalar(select(AppSetting).where(AppSetting.key == key))


def get_all_settings(db: Session) -> list[AppSetting]:
    ensure_default_settings(db)
    return list(db.scalars(select(AppSetting).order_by(AppSetting.key)).all())


def set_setting(db: Session, key: str, value: Any, updated_by: int | None = None) -> AppSetting:
    """Update a setting while preserving its declared storage type."""
    setting = get_setting_row(db, key)
    if setting is None:
        raise ValueError(f"Unknown application setting: {key}")
    try:
        if setting.value_type == SettingValueType.INTEGER:
            value = int(value)
        elif setting.value_type == SettingValueType.BOOLEAN:
            if isinstance(value, str):
                value = value.strip().lower() in {"1", "true", "yes", "on"}
        elif setting.value_type == SettingValueType.JSON and isinstance(value, str):
            value = json.loads(value)
        setting.value = _serialise(value, setting.value_type)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid value for setting {key}") from exc
    setting.updated_by = updated_by
    try:
        db.commit()
        db.refresh(setting)
        return setting
    except IntegrityError as exc:
        db.rollback()
        raise ValueError(f"Setting {key} could not be saved") from exc


def get_environment_value(name: str, default: str | None = None) -> str | None:
    """Read an integration secret or connection value from the environment."""
    return os.getenv(name, default)


__all__ = [
    "ensure_default_settings",
    "get_all_settings",
    "get_environment_value",
    "get_setting",
    "get_setting_row",
    "set_setting",
]
