"""3분커리 앱 아이콘을 만든다.

SVG는 이 파일만으로 만들어진다. PNG는 Playwright와 Chrome이 있을 때 SVG를 그려서 저장한다.
    python3 tools/build_app_icon.py            # SVG만
    python3 tools/build_app_icon.py --png      # SVG와 PNG (pip install playwright 필요)
규칙은 docs/design-system/components/AppIcon/README.md에 있다.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs/design-system/assets/app-icon"
INK = "#1f1e1c"      # 타일: text 토큰
ORANGE = "#f6a700"   # 마크: orange 토큰
MARK = "M30.56 11.11H100M52.78 50H100M11.11 88.89H100"  # viewBox 0 0 111.11 100

TILE_RADIUS = 72 / 512  # 모서리: 한 변의 14%
MARK_HEIGHT = 0.56      # 큰 아이콘: 마크 높이 = 한 변의 56%
MASKABLE_HEIGHT = 0.50  # 안드로이드 마스크용: 가운데 원(지름 80%) 안에 들어가게
SHIFT = 0.04            # 마크 너비의 4%만큼 왼쪽으로(오른쪽 끝을 맞춘 줄 때문에 무게가 오른쪽에 쏠림)


def vector(size, height, rounded):
    mh = size * height
    mw = mh * 1.1111
    x = (size - mw) / 2 - SHIFT * mw
    y = (size - mh) / 2
    k = mh / 100
    rx = f' rx="{size * TILE_RADIUS:g}"' if rounded else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">'
        f'<title>3분커리</title><rect width="{size}" height="{size}"{rx} fill="{INK}"/>'
        f'<path transform="translate({x:.2f} {y:.2f}) scale({k:.4f})" d="{MARK}" fill="none" '
        f'stroke="{ORANGE}" stroke-width="22.22" stroke-linecap="round"/></svg>\n'
    )


def pixel(size, bars, rx_tile):
    """작은 크기용: 줄을 픽셀 칸에 맞춰 흐리지 않게 그린다. bars = (x, y, 길이) 목록, 줄 굵기는 bars[0][3]."""
    rects = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{t}" rx="{t / 2 if t > 2 else 0:g}" fill="{ORANGE}"/>'
        for x, y, w, t in bars
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">'
        f'<title>3분커리</title><rect width="{size}" height="{size}" rx="{rx_tile}" fill="{INK}"/>{rects}</svg>\n'
    )


# 32px 칸: 줄 굵기 4, 사이 3(마크 비율 22:17에 가장 가까운 정수), 길이 16·12·20
FAVICON_32 = pixel(32, [(9, 7, 16, 4), (13, 14, 12, 4), (5, 21, 20, 4)], 4.5)
# 16px 칸: 줄 굵기 2, 사이 2, 길이 9·7·11
FAVICON_16 = pixel(16, [(4, 3, 9, 2), (6, 7, 7, 2), (2, 11, 11, 2)], 2)

FILES = {
    "app-icon.svg": vector(512, MARK_HEIGHT, True),
    "app-icon-square.svg": vector(512, MARK_HEIGHT, False),
    "app-icon-maskable.svg": vector(512, MASKABLE_HEIGHT, False),
    "favicon.svg": FAVICON_32,
    "favicon-16.svg": FAVICON_16,
}
PNGS = [  # (만들 파일, 원본 SVG, 크기)
    ("favicon-16.png", "favicon-16.svg", 16),
    ("favicon-32.png", "favicon.svg", 32),
    ("apple-touch-icon-180.png", "app-icon-square.svg", 180),
    ("icon-192.png", "app-icon.svg", 192),
    ("icon-512.png", "app-icon.svg", 512),
    ("icon-maskable-512.png", "app-icon-maskable.svg", 512),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in FILES.items():
        (OUT / name).write_text(text, encoding="utf-8")
    if "--png" not in sys.argv:
        return
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        exe = next((c for c in ("/usr/bin/google-chrome", "/usr/bin/chromium") if Path(c).exists()), None)
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        for out, src, size in PNGS:
            page = browser.new_page(viewport={"width": size, "height": size})
            svg = (OUT / src).read_text(encoding="utf-8").replace(
                "<svg ", f'<svg style="display:block;width:{size}px;height:{size}px" ', 1
            )
            page.set_content(f'<body style="margin:0;background:transparent">{svg}</body>')
            page.screenshot(path=str(OUT / out), omit_background=True,
                            clip={"x": 0, "y": 0, "width": size, "height": size})
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
