"""An answer from the company documents (work item C7, feature F9).

The sections that app/ask/docs.py finds are quoted word for word, with the document and the
section named. The model writes nothing here, so a date or a percentage in the answer is
the document's own. Only the best section is quoted; the others are named as "see also".
"""

from __future__ import annotations

from app.ask import docs
from app.share import wording
from app.share.wording import say

FICTIONAL = "tài liệu giả lập"  # every document in kb/ is fictional


def document_answer(question: str) -> dict | None:
    """The Answer for a question about the documents, or None when no section matches."""
    hits = docs.search(question)
    if not hits:
        return None
    best = hits[0].section
    prose, table = split_table(best.text)
    # The documents are Vietnamese: an English answer says so, and quotes them as written.
    head = say(
        f"Theo {_named(best)} ({FICTIONAL})",
        f"From {_named(best)} (fictional document, in Vietnamese)",
    )
    if table and prose:
        below = say("Bảng của mục này ở bên dưới.", "The section's table is below.")
        text = f"{head}:\n{prose}\n{below}"
    elif table:
        text = f"{head}: {say('bảng ở bên dưới', 'the table is below')}."
    else:
        text = f"{head}:\n{prose}"
    others = [h.section for h in hits[1:]]
    if others:
        also = "; ".join(_named(s, short=s.document == best.document) for s in others)
        text += f"\n{say('Xem thêm', 'See also')}: {also}."
    return {
        "status": "answered",
        "understood": None,
        "text": text,
        "chart": None,
        "table": table,
        "sources": [
            {"kind": "doc", "name": h.section.file, "detail": _where(h.section)} for h in hits[:1]
        ],
        "refusal": None,
        "suggestions": [],
    }


def document_titles() -> list[str]:
    return list(dict.fromkeys(s.document for s in docs.sections()))


def split_table(text: str) -> tuple[str, dict | None]:
    """The section's lines outside its table, and the table as columns and rows. The
    cells stay as written (text), so nothing is re-formatted."""
    lines = text.splitlines()
    inside = [line for line in lines if line.strip().startswith("|")]
    if len(inside) < 3:  # a header, the rule under it, one row
        return text, None
    cells = [[c.strip() for c in line.strip().strip("|").split("|")] for line in inside]
    prose = "\n".join(line for line in lines if not line.strip().startswith("|")).strip()
    return prose, {"columns": cells[0], "rows": cells[2:]}


def _named(s: docs.Section, short: bool = False) -> str:
    """'tài liệu "Định nghĩa chỉ số", mục "Thị phần"'; the opening lines of a document
    have no section of their own."""
    if wording.lang() == "en":
        if s.title == s.document:
            return "the opening lines" if short else f'the document "{s.document}"'
        section = f'section "{s.title}"'
        return section if short else f'the document "{s.document}", {section}'
    if s.title == s.document:
        return "phần mở đầu" if short else f'tài liệu "{s.document}"'
    return f'mục "{s.title}"' if short else f'tài liệu "{s.document}", mục "{s.title}"'


def _where(s: docs.Section) -> str:
    return s.document if s.title == s.document else f"{s.document} › {s.title}"
