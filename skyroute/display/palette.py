"""Map colour names to 24-bit ANSI escape sequences."""

RGB = tuple[int, int, int]

KNOWN: dict[str, RGB] = {
    "red": (230, 60, 60),
    "darkred": (150, 20, 20),
    "crimson": (220, 20, 60),
    "maroon": (128, 30, 40),
    "orange": (255, 150, 30),
    "gold": (255, 200, 0),
    "yellow": (245, 230, 70),
    "lime": (150, 240, 60),
    "green": (60, 190, 90),
    "cyan": (50, 210, 220),
    "blue": (70, 120, 240),
    "purple": (150, 80, 200),
    "violet": (200, 120, 240),
    "magenta": (230, 70, 200),
    "brown": (160, 100, 50),
    "gray": (150, 150, 150),
    "grey": (150, 150, 150),
    "white": (240, 240, 240),
    # pure black would vanish on a dark terminal
    "black": (90, 90, 90),
}

SPARE: tuple[RGB, ...] = (
    (240, 130, 130), (130, 200, 240), (200, 230, 120),
    (240, 190, 110), (180, 140, 230), (110, 220, 180),
)

RAINBOW: tuple[RGB, ...] = (
    (230, 60, 60), (255, 150, 30), (245, 230, 70),
    (60, 190, 90), (70, 120, 240), (150, 80, 200),
)

RESET = "\033[0m"


class Palette:
    """Colour text with the colour names found in map files.

    The subject accepts any single word as a colour, so names missing
    from the table still get a stable colour picked from their letters
    instead of none at all. ``rainbow`` paints each letter differently.
    With ``enabled`` set to False every method returns the text as is,
    for pipes and plain terminals.
    """

    def __init__(self, enabled: bool = True) -> None:
        """Choose whether escape sequences are written at all.

        Args:
            enabled: False to never colour anything.
        """
        self.enabled = enabled

    @staticmethod
    def rgb(name: str) -> RGB:
        """Return the colour used for ``name``.

        Args:
            name: Colour name from a map file.
        """
        key = name.lower()
        if key in KNOWN:
            return KNOWN[key]
        return SPARE[sum(ord(letter) for letter in key) % len(SPARE)]

    def paint(self, text: str, color: str | None, bold: bool = False) -> str:
        """Wrap ``text`` in the escape sequence of ``color``.

        Args:
            text: Text to colour.
            color: Colour name, or None to leave the text plain.
            bold: Also make the text bold.

        Returns:
            The coloured text.
        """
        if not self.enabled or color is None:
            return text
        if color.lower() == "rainbow":
            return "".join(
                self._wrap(letter, RAINBOW[index % len(RAINBOW)], bold)
                for index, letter in enumerate(text)
            )
        return self._wrap(text, self.rgb(color), bold)

    @staticmethod
    def _wrap(text: str, rgb: RGB, bold: bool) -> str:
        """Put one foreground colour escape around ``text``."""
        red, green, blue = rgb
        weight = "1;" if bold else ""
        return f"\033[{weight}38;2;{red};{green};{blue}m{text}{RESET}"
