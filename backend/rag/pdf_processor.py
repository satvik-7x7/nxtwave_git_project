"""
PDF Processing Module - adapted from bhagwan bharose.
Handles PDF ingestion and clause-level chunking for insurance policies.
"""

import re
from dataclasses import dataclass
from typing import List, Optional
import fitz  # PyMuPDF


@dataclass
class Clause:
    clause_id: str
    page: int
    text: str

    def to_dict(self) -> dict:
        return {"clause_id": self.clause_id, "page": self.page, "text": self.text}


class PDFProcessor:
    """Processes insurance policy PDFs into clause-level chunks using hybrid strategy."""

    SECTION_PATTERNS = [
        r'^(?:SECTION|ARTICLE|PART)\s+[IVX\d]+[.:]\s*',
        r'^\d+\.\d*\s+[A-Z]',
        r'^[A-Z]\.\s+[A-Z]',
        r'^(?:SCHEDULE|ENDORSEMENT|RIDER)\s+',
    ]
    MIN_CHUNK_SIZE = 100
    MAX_CHUNK_SIZE = 2000

    def __init__(self):
        self.section_pattern = re.compile(
            '|'.join(self.SECTION_PATTERNS), re.MULTILINE | re.IGNORECASE
        )

    def extract_text_from_bytes(self, pdf_bytes: bytes) -> List[dict]:
        pages = []
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            if text.strip():
                pages.append({"page": page_num + 1, "text": text})
        doc.close()
        return pages

    def chunk_into_clauses(self, pages: List[dict]) -> List[Clause]:
        clauses = []
        clause_counter = 1

        for page_data in pages:
            page_num = page_data["page"]
            text = page_data["text"]

            sections = self._split_by_sections(text)
            if len(sections) > 1:
                for section in sections:
                    if len(section.strip()) >= self.MIN_CHUNK_SIZE:
                        clauses.append(Clause(
                            clause_id=f"{page_num}.{clause_counter}",
                            page=page_num, text=section.strip(),
                        ))
                        clause_counter += 1
            else:
                paragraphs = self._split_by_paragraphs(text)
                current_chunk = ""
                for para in paragraphs:
                    if len(current_chunk) + len(para) < self.MAX_CHUNK_SIZE:
                        current_chunk += para + "\n\n"
                    else:
                        if len(current_chunk.strip()) >= self.MIN_CHUNK_SIZE:
                            clauses.append(Clause(
                                clause_id=f"{page_num}.{clause_counter}",
                                page=page_num, text=current_chunk.strip(),
                            ))
                            clause_counter += 1
                        current_chunk = para + "\n\n"
                if len(current_chunk.strip()) >= self.MIN_CHUNK_SIZE:
                    clauses.append(Clause(
                        clause_id=f"{page_num}.{clause_counter}",
                        page=page_num, text=current_chunk.strip(),
                    ))
                    clause_counter += 1

        return clauses

    def _split_by_sections(self, text: str) -> List[str]:
        matches = list(self.section_pattern.finditer(text))
        if not matches:
            return [text]
        sections = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sections.append(text[start:end])
        if matches[0].start() > 0:
            preamble = text[:matches[0].start()]
            if preamble.strip():
                sections.insert(0, preamble)
        return sections

    def _split_by_paragraphs(self, text: str) -> List[str]:
        paragraphs = re.split(r'\n\s*\n', text)
        return [p.strip() for p in paragraphs if p.strip()]

    def process_pdf(self, pdf_path: Optional[str] = None,
                    pdf_bytes: Optional[bytes] = None) -> List[Clause]:
        if pdf_path:
            with open(pdf_path, 'rb') as f:
                pdf_bytes = f.read()
        if not pdf_bytes:
            raise ValueError("Either pdf_path or pdf_bytes must be provided")
        pages = self.extract_text_from_bytes(pdf_bytes)
        return self.chunk_into_clauses(pages)
