# AppIcon

앱 아이콘은 검은 둥근 사각형(타일) 위에 노란 마크를 놓은 것이에요. 휴대폰 홈 화면, 브라우저 탭, 북마크, 인스타그램 프로필처럼 로고 글자가 들어갈 수 없는 작은 정사각형 자리에 써요.

## 구성
- **타일**: `text` 색 #1F1E1C. 두 테마에서 같아요. 기존 심볼(2026-11-17)의 검은 타일을 그대로 이어받았어요. 노란 마크가 가장 또렷하게 보이는 바탕이에요(명암비 약 9:1).
- **모서리**: 한 변의 14%(512px에서 72px). iOS·안드로이드는 운영체제가 모서리를 직접 깎으니, 그쪽 파일은 모서리 없는 정사각형이에요.
- **마크**: `orange` #F6A700. 높이는 한 변의 56%.
- **위치**: 위아래는 가운데. 가로는 마크 너비의 4%만큼 왼쪽으로 옮겨요. 세 줄의 오른쪽 끝을 맞춰서 무게가 오른쪽에 쏠리기 때문이에요. 상자 가운데에 놓으면 오른쪽으로 치우쳐 보여요.

## 작은 크기
32px와 16px은 줄을 픽셀 칸에 맞춰 따로 그렸어요. 큰 그림을 줄이면 줄 가장자리가 반 픽셀에 걸려 흐려지기 때문이에요.
- 32px: 줄 굵기 4, 줄 사이 3, 줄 길이 16·12·20px. 오른쪽 끝을 맞추고 왼쪽 여백 5, 오른쪽 7.
- 16px: 줄 굵기 2, 줄 사이 2, 줄 길이 9·7·11px. 끝은 각지게(2px에서는 둥근 끝이 번져 보여요).

## 파일 (`docs/design-system/assets/app-icon/`)
| 파일 | 쓰는 곳 |
|---|---|
| `favicon.svg` | 브라우저 탭 아이콘(32px 칸으로 그린 것) |
| `favicon-16.png`, `favicon-32.png` | SVG 아이콘을 못 쓰는 브라우저 |
| `apple-touch-icon-180.png` | iPhone 홈 화면. 모서리 없는 정사각형 |
| `icon-192.png`, `icon-512.png` | 웹 앱 설치 아이콘(모서리 있음) |
| `icon-maskable-512.png` | 안드로이드. 운영체제가 원·둥근 사각형 등으로 자르므로 마크를 50%로 줄여 가운데 원(지름 80%) 안에 넣었어요 |
| `app-icon.svg` | 원본(512, 모서리 있음). 인스타그램 프로필, 발표 자료 |

## 넣는 법 (HTML `<head>`)
```html
<link rel="icon" href="/brand/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/brand/apple-touch-icon-180.png">
<link rel="manifest" href="/manifest.webmanifest">
```
웹 앱 매니페스트의 `icons`에는 `icon-192.png`, `icon-512.png`(purpose `any`)와 `icon-maskable-512.png`(purpose `maskable`)를 넣어요.

## 다시 만들기
저장소의 `tools/build_app_icon.py` 위쪽 숫자(마크 높이, 왼쪽 이동, 모서리)를 바꾸고 `python3 tools/build_app_icon.py --png`로 다시 만들어요.

## 하지 않을 것
- 타일을 흰색이나 포스텍 레드로 바꾸기. 노란 마크가 흐려지거나, 오뚜기 3분 카레의 노랑+빨강 배치를 떠올리게 해요.
- 타일 안에 "3분커리" 글자 넣기. 작은 크기에서 읽히지 않아요.
