from io import BytesIO

import pytest
from pypdf import PdfWriter

from agent_flow.application.ports import UnreadableDocument
from agent_flow.infrastructure.documents.pdf import PdfDocumentReader


def pdf_with_text(text: str) -> bytes:
    """A one-page PDF that shows text in Helvetica, with a correct xref table."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def written(writer: PdfWriter) -> bytes:
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_reads_the_text_of_the_pdf():
    assert "Vision del producto" in PdfDocumentReader().text(pdf_with_text("Vision del producto"))


def test_a_pdf_without_text_is_unreadable():
    writer = PdfWriter()
    writer.add_blank_page(612, 792)

    with pytest.raises(UnreadableDocument):
        PdfDocumentReader().text(written(writer))


def test_bytes_that_are_not_a_pdf_are_unreadable():
    with pytest.raises(UnreadableDocument):
        PdfDocumentReader().text(b"no soy un pdf")


def test_a_pdf_with_an_unsupported_encryption_is_unreadable():
    certificate = pdf_with_text("x").replace(b"trailer\n<< ", b"trailer\n<< /Encrypt << /Filter /Adobe.PubSec /V 4 /R 4 >> ")

    with pytest.raises(UnreadableDocument):
        PdfDocumentReader().text(certificate)


def test_an_encrypted_pdf_is_unreadable():
    writer = PdfWriter(clone_from=BytesIO(pdf_with_text("Secreto")))
    writer.encrypt("clave", algorithm="RC4-128")

    with pytest.raises(UnreadableDocument):
        PdfDocumentReader().text(written(writer))
