from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from pathlib import Path

import pytest

from cytronic import Client
from tests.scripted_server import RecordedRequest, ScriptedServer

PDF_BYTES = b"%PDF-1.7\n%packing slip for order 1001\n"
ATTACHMENT = {
    "id": 913,
    "filename": "ORD-48213_Acme_packing-slip_20261208_102242.pdf",
    "kind": "packing_slip",
    "size": len(PDF_BYTES),
    "created_at": "2026-12-08T10:22:42.512000-08:00",
}


@dataclass
class FormFile:
    field_name: str
    filename: str | None
    content_type: str
    content: bytes


def form_files(request: RecordedRequest) -> list[FormFile]:
    """The parts of a multipart/form-data request body."""
    header = f"Content-Type: {request.headers['content-type']}\r\n\r\n".encode()
    message = BytesParser(policy=default).parsebytes(header + request.body)
    assert isinstance(message, EmailMessage)
    parts = []
    for part in message.iter_parts():
        payload = part.get_payload(decode=True)
        assert isinstance(payload, bytes)
        parts.append(
            FormFile(
                field_name=str(part.get_param("name", header="content-disposition")),
                filename=part.get_filename(),
                content_type=part.get_content_type(),
                content=payload,
            )
        )
    return parts


@pytest.fixture
def slip_path(tmp_path: Path) -> Path:
    path = tmp_path / "note-1001.pdf"
    path.write_bytes(PDF_BYTES)
    return path


UploadCall = Callable[[Client, Path], object]


@pytest.mark.parametrize(
    ("upload", "filename"),
    [
        pytest.param(lambda c, path: c.orders.upload_attachment(48213, path), "note-1001.pdf", id="path"),
        pytest.param(lambda c, path: c.orders.upload_attachment(48213, str(path)), "note-1001.pdf", id="path-string"),
        pytest.param(
            lambda c, path: c.orders.upload_attachment(48213, path, filename="slip.pdf"), "slip.pdf", id="path-renamed"
        ),
        pytest.param(
            lambda c, path: c.orders.upload_attachment(48213, path.read_bytes(), filename="slip.pdf"),
            "slip.pdf",
            id="bytes",
        ),
        pytest.param(
            lambda c, path: c.orders.upload_attachment(48213, io.BytesIO(path.read_bytes()), filename="slip.pdf"),
            "slip.pdf",
            id="bytes-io",
        ),
    ],
)
def test_upload_sends_the_file_in_a_file_field(
    api_server: ScriptedServer, client: Client, slip_path: Path, upload: UploadCall, filename: str
) -> None:
    api_server.respond(201, ATTACHMENT)

    attachment = upload(client, slip_path)

    assert attachment == ATTACHMENT
    request = api_server.requests[0]
    assert (request.method, request.path) == ("POST", "/v1/orders/48213/attachments/")
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert form_files(request) == [
        FormFile(field_name="file", filename=filename, content_type="application/pdf", content=PDF_BYTES)
    ]


def test_upload_reads_an_open_file_and_its_name(api_server: ScriptedServer, client: Client, slip_path: Path) -> None:
    api_server.respond(201, ATTACHMENT)

    with slip_path.open("rb") as handle:
        client.orders.upload_attachment(48213, handle)

    assert form_files(api_server.requests[0]) == [
        FormFile(field_name="file", filename="note-1001.pdf", content_type="application/pdf", content=PDF_BYTES)
    ]


@pytest.mark.parametrize(
    "file",
    [
        pytest.param(PDF_BYTES, id="bytes"),
        pytest.param(io.BytesIO(PDF_BYTES), id="bytes-io"),
    ],
)
def test_upload_without_a_filename_raises(api_server: ScriptedServer, client: Client, file: bytes | io.BytesIO) -> None:
    with pytest.raises(ValueError, match="filename is required"):
        client.orders.upload_attachment(48213, file)

    assert api_server.requests == []
