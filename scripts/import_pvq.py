"""제공된 DOCX 원본에서 내부 검토용 카탈로그를 재현 가능하게 추출한다."""

import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from backend.app.data.pvq_forms import SOURCES


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed/assessments/pvq_rr.json"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _text(element: ET.Element) -> str:
    # 떠 있는 반복 머리글의 텍스트는 문항 본문이 아니다.
    if element.tag in (W + "txbxContent", W + "pict", W + "drawing"):
        return ""
    if element.tag == W + "t":
        return element.text or ""
    if element.tag in (W + "tab", W + "br", W + "cr"):
        return " "
    text = "".join(_text(child) for child in element)
    return text + ("\n" if element.tag == W + "p" else "")


def _normalize(text: str) -> str:
    return " ".join(text.split())


def build_catalog(*, root: Path = ROOT) -> dict:
    forms = []
    for language, source in SOURCES.items():
        path = root / source["path"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != source["sha256"]:
            raise ValueError(f"원본 해시가 다릅니다. 새 버전으로 검토하세요: {path.name}")
        with ZipFile(path) as archive:
            body = ET.fromstring(archive.read("word/document.xml")).find(W + "body")
        tables = body.findall(W + "tbl")
        if len(tables) != 2:
            raise ValueError(f"남성형/여성형 표 2개가 필요합니다: {path.name}")

        title = None
        instructions = []
        table_index = 0
        for child in body:
            if child.tag == W + "p":
                text = _normalize(_text(child))
                if text.startswith("PVQ-R"):
                    title, instructions = text, []
                elif title and text:
                    instructions.append(text)
            elif child.tag == W + "tbl":
                rows = child.findall(W + "tr")
                if len(rows) != 58 or not title or not instructions:
                    raise ValueError(f"표의 문항 수 또는 시행 안내를 확인하세요: {path.name}")
                labels = [
                    _normalize(_text(cell))
                    for cell in rows[0].findall(W + "tc")
                    if _normalize(_text(cell))
                ]
                if len(labels) != 6:
                    raise ValueError(f"응답 선택지 6개가 필요합니다: {path.name}")
                items = []
                for item_id, row in enumerate(rows[1:], 1):
                    cell = row.find(W + "tc")
                    raw_text = _text(cell).strip()
                    if not raw_text:
                        raise ValueError(f"문항 {item_id}가 비어 있습니다: {path.name}")
                    items.append({"id": item_id, "source_text": raw_text, "text": _normalize(raw_text)})
                forms.append({
                    "id": source["form_ids"][table_index],
                    "language": language,
                    "portrait_form": ("male", "female")[table_index],
                    "source_path": source["path"],
                    "source_sha256": digest,
                    "source_title": title,
                    "instructions": " ".join(instructions),
                    "response_options": [
                        {"value": index, "label": label}
                        for index, label in enumerate(labels, 1)
                    ],
                    "items": items,
                })
                title, instructions = None, []
                table_index += 1
    return {
        "schema_version": "pvq-catalog-v1",
        "use_status": "internal_review",
        "text_policy": "배치 공백만 정규화; 떠 있는 머리글 제외; 원문 오탈자 보존",
        "forms": forms,
    }


if __name__ == "__main__":
    catalog = build_catalog()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)}: {len(catalog['forms'])}개 형식, 총 228문항")
