"""Claude adapter: media type follows the file signature; PDFs go as document blocks."""

import json

import httpx
import pytest

from app.services.ai.claude import ClaudeAI
from app.services.ai.port import AIError
from pydantic import BaseModel

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 16
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
WEBP = b"RIFF" + b"\x10\x00\x00\x00" + b"WEBP" + b"0" * 8
PDF = b"%PDF-1.7\n" + b"0" * 16
GIF = b"GIF89a" + b"0" * 16


class R(BaseModel):
    respuesta: str


def _ai(seen: dict, calls: list):
    def handler(request):
        calls.append(1)
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "responder", "input": {"respuesta": "x"}}],
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    return ClaudeAI("k", client=httpx.Client(transport=httpx.MockTransport(handler)))


def _media_block(seen: dict) -> dict:
    return seen["messages"][0]["content"][0]


def test_jpeg_scan_sends_image_jpeg():
    seen: dict = {}
    _ai(seen, []).structured("q", R, session_id="s", image=JPEG)
    block = _media_block(seen)
    assert block["type"] == "image" and block["source"]["media_type"] == "image/jpeg"


def test_png_scan_sends_image_png():
    seen: dict = {}
    _ai(seen, []).structured("q", R, session_id="s", image=PNG)
    block = _media_block(seen)
    assert block["type"] == "image" and block["source"]["media_type"] == "image/png"


def test_webp_scan_sends_image_webp():
    seen: dict = {}
    _ai(seen, []).structured("q", R, session_id="s", image=WEBP)
    block = _media_block(seen)
    assert block["type"] == "image" and block["source"]["media_type"] == "image/webp"


def test_pdf_scan_sends_document_block():
    seen: dict = {}
    _ai(seen, []).structured("q", R, session_id="s", image=PDF)
    block = _media_block(seen)
    assert block["type"] == "document"
    assert block["source"]["media_type"] == "application/pdf"
    assert block["source"]["type"] == "base64"


def test_unknown_type_refused_without_provider_call():
    calls: list = []
    with pytest.raises(AIError):
        _ai({}, calls).structured("q", R, session_id="s", image=GIF)
    assert calls == []


def test_unrecognised_bytes_refused_without_provider_call():
    calls: list = []
    with pytest.raises(AIError):
        _ai({}, calls).structured("q", R, session_id="s", image=b"plain text")
    assert calls == []
