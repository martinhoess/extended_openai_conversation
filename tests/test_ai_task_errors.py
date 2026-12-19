"""API errors in an AI task surface as HomeAssistantError (continue_on_error catches only those)."""

from unittest.mock import AsyncMock, MagicMock

import httpx
from openai import APIConnectionError
import pytest

from custom_components.extended_openai_conversation.ai_task import (
    ExtendedOpenAITaskEntity,
)
from homeassistant.exceptions import HomeAssistantError


async def test_api_error_becomes_home_assistant_error() -> None:
    """A failed request raises HomeAssistantError and keeps the cause."""
    entity = ExtendedOpenAITaskEntity.__new__(ExtendedOpenAITaskEntity)
    cause = APIConnectionError(request=httpx.Request("POST", "http://gateway"))
    entity._async_handle_chat_log = AsyncMock(side_effect=cause)
    task = MagicMock(name="task", structure=None)
    with pytest.raises(HomeAssistantError) as err:
        await entity._async_generate_data(task, MagicMock())
    assert err.value.__cause__ is cause
