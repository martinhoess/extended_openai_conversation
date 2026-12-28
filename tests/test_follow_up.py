"""Devices that keep listening after every reply."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from openai import OpenAIError
import pytest

from custom_components.extended_openai_conversation.const import (
    CONF_FOLLOW_UP_DEVICES,
    FOLLOW_UP_MAX_GAP,
    FOLLOW_UP_MAX_IN_A_ROW,
)
from custom_components.extended_openai_conversation.conversation import (
    ExtendedOpenAIAgentEntity,
)
from custom_components.extended_openai_conversation.entity import (
    _convert_content_to_param,
)
from homeassistant.components.conversation import (
    AssistantContent,
    ChatLog,
    ConversationInput,
    UserContent,
)
from homeassistant.core import Context
from homeassistant.helpers import intent

MODULE = "custom_components.extended_openai_conversation.conversation"
AGENT = "conversation.agent"
ROUND = timedelta(seconds=30)


class Room:
    """An agent that keeps listening on the device echo, with a clock of its own."""

    def __init__(self, hass) -> None:
        self.now = datetime(2026, 12, 28, 18, 0, tzinfo=UTC)
        self.chat_log = ChatLog(hass, "chat")
        self.reply: str | Exception = "Ok."
        self.triggers = AsyncMock(return_value=None)
        self.intents = AsyncMock(return_value=None)

        self.agent = ExtendedOpenAIAgentEntity(
            MagicMock(),
            SimpleNamespace(
                data={CONF_FOLLOW_UP_DEVICES: ["echo"]},
                subentry_id="sub",
                title="Agent",
            ),
        )
        self.agent.hass = hass
        self.agent.entity_id = AGENT
        self.model = AsyncMock(side_effect=self._answer)
        self.agent._async_handle_chat_log = self.model
        self.agent._get_exposed_entities = MagicMock(return_value=[])
        self.agent._get_function_tools = MagicMock(return_value=[])
        self.agent._build_system_prompt = MagicMock(return_value="")

    async def _answer(self, chat_log, **kwargs) -> None:
        if isinstance(self.reply, Exception):
            raise self.reply
        chat_log.content.append(AssistantContent(agent_id=AGENT, content=self.reply))

    async def ask(self, device_id="echo", after=ROUND):
        """Send a request some time after the last one."""
        self.now += after
        self.chat_log.content.append(UserContent(content="Licht an"))
        user_input = ConversationInput(
            text="Licht an",
            context=Context(),
            conversation_id="chat",
            device_id=device_id,
            satellite_id=None,
            language="de",
            agent_id=AGENT,
        )
        with (
            patch(
                f"{MODULE}.conversation.async_handle_sentence_triggers", self.triggers
            ),
            patch(f"{MODULE}.conversation.async_handle_intents", self.intents),
            patch(f"{MODULE}.dt_util.utcnow", return_value=self.now),
        ):
            return await self.agent._async_handle_message(user_input, self.chat_log)


@pytest.fixture
def room(hass) -> Room:
    """Return a room with an agent."""
    return Room(hass)


def _local(intent_type: str, speech: str) -> intent.IntentResponse:
    response = intent.IntentResponse(
        language="de", intent=SimpleNamespace(intent_type=intent_type)
    )
    response.async_set_speech(speech)
    return response


@pytest.mark.parametrize(
    ("device_id", "reply", "expected"),
    [
        ("echo", "Ok.", True),
        ("echo", "Welches Licht?", True),
        ("echo", "", False),
        ("echo", OpenAIError("down"), False),
        ("tablet", "Ok.", False),
        ("tablet", "Welches Licht?", True),
        (None, "Ok.", False),
    ],
)
async def test_only_listed_devices_keep_listening(room, device_id, reply, expected):
    """Other devices listen again only after a question."""
    room.reply = reply
    assert (await room.ask(device_id)).continue_conversation is expected


@pytest.mark.parametrize("seconds", [5, 25, 40])
@pytest.mark.parametrize("reply", ["Ok.", "Was meinst du?"])
async def test_a_tv_cannot_keep_it_going(room, seconds, reply):
    """The conversation ends at any pace, even if the chat log is cleared meanwhile."""
    room.reply = reply
    heard = []
    for _ in range(FOLLOW_UP_MAX_IN_A_ROW + 1):
        result = await room.ask(after=timedelta(seconds=seconds))
        heard.append(result.continue_conversation)
        room.chat_log.content.clear()
    assert heard == [True] * FOLLOW_UP_MAX_IN_A_ROW + [False]

    # Only the wake word gets here now, and starts over
    assert (await room.ask()).continue_conversation is True


async def test_a_pause_starts_over(room):
    """A request long after the reply was a new wake word, not a follow-up."""
    for _ in range(FOLLOW_UP_MAX_IN_A_ROW * 2):
        assert (await room.ask(after=FOLLOW_UP_MAX_GAP)).continue_conversation is True


async def test_local_sentences_work_in_a_follow_up(room):
    """A timer in a follow-up is set by Home Assistant, not sent to the model."""
    await room.ask()
    room.intents.return_value = _local(intent.INTENT_START_TIMER, "Timer gestellt")

    result = await room.ask()

    assert room.model.await_count == 1
    assert result.continue_conversation is True
    assert result.response.speech["plain"]["speech"] == "Timer gestellt"
    assert room.chat_log.content[-1].content == "Timer gestellt"
    assert room.chat_log.content[-1].agent_id == AGENT


async def test_local_handling_leaves_the_same_intents_to_the_model_as_assist(room):
    """State questions and media searches are the model's, like in the pipeline."""
    await room.ask()
    await room.ask()

    skipped = room.intents.await_args.kwargs["intent_filter"]
    assert [
        name
        for name in ("HassGetState", "HassMediaSearchAndPlay", "HassTurnOn")
        if skipped(SimpleNamespace(intent=SimpleNamespace(name=name)))
    ] == ["HassGetState", "HassMediaSearchAndPlay"]


async def test_no_local_handling_after_the_wake_word(room):
    """The pipeline decides there whether local sentences come first."""
    await room.ask()
    await room.ask("tablet")
    await room.ask("tablet")
    room.triggers.assert_not_awaited()
    room.intents.assert_not_awaited()


async def test_local_sentences_work_until_the_conversation_expires(room, hass):
    """The pipeline skips them for the whole conversation, not only for a minute."""
    await room.ask()
    await room.ask(after=FOLLOW_UP_MAX_GAP * 3)
    assert room.intents.await_count == 1

    room.chat_log = ChatLog(hass, "next chat")
    await room.ask(after=timedelta(hours=8))
    assert room.intents.await_count == 1


async def test_sentence_trigger_in_a_follow_up(room):
    """An automation's sentence wins over the model and the conversation goes on."""
    await room.ask()
    room.triggers.return_value = "Gute Nacht"

    result = await room.ask()

    assert room.model.await_count == 1
    assert result.response.speech["plain"]["speech"] == "Gute Nacht"
    assert result.continue_conversation is True


@pytest.mark.parametrize("speech", ["", "Ok"])
async def test_never_mind_ends_the_conversation(room, speech):
    """Never mind ends it, even if its reply was customised."""
    await room.ask()
    room.intents.return_value = _local(intent.INTENT_NEVERMIND, speech)

    result = await room.ask()

    assert room.model.await_count == 1
    assert result.continue_conversation is False


def test_empty_reply_is_not_sent_to_the_api():
    """The empty reply to never mind must not break the next request."""
    messages = _convert_content_to_param(
        [
            UserContent(content="Abbrechen"),
            AssistantContent(agent_id=AGENT, content=""),
            UserContent(content="Licht an"),
        ]
    )
    assert [m["role"] for m in messages] == ["user", "user"]
