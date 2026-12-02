"""챗봇이 만든 HTML을 노트에 넣기 전에 거른다. 허용한 태그와 속성만 남기고 나머지는 버린다."""
from html import escape
from html.parser import HTMLParser
import re

ALLOWED = {'p', 'br', 'hr', 'b', 'strong', 'i', 'em', 'u', 'code', 'pre', 'kbd', 'mark', 'sub', 'sup', 'ul', 'ol', 'li',
           'h3', 'h4', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'div', 'span', 'details', 'summary', 'dl', 'dt',
           'dd', 'blockquote', 'a'}
VOID = {'br', 'hr'}
DROP_WITH_CONTENT = {'script', 'style', 'iframe', 'object', 'embed', 'svg', 'math', 'template', 'noscript', 'form',
                     'textarea', 'select', 'title', 'head'}
CLASS = re.compile(r'^[A-Za-z0-9_ -]{1,80}$')
SAFE_HREF = re.compile(r'^(https?://|/|#|mailto:)', re.I)


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.open, self.dropping = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP_WITH_CONTENT:
            self.dropping += 1
        if self.dropping or tag not in ALLOWED:
            return
        kept = []
        for name, value in attrs:
            value = value or ''
            if name == 'class' and CLASS.match(value):
                kept.append(f' class="{escape(value)}"')
            elif name == 'href' and tag == 'a' and SAFE_HREF.match(value.strip()):
                kept.append(f' href="{escape(value.strip())}"')
            elif name in ('colspan', 'rowspan') and tag in ('td', 'th') and value.isdigit():
                kept.append(f' {name}="{value}"')
            elif name == 'open' and tag == 'details':
                kept.append(' open')
        self.out.append(f'<{tag}{"".join(kept)}>')
        if tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in DROP_WITH_CONTENT:
            self.dropping = max(0, self.dropping - 1)
            return
        if self.dropping or tag not in self.open:
            return
        while self.open:  # 안 닫힌 안쪽 태그까지 함께 닫는다
            inner = self.open.pop()
            self.out.append(f'</{inner}>')
            if inner == tag:
                break

    def handle_data(self, data):
        if not self.dropping:
            self.out.append(escape(data, quote=False))


def clean_html(html):
    cleaner = _Cleaner()
    cleaner.feed(html or '')
    cleaner.close()
    while cleaner.open:
        cleaner.out.append(f'</{cleaner.open.pop()}>')
    return ''.join(cleaner.out).strip()
