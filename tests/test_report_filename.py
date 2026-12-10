import re
import shutil
import subprocess
import unittest

from reqtable.html_report import JS


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class ReportCopyFilenameTests(unittest.TestCase):
    def token(self, initials):
        functions = "".join(
            re.search(rf"function {name}\(.*?\n?\}}", JS).group(0)
            for name in ("validInitials", "filenameInitials")
        )
        script = (
            functions
            + "const s=JSON.parse(process.argv[1]);"
            + "console.log(JSON.stringify(validInitials(s)?filenameInitials(s):null));"
        )
        out = subprocess.run(
            ["node", "-e", script, "--", f'"{initials}"'],
            text=True,
            check=True,
            capture_output=True,
        ).stdout
        return out.strip()

    def test_initials_without_ascii_letters_or_digits_use_a_neutral_token(self):
        self.assertEqual(self.token("李明"), '"reviewer"')

    def test_ascii_initials_are_kept_in_the_token(self):
        self.assertEqual(self.token("AB"), '"AB"')

    def test_blank_initials_are_still_refused(self):
        self.assertEqual(self.token(""), "null")


if __name__ == "__main__":
    unittest.main()
