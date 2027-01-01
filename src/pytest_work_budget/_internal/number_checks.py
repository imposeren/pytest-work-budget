"""Checks of the numbers that a test writes."""


def check_whole_number(number: int, description: str, *, minimum: int) -> None:
    """Check a number that a test wrote.

    Args:
        number: The number. A test can write a `float` or another number here, against the type.
        description: What the number is, as the start of the error's sentence.
        minimum: The lowest number that is accepted.

    Raises:
        ValueError: The number is not an `int`, or it is too low.
    """
    if not isinstance(number, int) or number < minimum:
        raise ValueError(f"{description} must be a whole number (an int) of {minimum} or more, but got {number!r}.")
