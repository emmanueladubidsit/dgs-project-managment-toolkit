"""One error type for the image-to-prompt services; the API turns it into the standard shape."""


class ImagePromptError(Exception):
    def __init__(self, message: str, code: str = "invalid_image", status: int = 400):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status
