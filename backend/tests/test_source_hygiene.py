import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ['backend/services', 'backend/scripts', 'backend/tests', 'review', 'renderer/src']
SUFFIXES = {'.py', '.js', '.ts', '.tsx', '.html', '.css', '.md'}


class SourceHygieneTests(unittest.TestCase):
    def test_no_control_characters_in_source(self):
        """A regex "\\b" written through the wrong kind of string becomes a backspace and silently never matches."""
        bad = []
        for folder in FOLDERS:
            for path in (ROOT/folder).rglob('*'):
                if path.suffix in SUFFIXES and path.is_file() and 'node_modules' not in path.parts:
                    text = path.read_text(encoding='utf-8', errors='replace')
                    for number, line in enumerate(text.splitlines(), 1):
                        if any(ord(c) < 32 and c not in '\t\r' for c in line):
                            bad.append(f'{path.relative_to(ROOT)}:{number}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
