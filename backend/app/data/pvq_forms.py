"""제공된 원본만 식별하는 내부 검토용 형식 레지스트리."""

SOURCES = {
    "en": {
        "path": "docs/references/schwartz/pvq-rr-en.docx",
        "sha256": "12cc29890d4576dcae7b1b963988b9af0018d5fae4c9964feb2685f910680235",
        "form_ids": ("pvq-rr-en-male", "pvq-rr-en-female"),
    },
    "ko": {
        "path": "docs/references/schwartz/pvq-rr-ko.docx",
        "sha256": "7db0cd95e308780655441f944c5b68f404e1d120b35fe767203e1027973f25b9",
        "form_ids": ("pvq-rr-ko-male-2014", "pvq-rr-ko-female-2014"),
    },
}

FORMS = {
    form_id: {"language": language, "source_sha256": source["sha256"]}
    for language, source in SOURCES.items()
    for form_id in source["form_ids"]
}
