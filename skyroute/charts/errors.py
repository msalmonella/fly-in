"""Errors raised while reading a map file."""


class ChartError(Exception):
    """A map file line could not be understood.

    Attributes:
        line_no: 1-based number of the faulty line.
        reason: Human readable cause of the error.
    """

    def __init__(self, line_no: int, reason: str) -> None:
        """Build the error and its message.

        Args:
            line_no: 1-based number of the faulty line.
            reason: Human readable cause of the error.
        """
        super().__init__(f"line {line_no}: {reason}")
        self.line_no = line_no
        self.reason = reason
