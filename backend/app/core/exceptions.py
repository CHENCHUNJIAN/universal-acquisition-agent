from fastapi import HTTPException, status


class AppError(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def http_error(error: AppError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.message)
