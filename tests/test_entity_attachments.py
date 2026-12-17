"""AI task attachments reach the model as image_url parts (upstream issue #451)."""

import base64
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.extended_openai_conversation.entity import (
    ExtendedOpenAIBaseLLMEntity,
)
from homeassistant.components import conversation
from homeassistant.exceptions import HomeAssistantError


async def _messages_sent(hass: MagicMock, path: Path, mime_type: str) -> list[dict]:
    entry, subentry = MagicMock(), MagicMock(data={"chat_model": "sonnet"})
    entity = ExtendedOpenAIBaseLLMEntity(entry, subentry)
    entity.hass, entity.entity_id = hass, "ai_task.test"
    create = entry.runtime_data.chat.completions.create = AsyncMock()

    async def no_content(*_args):
        return
        yield

    attachment = conversation.Attachment(
        media_content_id="media-source://x", mime_type=mime_type, path=path
    )
    chat_log = MagicMock(
        content=[
            conversation.SystemContent(content="System"),
            conversation.UserContent(content="Was?", attachments=[attachment]),
        ],
        async_add_delta_content_stream=no_content,
        unresponded_tool_results=False,
    )
    await entity._async_handle_chat_log(chat_log, [], [])
    return create.call_args.kwargs["messages"]


async def test_image_is_sent(hass: MagicMock, tmp_path: Path) -> None:
    """Text first, then the image as a data URL."""
    image = tmp_path / "bild.jpg"
    image.write_bytes(b"jpeg")
    messages = await _messages_sent(hass, image, "image/jpeg")
    url = "data:image/jpeg;base64," + base64.b64encode(b"jpeg").decode()
    assert messages[-1] == {
        "role": "user",
        "content": [
            {"type": "text", "text": "Was?"},
            {"type": "image_url", "image_url": {"url": url}},
        ],
    }


@pytest.mark.parametrize("mime_type", ["application/pdf", "image/jpeg"])
async def test_unusable_attachment_fails(
    hass: MagicMock, tmp_path: Path, mime_type: str
) -> None:
    """A wrong type or a missing file raises instead of asking without the image."""
    with pytest.raises(HomeAssistantError):
        await _messages_sent(hass, tmp_path / "fehlt", mime_type)
