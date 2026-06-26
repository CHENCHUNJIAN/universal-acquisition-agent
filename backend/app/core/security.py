from collections.abc import Mapping


MASKED = "********"


def mask_secret(value: str | None) -> str | None:
    if not value:
        return value
    if len(value) <= 4:
        return MASKED
    return f"{value[:2]}{MASKED}{value[-2:]}"


def mask_config(config: Mapping) -> dict:
    masked = {}
    secret_keys = ("key", "token", "secret", "password", "authorization")
    for key, value in config.items():
        if any(marker in key.lower() for marker in secret_keys):
            masked[key] = mask_secret(str(value)) if value is not None else None
        elif isinstance(value, Mapping):
            masked[key] = mask_config(value)
        else:
            masked[key] = value
    return masked
