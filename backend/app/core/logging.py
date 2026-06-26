import logging


class SecretMaskFilter(logging.Filter):
    secret_words = ("api_key", "authorization", "token", "password", "secret")

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        lowered = message.lower()
        if any(word in lowered for word in self.secret_words):
            record.msg = "[masked log message containing secret-like content]"
            record.args = ()
        return True


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger().addFilter(SecretMaskFilter())
