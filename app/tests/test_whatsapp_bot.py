"""APY-046: WhatsApp bot core (absolute links, help/menu replies, command discovery). Fake data only."""

import json
import logging

import httpx
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.services.whatsapp import commands
from app.services.whatsapp.cloud import CloudWhatsApp
from app.services.whatsapp.fake import FakeWhatsApp

FROM = "5215500000009"  # Meta sends digits without "+"
OTHER = "5215500000010"


def inbound(text: str, sender: str = FROM) -> dict:
    return {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {"from": sender, "type": "text", "text": {"body": text}}
                            ]
                        }
                    }
                ]
            }
        ]
    }


@pytest.fixture
def session():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.LetreroT(qr_token="tok-mesa4", lugar_id=4, marker_id=4))
        s.commit()
        yield s


@pytest.fixture
def base_url(monkeypatch):
    def _set(value: str) -> None:
        monkeypatch.setenv("PUBLIC_BASE_URL", value)
        get_settings.cache_clear()

    yield _set
    get_settings.cache_clear()


def test_join_reply_link_is_absolute_public_url(session, base_url, caplog):
    wa = FakeWhatsApp()
    base_url("https://apunta.example.com/")
    [(to, text)] = wa.handle_inbound(session, inbound("Código: tok-mesa4"))
    assert to == "+" + FROM
    assert "https://apunta.example.com/l/tok-mesa4" in text
    assert "//l/" not in text

    # Empty setting: fail closed with a log line, never a relative link.
    base_url("")
    with caplog.at_level(logging.WARNING):
        [(to, text)] = wa.handle_inbound(session, inbound("tok-mesa4", OTHER))
    assert to == "+" + OTHER
    assert "/l/" not in text
    assert "PUBLIC_BASE_URL" in caplog.text
    # The join itself still happened.
    assert len(session.exec(select(db.ParticipanteT)).all()) == 2


def test_hola_from_unknown_sender_gets_help(session, base_url):
    base_url("https://apunta.example.com")
    [(to, text)] = FakeWhatsApp().handle_inbound(session, inbound("hola"))
    assert to == "+" + FROM
    assert "Escanea el QR de tu mesa" in text
    # Asking for help links nobody to anything.
    assert session.exec(select(db.ClienteT)).all() == []
    assert session.exec(select(db.ParticipanteT)).all() == []


def test_hola_from_linked_sender_lists_commands(session, base_url):
    base_url("https://apunta.example.com")
    wa = FakeWhatsApp()
    wa.handle_inbound(session, inbound("tok-mesa4"))
    [(to, text)] = wa.handle_inbound(session, inbound("hola"))
    assert to == "+" + FROM
    assert "Mesa 4" in text
    assert "Escanea el QR" not in text
    for cmd in commands.discover():
        assert cmd.words[0] in text
    # Any other text from a linked sender gets the same menu, not silence.
    [(_, other)] = wa.handle_inbound(session, inbound("qué onda"))
    assert other == text


def test_commands_are_discovered_from_package(tmp_path, monkeypatch):
    found = commands.discover()
    assert any("hola" in c.words for c in found)
    for c in found:
        assert c.words and all(w == w.lower() for w in c.words)
        assert isinstance(c.priority, int) and callable(c.handler)

    # A later task adds a file only: it is picked up, modules without COMMAND are skipped.
    pkg = tmp_path / "botcmds_apy046"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "eco.py").write_text(
        "from app.services.whatsapp.commands import Command\n"
        "COMMAND = Command(words=('eco',), priority=5, handler=lambda ctx: 'eco')\n"
    )
    (pkg / "alto.py").write_text(
        "from app.services.whatsapp.commands import Command\n"
        "COMMAND = Command(words=('alto',), priority=50, handler=lambda ctx: 'alto')\n"
    )
    (pkg / "helpers.py").write_text("X = 1\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    extra = commands.discover("botcmds_apy046")
    assert [c.words for c in extra] == [("alto",), ("eco",)]  # highest priority first


def test_fake_records_templates_and_buttons():
    fake = FakeWhatsApp()
    fake.send_template("+5215500000009", "otp_code", ["123456"])
    fake.send_buttons("+5215500000009", "¿Pagas tu parte?", ["Pagar", "Ver cuenta"])
    assert fake.templates == [("+5215500000009", "otp_code", ["123456"])]
    assert fake.buttons == [
        ("+5215500000009", "¿Pagas tu parte?", ["Pagar", "Ver cuenta"])
    ]
    assert fake.sent == []  # templates and buttons are not plain texts


def test_cloud_sends_template_and_at_most_three_buttons():
    posted = []

    def handler(request: httpx.Request) -> httpx.Response:
        posted.append(json.loads(request.content))
        return httpx.Response(200, json={})

    wa = CloudWhatsApp(
        "demo-token",
        "1000",
        "v",
        "s",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    wa.send_template("+5215500000009", "otp_code", ["123456"])
    wa.send_buttons(
        "+5215500000009", "¿Qué hacemos?", ["Pagar mi parte completa", "B", "C", "D"]
    )
    tpl, btn = posted
    assert tpl["to"] == "5215500000009" and tpl["template"]["name"] == "otp_code"
    assert tpl["template"]["components"][0]["parameters"] == [
        {"type": "text", "text": "123456"}
    ]
    titles = [b["reply"]["title"] for b in btn["interactive"]["action"]["buttons"]]
    assert titles == ["Pagar mi parte compl", "B", "C"]
