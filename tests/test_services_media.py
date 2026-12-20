from pathlib import Path
from types import SimpleNamespace

import pytest

from telegram_mcp.errors import MediaError, MessageNotFoundError, ValidationError
from telegram_mcp.services.media import MediaService
from tests.fakes import FakeMessage, MessageMediaDocument

DOC = SimpleNamespace(
    id=1,
    access_hash=2,
    file_reference=b"",
    mime_type="image/jpeg",
    size=3,
    dc_id=2,
    date=None,
    attributes=[],
)


def last_call(client, name: str):
    matches = [call for call in client.calls if call[0] == name]
    assert matches, f"no call named {name}"
    return matches[-1]


@pytest.fixture
def sample_file(tmp_path: Path) -> Path:
    path = tmp_path / "sample.jpg"
    path.write_bytes(b"fake-jpeg-data")
    return path


async def test_send_file_with_caption(fake_client, fake_manager, sample_file: Path) -> None:
    service = MediaService(fake_manager)
    result = await service.send_file(
        chat="c", file_path=str(sample_file), caption="my caption", force_document=True, silent=True
    )
    assert result["file_name"] == "sample.jpg"
    assert result["scheduled"] is False
    call = last_call(fake_client, "send_file")
    assert call[1][0] == "c"
    assert call[1][1] == str(sample_file.resolve())
    assert call[2]["caption"] == "my caption"
    assert call[2]["force_document"] is True
    assert call[2]["silent"] is True


async def test_send_photo_voice_video_flags(fake_client, fake_manager, sample_file: Path) -> None:
    service = MediaService(fake_manager)

    await service.send_photo(chat="c", file_path=str(sample_file), caption="pic")
    photo_kwargs = last_call(fake_client, "send_file")[2]
    assert photo_kwargs["force_document"] is False
    assert photo_kwargs["caption"] == "pic"
    assert "voice_note" not in photo_kwargs

    voice_result = await service.send_voice(chat="c", file_path=str(sample_file))
    voice_kwargs = last_call(fake_client, "send_file")[2]
    assert voice_kwargs["voice_note"] is True
    assert voice_result["voice_note"] is True

    video_result = await service.send_video(
        chat="c", file_path=str(sample_file), caption="clip", video_note=True, supports_streaming=False
    )
    video_kwargs = last_call(fake_client, "send_file")[2]
    assert video_kwargs["video_note"] is True
    assert video_kwargs.get("supports_streaming", False) is False
    assert video_result["video_note"] is True


async def test_send_file_missing_or_invalid(fake_client, fake_manager, tmp_path: Path, sample_file: Path) -> None:
    service = MediaService(fake_manager)
    with pytest.raises(MediaError):
        await service.send_file(chat="c", file_path=str(tmp_path / "missing.txt"))
    with pytest.raises(MediaError):
        await service.send_file(chat="c", file_path=str(tmp_path))
    with pytest.raises(ValidationError):
        await service.send_file(chat="c", file_path="")
    with pytest.raises(ValidationError):
        await service.send_file(chat="c", file_path=str(sample_file), caption="x" * 1025)
    with pytest.raises(ValidationError):
        await service.send_file(chat="c", file_path=str(sample_file), reply_to=0)
    assert not [c for c in fake_client.calls if c[0] == "send_file"]


async def test_download_media_auto_filename(fake_client, fake_manager, settings) -> None:
    fake_client.messages_by_chat["c"] = [FakeMessage(5, media=MessageMediaDocument(DOC))]
    service = MediaService(fake_manager)
    result = await service.download_media(chat="c", message_id=5)
    saved = Path(result["path"])
    assert saved.exists()
    assert saved.parent == settings.download_dir.resolve()
    assert result["filename"] == "media_5.jpg"
    assert result["size"] == len(b"fake-media-bytes")
    call = last_call(fake_client, "download_media")
    assert call[1][1].endswith("/")


async def test_download_media_with_safe_filename(fake_client, fake_manager, settings) -> None:
    fake_client.messages_by_chat["c"] = [FakeMessage(5, media=MessageMediaDocument(DOC))]
    service = MediaService(fake_manager)
    result = await service.download_media(chat="c", message_id=5, filename="photo.jpg")
    saved = Path(result["path"])
    assert saved == (settings.download_dir / "photo.jpg").resolve()
    assert saved.read_bytes() == b"fake-media-bytes"


@pytest.mark.parametrize("filename", ["../evil.txt", "sub/evil.txt", "sub\\evil.txt", "..", "."])
async def test_download_media_rejects_paths(fake_client, fake_manager, tmp_path: Path, filename: str) -> None:
    fake_client.messages_by_chat["c"] = [FakeMessage(5, media=MessageMediaDocument(DOC))]
    service = MediaService(fake_manager)
    with pytest.raises(ValidationError):
        await service.download_media(chat="c", message_id=5, filename=filename)
    assert not (tmp_path / "evil.txt").exists()
    assert not [c for c in fake_client.calls if c[0] == "download_media"]


async def test_download_media_errors(fake_client, fake_manager) -> None:
    service = MediaService(fake_manager)
    with pytest.raises(MessageNotFoundError):
        await service.download_media(chat="c", message_id=99)

    fake_client.messages_by_chat["c"] = [FakeMessage(5, media=None)]
    with pytest.raises(MediaError) as info:
        await service.download_media(chat="c", message_id=5)
    assert "رسانه" in info.value.message
