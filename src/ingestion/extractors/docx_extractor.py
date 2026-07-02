import os
from docx import Document as DocxDocument
from datetime import datetime
from common.datatypes import DocumentData
from ingestion.text_normalizer import TextNormalizer
from .base_extractor import BaseExtractor

class DocxExtractor(BaseExtractor):
    """
    Extractor specialized in DOCX files.
    Since Word has no fixed pages, it splits the document by headings/sections.
    """
    def extract(self, file_path: str, mtime: datetime) -> list[DocumentData]:
        """Extracts text from a DOCX file, normalizes it, and packages it into DocumentData objects.
        The document is split into sections based on heading styles. 
        Each section is treated as a separate DocumentData entry with metadata about its position in the document.
        """
        documents = []
        doc = DocxDocument(file_path)
        file_name = os.path.basename(file_path)
        
        current_section_title = "General"
        current_section_text = []
        section_counter = 1

        for para in doc.paragraphs:
            # If a paragraph is a heading, treat it as the start of a new section
            if para.style.name.startswith('Heading') and current_section_text:
                self._save_section(documents, file_path, file_name, current_section_title, current_section_text, mtime, section_counter)
                current_section_title = para.text.strip()
                current_section_text = []
                section_counter += 1
            elif para.text.strip():
                # Add regular text to the current section buffer
                current_section_text.append(para.text)

        # Ensure the final section is saved after the loop
        if current_section_text:
            self._save_section(documents, file_path, file_name, current_section_title, current_section_text, mtime, section_counter)

        return documents

    def _save_section(self, docs_list, file_path, file_name, section_title, text_lines, mtime, section_idx):
        """Helper method to normalize and package section data (for docx files) into DocumentData objects."""

        raw_text = "\n".join(text_lines)
        clean_text = TextNormalizer.normalize(raw_text)
        if clean_text:
            docs_list.append(DocumentData(
                file_path=file_path,
                content=clean_text,
                last_modified_at=mtime,
                metadata={
                    "file_name": file_name,
                    "file_type": "docx",
                    "section_name": section_title,
                    "section_index": section_idx
                }
            ))