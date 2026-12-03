# Logo

3분커리 로고는 노란 마크 하나와 서체로 쓴 "3분커리" 글자를 가로로 나란히 놓은 조합이에요.

## 구성
- **마크**: 오른쪽 끝을 맞춘 둥근 선 세 줄(숫자 3). 파일은 `docs/design-system/assets/logo/mark.svg`. 선 굵기, 둥근 끝, 줄 간격, 길이 비율은 바꾸지 않아요.
- **글자**: "3분커리"를 Noto Sans KR 700, 자간 -0.03em으로 써요(`wordmark` 글자 스타일). 마크의 선으로 글자를 그리지 않아요. 굵기 800 이상은 "분"의 ㅂ 속이 막혀서 쓰지 않아요.

## 색
- 마크의 세 줄은 **어디서든 `orange` #F6A700**이에요. 밝은 바탕, 어두운 바탕, 머리글, 앱 아이콘 모두 같아요.
- 글자는 바탕을 따라 `text`(밝은 테마 #1F1E1C, 어두운 테마 #F1F0EE).
- 알아둘 점: 노랑은 흰 바탕에서 대비가 약해요(약 2:1). 로고는 옆의 글자로 읽히니 괜찮지만, 마크만 단독으로 흰 바탕에 놓을 때(파비콘 등)는 `surface`나 어두운 타일 위에 올려요.

## 크기와 간격 (글자 크기 = 1em 기준)
화면에 그려 보고 정한 값이에요(2026-12-02, 40px·20px·160px에서 확인).

- **마크 높이 0.76em, 너비 0.844em.** 글자 속 숫자 "3"의 높이와 같아요. 마크의 맨 위 줄은 "3"의 꼭대기에, 맨 아래 줄은 "3"의 바닥에 맞아서, 마크와 글자 "3"이 같은 높이의 숫자 두 개처럼 읽혀요.
- **마크 바닥 = 글자 바닥선.** 마크를 글줄 상자 가운데에 놓지 않고 글자의 바닥선(baseline)에 앉혀요. 가운데에 놓으면 한글 서체의 위아래 여백 때문에 마크가 글자보다 약 0.07em 떠 보여요. 바닥선에 맞추면 서체 파일이나 줄간격이 바뀌어도 위치가 흔들리지 않아요.
- **마크와 글자 사이 0.3em.** 눈에 보이는 틈이 마크 선 굵기의 약 2배예요. 0.25em은 붙어 보이고, 0.37em부터는 마크와 글자가 따로 놀아요.
- 머리글: 글자 20px(좁은 화면 19px). 16px까지는 읽히지만, 그보다 작게는 쓰지 않아요.

비교한 안: 한글 높이(0.93em)에 맞춘 마크는 글자보다 무거워 보여서 뺐어요.

## 만들어 쓰는 법 (HTML)
```html
<a class="brand" href="/" aria-label="3분커리 처음으로"><svg class="brand-mark" viewBox="0 0 111.11 100" aria-hidden="true"><path d="M30.56 11.11H100M52.78 50H100M11.11 88.89H100" fill="none" stroke="currentColor" stroke-width="22.22" stroke-linecap="round"/></svg><b class="wordmark">3분커리</b></a>
```
```css
.brand{display:inline-block;white-space:nowrap;font-size:20px;line-height:1;color:var(--text);text-decoration:none}
.brand-mark{display:inline-block;height:.76em;width:.844em;vertical-align:0;margin-right:.3em;color:var(--orange)}
.wordmark{font-family:var(--font-wordmark);font-weight:700;letter-spacing:-.03em}
```
- 마크와 글자 사이에 공백이나 줄바꿈을 넣지 않아요. 공백이 들어가면 간격이 0.3em보다 넓어져요.
- `.brand`를 flex로 만들고 `align-items:center`로 맞추지 않아요. 마크가 위로 떠요. 머리글이 flex라면 `.brand`는 그 안의 한 덩어리로 두고, 안쪽은 위 코드 그대로 써요.
- Noto Sans KR은 Google Fonts에서 `family=Noto+Sans+KR:wght@700&text=3분커리`로 네 글자만 불러오면 가벼워요.

## 하지 않을 것
- 마크를 글자색(검정·흰색)이나 accent로 칠하기.
- 마크의 선으로 "분커리"를 그리기.
- 마크를 글줄 가운데에 맞추기, 마크와 글자 사이를 붙이거나 세로로 쌓기(세로 조합은 아직 정하지 않았어요).
