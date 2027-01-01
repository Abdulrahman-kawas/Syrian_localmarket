"""What each outside service would receive. No network: every transport is a stand-in."""

from __future__ import annotations

import base64
import email as email_package
import hashlib
import hmac
import json
import smtplib
import urllib.parse
from datetime import UTC, datetime
from email.header import decode_header, make_header
from typing import Any

import httpx
import pytest

from app.providers.base import ProviderError
from app.providers.push import PushMessage, PushOutcome
from app.providers.push.azure_hub import AzureHubPush, parse_connection_string, sas_token
from app.providers.push.expo import ExpoPush
from app.providers.storage.local import LocalStorage
from app.providers.storage.s3 import S3Storage, sign_put

HUB = "Endpoint=sb://ns.servicebus.windows.net/;SharedAccessKeyName=full;SharedAccessKey=a2V5PT0="


def _client(answer: Any, seen: list[httpx.Request]) -> httpx.Client:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        result = answer(request) if callable(answer) else answer
        assert isinstance(result, httpx.Response)
        return result

    return httpx.Client(transport=httpx.MockTransport(handle))


def _message(token: str = "t1", platform: str = "android") -> PushMessage:
    return PushMessage(token, platform, "رسالة", "مرحبا", {"type": "message_new"})


# --- Expo ---------------------------------------------------------------------
def test_expo_sends_in_hundreds_and_reads_each_ticket() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        tickets = []
        for message in json.loads(request.content):
            if message["to"] == "t7":
                error = {"error": "DeviceNotRegistered"}
                tickets.append({"status": "error", "details": error})
            elif message["to"] == "t8":
                tickets.append({"status": "error", "message": "busy"})
            else:
                tickets.append({"status": "ok", "id": "x"})
        return httpx.Response(200, json={"data": tickets})

    service = ExpoPush(access_token="secret", client=_client(answer, seen))
    outcomes = service.send([_message(f"t{n}") for n in range(230)])
    assert [len(json.loads(r.content)) for r in seen] == [100, 100, 30]
    assert outcomes[7] is PushOutcome.unregistered and outcomes[8] is PushOutcome.failed
    assert outcomes.count(PushOutcome.sent) == 228
    assert str(seen[0].url) == "https://exp.host/--/api/v2/push/send"
    assert seen[0].headers["authorization"] == "Bearer secret"
    assert json.loads(seen[0].content)[0] == {
        "to": "t0",
        "title": "رسالة",
        "body": "مرحبا",
        "data": {"type": "message_new"},
        "sound": "default",
        "priority": "high",
    }


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"data": []}),
        httpx.Response(200, json={"errors": [{"code": "UNAUTHORIZED"}]}),
    ],
)
def test_expo_in_trouble_means_try_again(answer: httpx.Response) -> None:
    service = ExpoPush(client=_client(answer, []))
    assert service.send([_message(), _message("t2")]) == [PushOutcome.failed] * 2


# --- Azure Notification Hubs --------------------------------------------------
def test_azure_hub_connection_string_and_signature() -> None:
    endpoint, name, key = parse_connection_string(HUB)
    assert (endpoint, name, key) == ("https://ns.servicebus.windows.net", "full", "a2V5PT0=")
    token = sas_token(f"{endpoint}/Hub", name, key)
    fields = dict(
        part.split("=", 1) for part in token.removeprefix("SharedAccessSignature ").split("&")
    )
    signed = f"{fields['sr']}\n{fields['se']}".encode()
    expected = base64.b64encode(hmac.new(key.encode(), signed, hashlib.sha256).digest()).decode()
    assert urllib.parse.unquote(fields["sig"]) == expected
    assert urllib.parse.unquote(fields["sr"]) == "https://ns.servicebus.windows.net/hub"
    assert fields["skn"] == "full"


@pytest.mark.parametrize(("platform", "form"), [("android", "fcmV1"), ("ios", "apple")])
def test_azure_hub_direct_send(platform: str, form: str) -> None:
    seen: list[httpx.Request] = []
    hub = AzureHubPush(connection_string=HUB, hub="food", client=_client(httpx.Response(201), seen))
    assert hub.send([_message("device", platform)]) == [PushOutcome.sent]
    request = seen[0]
    assert request.url.path == "/food/messages/" and "direct" in request.url.query.decode()
    assert request.headers["servicebusnotification-format"] == form
    assert request.headers["servicebusnotification-devicehandle"] == "device"
    alert = {"title": "رسالة", "body": "مرحبا"}
    data = {"type": "message_new"}
    body = json.loads(request.content)
    if platform == "ios":
        assert body == {"aps": {"alert": alert}, "data": data}
    else:
        assert body == {"message": {"notification": alert, "data": data}}


def test_azure_hub_failures() -> None:
    def outcome(status: int) -> PushOutcome:
        client = _client(httpx.Response(status), [])
        return AzureHubPush(connection_string=HUB, hub="h", client=client).send([_message()])[0]

    assert outcome(410) is PushOutcome.unregistered
    assert outcome(401) is outcome(500) is PushOutcome.failed


# --- E-mail -------------------------------------------------------------------
class _Smtp:
    log: list[Any] = []

    def __init__(self, host: str, port: int, **options: Any) -> None:
        self.log.append((type(self).__name__, host, port, "context" in options))

    def __enter__(self) -> _Smtp:
        return self

    def __exit__(self, *_: object) -> None:
        self.log.append("quit")

    def starttls(self, *, context: Any) -> None:
        self.log.append(("starttls", context.check_hostname))

    def login(self, user: str, password: str) -> None:
        self.log.append(("login", user, password))

    def send_message(self, message: Any) -> None:
        self.log.append(message)


class _SmtpTls(_Smtp):
    pass


@pytest.mark.parametrize("security", ["starttls", "tls", "none"])
def test_smtp(monkeypatch, security: str) -> None:
    from app.providers.email.smtp import SmtpEmail

    _Smtp.log.clear()
    monkeypatch.setattr(smtplib, "SMTP", _Smtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _SmtpTls)
    service = SmtpEmail(
        host="mail.example.com",
        port=587,
        user="app",
        password="secret",
        security=security,
        sender="Lamma <no-reply@example.com>",
    )
    service.send("layla@example.com", "رمز التسجيل: 123456", "رمزك:\n\n123456\n")
    log = _Smtp.log
    assert log[0] == (
        "_SmtpTls" if security == "tls" else "_Smtp",
        "mail.example.com",
        587,
        security == "tls",
    )
    assert (("starttls", True) in log) == (security == "starttls")
    assert ("login", "app", "secret") in log
    message = email_package.message_from_bytes(log[-2].as_bytes())
    assert message["To"] == "layla@example.com"
    assert str(make_header(decode_header(message["Subject"]))) == "رمز التسجيل: 123456"
    assert "123456" in message.get_payload(decode=True).decode()  # type: ignore[union-attr]
    service.send("layla@example.com", "s", "رمزك 123456", "<p>رمزك <b>123456</b></p>")
    both = email_package.message_from_bytes(log[-2].as_bytes())
    kinds = [part.get_content_type() for part in both.walk()]
    assert kinds == ["multipart/alternative", "text/plain", "text/html"]


def test_smtp_errors_do_not_quote_addresses(monkeypatch) -> None:
    from app.providers.email.smtp import SmtpEmail

    def refuse(*_: Any, **__: Any) -> Any:
        raise smtplib.SMTPRecipientsRefused({"layla@example.com": (550, b"no")})

    monkeypatch.setattr(smtplib, "SMTP", refuse)
    service = SmtpEmail(host="m", port=25, user="", password="", security="none", sender="a@b.c")
    with pytest.raises(ProviderError) as caught:
        service.send("layla@example.com", "s", "t")
    assert "layla" not in str(caught.value)


def test_acs_email(monkeypatch) -> None:
    from app.providers.email import acs

    sent: list[Any] = []

    class Client:
        @classmethod
        def from_connection_string(cls, _: str) -> Client:
            return cls()

        def begin_send(self, message: Any) -> Any:
            sent.append(message)
            return type("Poller", (), {"result": lambda self, timeout: None})()

    monkeypatch.setattr(acs, "EmailClient", Client)
    acs.AcsEmail(connection_string="x", sender="no-reply@example.com").send("a@b.c", "s", "t")
    assert sent == [
        {
            "senderAddress": "no-reply@example.com",
            "recipients": {"to": [{"address": "a@b.c"}]},
            "content": {"subject": "s", "plainText": "t"},
        }
    ]


# --- WhatsApp -----------------------------------------------------------------
def test_acs_whatsapp_uses_the_approved_template() -> None:
    from app.providers.whatsapp.acs import AcsWhatsApp

    sent: list[Any] = []
    client = type("Client", (), {"send": lambda self, content: sent.append(content)})()
    service = AcsWhatsApp(
        connection_string="", channel_id="channel", template="code", language="ar", client=client
    )
    service.send_code("+963944000001", "123456")
    body = json.loads(json.dumps(sent[0].as_dict()))
    assert (body["kind"], body["channelRegistrationId"]) == ("template", "channel")
    assert body["to"] == ["+963944000001"]
    template = body["template"]
    assert (template["name"], template["language"]) == ("code", "ar")
    values = {value["name"]: value for value in template["values"]}
    assert values["code"]["text"] == values["copy"]["text"] == "123456"
    assert template["bindings"]["body"] == [{"refValue": "code"}]
    assert template["bindings"]["buttons"] == [{"subType": "url", "refValue": "copy"}]


# --- Storage ------------------------------------------------------------------
def test_s3_signature_matches_the_published_example() -> None:
    """AWS documents this very request ("PUT Object") with its signature."""
    headers = sign_put(
        url="https://examplebucket.s3.amazonaws.com/test%24file.text",
        headers={
            "date": "Fri, 24 May 2013 00:00:00 GMT",
            "x-amz-storage-class": "REDUCED_REDUNDANCY",
        },
        payload_sha256="44ce7dd67c959e0d3524ffac1771dfbba87d2b6b4b4e99e42034a8b803f8b072",
        region="us-east-1",
        access_key="AKIAIOSFODNN7EXAMPLE",
        secret_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        now=datetime(2013, 5, 24, tzinfo=UTC),
    )
    assert headers["authorization"].endswith(
        "Signature=98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd"
    )


def test_s3_upload() -> None:
    seen: list[httpx.Request] = []

    def service(status: int) -> S3Storage:
        return S3Storage(
            endpoint="https://account.r2.example.com/",
            region="auto",
            bucket="media",
            access_key="k",
            secret_key="s",
            public_base_url="https://img.example.com/",
            client=_client(httpx.Response(status), seen),
        )

    good = service(200)
    good.save(b"data", "abc_240.webp", "image/webp")
    assert str(seen[0].url) == "https://account.r2.example.com/media/abc_240.webp"
    assert seen[0].method == "PUT" and seen[0].content == b"data"
    assert "immutable" in seen[0].headers["cache-control"]
    assert good.public_base == "https://img.example.com"
    with pytest.raises(ProviderError, match="403"):
        service(403).save(b"data", "abc.webp", "image/webp")


def test_azure_blob(monkeypatch) -> None:
    from app.providers.storage import azure_blob

    calls: list[Any] = []

    class Blob:
        def __init__(self, key: str) -> None:
            self.key = key

        def upload_blob(self, data: bytes, content_settings: Any) -> None:
            calls.append((self.key, data, content_settings.content_type))

    class Container:
        url = "https://account.blob.core.windows.net/media"
        get_blob_client = staticmethod(Blob)

    class Service:
        @classmethod
        def from_connection_string(cls, _: str) -> Service:
            return cls()

        def get_container_client(self, name: str) -> Container:
            assert name == "media"
            return Container()

    monkeypatch.setattr(azure_blob, "BlobServiceClient", Service)
    storage = azure_blob.AzureBlobStorage(
        connection_string="x", container="media", public_base_url=""
    )
    storage.save(b"data", "abc.webp", "image/webp")
    assert calls == [("abc.webp", b"data", "image/webp")]
    assert storage.public_base == Container.url


def test_local_files_stay_in_their_folder(tmp_path) -> None:
    storage = LocalStorage(tmp_path / "media")
    storage.save(b"data", "abc.webp", "image/webp")
    assert (tmp_path / "media" / "abc.webp").read_bytes() == b"data"
    assert [p.name for p in (tmp_path / "media").iterdir()] == ["abc.webp"], "no half files left"
    with pytest.raises(ProviderError):
        storage.save(b"x", "../outside.webp", "image/webp")
