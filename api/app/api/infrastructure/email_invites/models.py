from enum import StrEnum


class AuthTokenType(StrEnum):
    INVITE = "invite"
    PASSWORD_RESET = "password_reset"
