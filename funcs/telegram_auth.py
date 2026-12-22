import hashlib
import hmac
import json
import os
import time
from urllib.parse import parse_qsl

DEFAULT_INIT_DATA_MAX_AGE_SECONDS = 3600
MAX_CLOCK_SKEW_SECONDS = 300


class TelegramAuthError(Exception):
    def __init__(self, detail: str, status_code: int = 401):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _unauthorized(detail: str) -> TelegramAuthError:
    return TelegramAuthError(detail=detail, status_code=401)


def _get_max_age_seconds(max_age_seconds: int | None) -> int:
    if max_age_seconds is not None:
        return max_age_seconds
    raw = os.getenv("INIT_DATA_MAX_AGE_SECONDS", str(DEFAULT_INIT_DATA_MAX_AGE_SECONDS))
    try:
        parsed = int(raw)
        return parsed if parsed > 0 else DEFAULT_INIT_DATA_MAX_AGE_SECONDS
    except ValueError:
        return DEFAULT_INIT_DATA_MAX_AGE_SECONDS


def validate_telegram_init_data(
    init_data: str,
    bot_token: str | None = None,
    max_age_seconds: int | None = None,
    now: int | None = None,
) -> dict:
    """Valida la firma HMAC-SHA256 y vigencia de initData de Telegram WebApp."""
    if not init_data or not init_data.strip():
        raise _unauthorized("initData requerido")

    token = (bot_token if bot_token is not None else os.getenv("BOT_TOKEN", "")).strip()
    if not token:
        raise TelegramAuthError(
            detail="BOT_TOKEN no configurado en el servidor",
            status_code=500,
        )

    pairs = parse_qsl(init_data, keep_blank_values=True)
    data = dict(pairs)

    received_hash = data.get("hash", "")
    if not received_hash:
        raise _unauthorized("Firma initData ausente")

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(pairs, key=lambda item: item[0]) if k != "hash"
    )
    secret_key = hmac.new(b"WebAppData", token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise _unauthorized("Firma initData inválida")

    raw_auth_date = data.get("auth_date")
    if not raw_auth_date:
        raise _unauthorized("auth_date ausente")
    try:
        auth_date = int(raw_auth_date)
    except ValueError:
        raise _unauthorized("auth_date inválido")

    current_time = int(time.time()) if now is None else now
    allowed_age = _get_max_age_seconds(max_age_seconds)
    if auth_date > current_time + MAX_CLOCK_SKEW_SECONDS:
        raise _unauthorized("auth_date en el futuro")
    if current_time - auth_date > allowed_age:
        raise _unauthorized("initData expirado")

    raw_user = data.get("user")
    if not raw_user:
        raise _unauthorized("Datos de usuario ausentes en initData")
    try:
        user = json.loads(raw_user)
    except json.JSONDecodeError:
        raise _unauthorized("Datos de usuario inválidos en initData")

    user_id = user.get("id") if isinstance(user, dict) else None
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        raise _unauthorized("ID de usuario inválido en initData")

    return {
        "user_id": user_id,
        "user": user,
        "auth_date": auth_date,
    }
