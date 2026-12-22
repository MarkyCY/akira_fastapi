import hashlib
import hmac
import json
import unittest
from urllib.parse import urlencode

from funcs.telegram_auth import TelegramAuthError, validate_telegram_init_data

TEST_BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def build_signed_init_data(
    user_id: int = 873919300,
    auth_date: int = 1700000000,
    bot_token: str = TEST_BOT_TOKEN,
    extra_user_fields: dict | None = None,
) -> str:
    user_payload = {"id": user_id, "first_name": "Test", "username": "testuser"}
    if extra_user_fields:
        user_payload.update(extra_user_fields)

    params = {
        "auth_date": str(auth_date),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps(user_payload, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    params["hash"] = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return urlencode(params)


class TestTelegramInitDataValidation(unittest.TestCase):
    def test_valid_init_data_returns_user_id(self):
        now = 1700000100
        init_data = build_signed_init_data(user_id=873919300, auth_date=1700000000)

        result = validate_telegram_init_data(
            init_data, bot_token=TEST_BOT_TOKEN, max_age_seconds=3600, now=now
        )
        self.assertEqual(result["user_id"], 873919300)
        self.assertEqual(result["auth_date"], 1700000000)

    def test_rejects_tampered_user_id(self):
        now = 1700000100
        init_data = build_signed_init_data(user_id=873919300, auth_date=1700000000)
        tampered = init_data.replace("873919300", "999999999")

        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                tampered, bot_token=TEST_BOT_TOKEN, max_age_seconds=3600, now=now
            )
        self.assertEqual(ctx.exception.status_code, 401)

    def test_rejects_wrong_bot_token(self):
        now = 1700000100
        init_data = build_signed_init_data(
            user_id=873919300, auth_date=1700000000, bot_token="wrong-token"
        )

        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                init_data, bot_token=TEST_BOT_TOKEN, max_age_seconds=3600, now=now
            )
        self.assertEqual(ctx.exception.status_code, 401)

    def test_rejects_expired_auth_date(self):
        now = 1700003601
        init_data = build_signed_init_data(user_id=873919300, auth_date=1700000000)

        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                init_data, bot_token=TEST_BOT_TOKEN, max_age_seconds=3600, now=now
            )
        self.assertEqual(ctx.exception.status_code, 401)

    def test_rejects_future_auth_date(self):
        now = 1700000000
        init_data = build_signed_init_data(user_id=873919300, auth_date=1700000360)

        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                init_data, bot_token=TEST_BOT_TOKEN, max_age_seconds=3600, now=now
            )
        self.assertEqual(ctx.exception.status_code, 401)

    def test_rejects_missing_hash(self):
        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                "auth_date=1700000000&user=%7B%22id%22%3A123%7D",
                bot_token=TEST_BOT_TOKEN,
                max_age_seconds=3600,
                now=1700000010,
            )
        self.assertEqual(ctx.exception.status_code, 401)

    def test_fails_closed_without_bot_token(self):
        init_data = build_signed_init_data(user_id=873919300, auth_date=1700000000)
        with self.assertRaises(TelegramAuthError) as ctx:
            validate_telegram_init_data(
                init_data, bot_token="", max_age_seconds=3600, now=1700000010
            )
        self.assertEqual(ctx.exception.status_code, 500)


if __name__ == "__main__":
    unittest.main()
