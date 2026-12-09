import re
import unittest
from typing import NamedTuple

from reqtable.theme import BASE, TOKENS


def palettes():
    light, dark = TOKENS.split("@media(prefers-color-scheme:dark)")
    return {
        scheme: dict(re.findall(r"--(\w+):(#[0-9a-fA-F]{3,6})\b", block))
        for scheme, block in (("light", light), ("dark", dark))
    }


def luminance(color):
    if len(color) == 4:
        color = "#" + "".join(c * 2 for c in color[1:])
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Pair(NamedTuple):
    foreground: str
    backgrounds: tuple
    minimum: float
    draws: str


PAIRS = [
    Pair("placeholder", ("panel",), 4.5, "placeholder text, inputs are var(--panel)"),
    Pair("border", ("panel", "bg"), 3.0, "input and button borders (WCAG 1.4.11)"),
]


class ThemeContrastTests(unittest.TestCase):
    def test_base_draws_controls_from_these_tokens(self):
        self.assertIn("background:var(--panel)", BASE)
        self.assertIn("border:1px solid var(--border)", BASE)

    def test_tokens_meet_wcag_2_1_contrast(self):
        for scheme, tokens in palettes().items():
            for foreground, backgrounds, minimum, draws in PAIRS:
                for background in backgrounds:
                    with self.subTest(
                        scheme=scheme, pair=f"{foreground} on {background}"
                    ):
                        ratio = contrast(tokens[foreground], tokens[background])
                        self.assertGreaterEqual(
                            ratio,
                            minimum,
                            f"{draws}: {tokens[foreground]} on {tokens[background]} is {ratio:.2f}:1",
                        )


if __name__ == "__main__":
    unittest.main()
