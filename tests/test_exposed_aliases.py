"""Aliases of exposed entities contain only real aliases."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from custom_components.extended_openai_conversation.helpers import get_exposed_entities
from homeassistant.helpers import entity_registry as er

HELPERS = "custom_components.extended_openai_conversation.helpers"


def test_computed_name_is_no_alias():
    """The placeholder HA stores for the entity name must not reach the prompt."""
    hass = MagicMock()
    hass.states.async_all.return_value = [
        SimpleNamespace(entity_id="light.office", name="Licht Büro", state="on")
    ]
    registry = MagicMock()
    registry.async_get.return_value = SimpleNamespace(
        aliases=[er.COMPUTED_NAME, "Lichtbüro"]
    )

    with (
        patch(f"{HELPERS}.async_should_expose", return_value=True),
        patch(f"{HELPERS}.er.async_get", return_value=registry),
    ):
        exposed = get_exposed_entities(hass)

    assert [e["aliases"] for e in exposed] == [["Lichtbüro"]]
