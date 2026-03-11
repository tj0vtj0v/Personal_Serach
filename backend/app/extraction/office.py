"""
Office format extraction — EXTR-02.
Handles DOCX, XLSX, and PPTX files.
"""
from pathlib import Path
from app.extraction.base import ExtractionResult, ExtractedChunk, ImageItem

XLSX_ROWS_PER_CHUNK = 100


class OfficeExtractor:
    def extract(self, path: Path) -> ExtractionResult:
        suffix = path.suffix.lower()
        if suffix == ".docx":
            return self._extract_docx(path)
        elif suffix == ".xlsx":
            return self._extract_xlsx(path)
        elif suffix == ".pptx":
            return self._extract_pptx(path)
        else:
            return ExtractionResult(
                file_path=path,
                mime_type="application/octet-stream",
                error=f"Unsupported office format: {suffix}",
            )

    def _extract_docx(self, path: Path) -> ExtractionResult:
        from docx import Document

        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        text = "\n".join(paragraphs)
        chunk = ExtractedChunk(text=text, chunk_index=0, metadata={})
        return ExtractionResult(
            file_path=path,
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            chunks=[chunk],
        )

    def _extract_xlsx(self, path: Path) -> ExtractionResult:
        import openpyxl

        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        chunks = []
        chunk_idx = 0
        for sheet in wb.worksheets:
            row_buffer = []
            row_start = 1
            for row_num, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                cells = [str(c) if c is not None else "" for c in row]
                row_buffer.append("\t".join(cells))
                if len(row_buffer) >= XLSX_ROWS_PER_CHUNK:
                    chunks.append(ExtractedChunk(
                        text="\n".join(row_buffer),
                        chunk_index=chunk_idx,
                        metadata={"sheet": sheet.title, "row_start": row_start, "row_end": row_num},
                    ))
                    chunk_idx += 1
                    row_buffer = []
                    row_start = row_num + 1
            if row_buffer:
                chunks.append(ExtractedChunk(
                    text="\n".join(row_buffer),
                    chunk_index=chunk_idx,
                    metadata={"sheet": sheet.title, "row_start": row_start, "row_end": row_start + len(row_buffer) - 1},
                ))
                chunk_idx += 1
        wb.close()
        return ExtractionResult(
            file_path=path,
            mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            chunks=chunks,
        )

    def _extract_pptx(self, path: Path) -> ExtractionResult:
        from pptx import Presentation

        prs = Presentation(str(path))
        chunks = []
        images = []
        for slide_num, slide in enumerate(prs.slides):
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        line = " ".join(run.text for run in para.runs).strip()
                        if line:
                            texts.append(line)
                if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
                    image_blob = shape.image.blob
                    images.append(ImageItem(
                        data=image_blob,
                        ext=shape.image.ext,
                        source_page=slide_num + 1,
                        source_shape=shape.name,
                    ))
            chunks.append(ExtractedChunk(
                text="\n".join(texts),
                chunk_index=slide_num,
                metadata={"slide": slide_num + 1},
            ))
        return ExtractionResult(
            file_path=path,
            mime_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            chunks=chunks,
            extracted_images=images,
        )
