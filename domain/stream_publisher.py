from typing import Protocol


class StreamPublisher(Protocol):
    """Port que liga/desliga a publicacao do stream da camera."""

    def start(self) -> None:
        ...

    def stop(self) -> None:
        ...

    def is_active(self) -> bool:
        ...
