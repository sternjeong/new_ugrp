"""The screens follow docs/design-system/: its token values and its icon files are the ones the service ships.

docs/design-system/ is the design system (logo, app icon, loader, tokens). docs/product/DESIGN_GUIDE.md only explains why
the rules are what they are. A value changed in one place and not the other fails here.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = ROOT / 'docs' / 'design-system'
STATIC = ROOT / 'curri' / 'static'
SERVED_ICONS = ('favicon.svg', 'favicon-16.png', 'favicon-32.png', 'apple-touch-icon-180.png', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png')
MARK = 'M30.56 11.11H100M52.78 50H100M11.11 88.89H100'


def tokens(css):
    """{'light': {name: value}, 'dark': {name: value}} from every :root block of a stylesheet."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    found = {'light': {}, 'dark': {}}
    for selector, body in re.findall(r'(:root(?:\[data-theme=dark\])?)\s*\{([^}]*)\}', css):
        theme = 'dark' if 'dark' in selector else 'light'
        for name, value in re.findall(r'(--[\w-]+)\s*:\s*([^;]+);', body):
            found[theme][name] = ' '.join(value.split())
    return found


@unittest.skipUnless(SYSTEM.exists(), 'docs/design-system/이 없는 브랜치')
class DesignSystem(unittest.TestCase):
    def test_every_design_token_is_in_the_stylesheet_with_the_same_value(self):
        system, screen = tokens((SYSTEM / 'tokens.css').read_text(encoding='utf-8')), tokens((STATIC / 'styles.css').read_text(encoding='utf-8'))
        for theme in ('light', 'dark'):
            for name, value in system[theme].items():
                self.assertEqual(screen[theme].get(name), value, f'{name} ({theme}): styles.css와 docs/design-system/tokens.css가 달라요')

    def test_served_icons_are_the_design_system_files(self):
        for name in SERVED_ICONS:
            self.assertEqual((STATIC / 'brand' / name).read_bytes(), (SYSTEM / 'assets' / 'app-icon' / name).read_bytes(),
                             f'{name}: docs/design-system/assets/app-icon/의 파일을 curri/static/brand/로 복사하세요')

    def test_headers_draw_the_logo_as_the_logo_component_says(self):
        """Orange mark (the three bars) followed, with no space, by the name in the wordmark typeface."""
        css = (STATIC / 'styles.css').read_text(encoding='utf-8')
        self.assertRegex(css, r'\.brand-mark\s*\{[^}]*color:\s*var\(--orange\)')
        self.assertRegex(css, r'\.wordmark\s*\{[^}]*font-family:\s*var\(--font-wordmark\)')
        for page in ('index.html', 'journey/index.html'):
            html = (STATIC / page).read_text(encoding='utf-8')
            self.assertRegex(html, r'<svg class="brand-mark"[^>]*><path d="' + re.escape(MARK) + r'"[^>]*/></svg><b class="wordmark">3분커리</b>', page)


if __name__ == '__main__':
    unittest.main()
