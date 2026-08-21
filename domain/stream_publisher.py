from typing import Protocol


class StreamPublisher(Protocol):
    """Port que liga/desliga a publicacao do stream da camera."""

    def start(self) -> None:
        ...

    def stop(self) -> None:
        ...

    def is_active(self) -> bool:
        ...

    def ensure_active(self) -> None:
        """Verifica se o stream ainda chega ao servidor e religa se caiu."""
        ...
