"""
PDF Processing Module

Handles PDF ingestion and clause-level chunking for insurance policies.
"""

import re
from dataclasses import dataclass
from typing import List, Optional
import fitz  # PyMuPDF


@dataclass
class Clause:
    """Represents a policy clause with metadata."""
    clause_id: str
    page: int
    text: str
    
    def to_dict(self) -> dict:
        return {
            "clause_id": self.clause_id,
            "page": self.page,
            "text": self.text
        }


class PDFProcessor:
    """Processes insurance policy PDFs into clause-level chunks."""
    
    # Patterns for detecting section headers
    SECTION_PATTERNS = [
        r'^(?:SECTION|ARTICLE|PART)\s+[IVX\d]+[.:]\s*',  # SECTION 1: or ARTICLE I.
        r'^\d+\.\d*\s+[A-Z]',  # 1.1 Coverage
        r'^[A-Z]\.\s+[A-Z]',  # A. General Provisions
        r'^(?:SCHEDULE|ENDORSEMENT|RIDER)\s+',  # SCHEDULE, ENDORSEMENT
    ]
    
    # Minimum/maximum chunk sizes (in characters)
    MIN_CHUNK_SIZE = 100
    MAX_CHUNK_SIZE = 2000
    
    def __init__(self):
        self.section_pattern = re.compile(
            '|'.join(self.SECTION_PATTERNS),
            re.MULTILINE | re.IGNORECASE
        )
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[dict]:
        """
        Extract text from PDF with page numbers.
        
        Returns:
            List of dicts with 'page' and 'text' keys
        """
        pages = []
        doc = fitz.open(pdf_path)
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            if text.strip():
                pages.append({
                    "page": page_num + 1,  # 1-indexed
                    "text": text
                })
        
        doc.close()
        return pages
    
    def extract_text_from_bytes(self, pdf_bytes: bytes) -> List[dict]:
        """
        Extract text from PDF bytes with page numbers.
        
        Returns:
            List of dicts with 'page' and 'text' keys
        """
        pages = []
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            if text.strip():
                pages.append({
                    "page": page_num + 1,
                    "text": text
                })
        
        doc.close()
        return pages
    
    def chunk_into_clauses(self, pages: List[dict]) -> List[Clause]:
        """
        Chunk PDF pages into clause-level segments.
        
        Uses a hybrid approach:
        1. Try to split by section headers
        2. Fall back to paragraph-based chunking
        """
        clauses = []
        clause_counter = 1
        
        for page_data in pages:
            page_num = page_data["page"]
            text = page_data["text"]
            
            # Try section-based chunking first
            sections = self._split_by_sections(text)
            
            if len(sections) > 1:
                # Multiple sections found - use them
                for section in sections:
                    if len(section.strip()) >= self.MIN_CHUNK_SIZE:
                        clause = Clause(
                            clause_id=f"{page_num}.{clause_counter}",
                            page=page_num,
                            text=section.strip()
                        )
                        clauses.append(clause)
                        clause_counter += 1
            else:
                # Fall back to paragraph-based chunking
                paragraphs = self._split_by_paragraphs(text)
                current_chunk = ""
                
                for para in paragraphs:
                    if len(current_chunk) + len(para) < self.MAX_CHUNK_SIZE:
                        current_chunk += para + "\n\n"
                    else:
                        if len(current_chunk.strip()) >= self.MIN_CHUNK_SIZE:
                            clause = Clause(
                                clause_id=f"{page_num}.{clause_counter}",
                                page=page_num,
                                text=current_chunk.strip()
                            )
                            clauses.append(clause)
                            clause_counter += 1
                        current_chunk = para + "\n\n"
                
                # Don't forget the last chunk
                if len(current_chunk.strip()) >= self.MIN_CHUNK_SIZE:
                    clause = Clause(
                        clause_id=f"{page_num}.{clause_counter}",
                        page=page_num,
                        text=current_chunk.strip()
                    )
                    clauses.append(clause)
                    clause_counter += 1
        
        return clauses
    
    def _split_by_sections(self, text: str) -> List[str]:
        """Split text by section headers."""
        # Find all section header positions
        matches = list(self.section_pattern.finditer(text))
        
        if not matches:
            return [text]
        
        sections = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            section = text[start:end]
            sections.append(section)
        
        # Include any text before the first section
        if matches[0].start() > 0:
            preamble = text[:matches[0].start()]
            if preamble.strip():
                sections.insert(0, preamble)
        
        return sections
    
    def _split_by_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs."""
        # Split by double newlines or multiple spaces
        paragraphs = re.split(r'\n\s*\n', text)
        return [p.strip() for p in paragraphs if p.strip()]
    
    def process_pdf(self, pdf_path: Optional[str] = None, 
                   pdf_bytes: Optional[bytes] = None) -> List[Clause]:
        """
        Process a PDF file or bytes into clauses.
        
        Args:
            pdf_path: Path to PDF file
            pdf_bytes: PDF file as bytes
            
        Returns:
            List of Clause objects
        """
        if pdf_path:
            pages = self.extract_text_from_pdf(pdf_path)
        elif pdf_bytes:
            pages = self.extract_text_from_bytes(pdf_bytes)
        else:
            raise ValueError("Either pdf_path or pdf_bytes must be provided")
        
        return self.chunk_into_clauses(pages)
