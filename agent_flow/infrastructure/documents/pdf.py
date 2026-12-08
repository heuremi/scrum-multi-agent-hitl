from io import BytesIO

from pypdf import PdfReader

from agent_flow.application.ports import DocumentReader, UnreadableDocument


class PdfDocumentReader(DocumentReader):
    """Reads the text of a PDF with pypdf, page by page."""

    def text(self, content: bytes) -> str:
        try:
            pages = PdfReader(BytesIO(content)).pages
            text = "\n\n".join(page.extract_text() for page in pages).strip()
        except Exception as error:  # the file is untrusted input: any parsing failure means it cannot be read
            raise UnreadableDocument("The document could not be read") from error
        if not text:
            raise UnreadableDocument("The document has no text to read")
        return text
