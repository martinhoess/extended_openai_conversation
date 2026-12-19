# extended_openai_conversation (Fork, Branch `mh`) — Verify-Kontrakt

## Prüfen

```bash
uv run --no-project --python 3.14 --with pytest --with pytest-asyncio --with pytest-timeout \
  --with pytest-homeassistant-custom-component --with openai --with voluptuous-openapi --with PyYAML \
  --with hassil --with home-assistant-intents --with gazetteer-matcher --with bs4 --with xmltodict \
  --with PyTurboJPEG python -m pytest tests -q -p no:cacheprovider --timeout=60
uvx ruff check custom_components/
```

Erwartet: alle Tests grün. `ruff` meldet seit dem Upstream-Stand einen F401 in `entity.py` (`voluptuous_openapi.convert`),
der zählt nicht als Befund.

## Ausrollen

Home Assistant installiert die Integration über den Marketplace aus dem Branch `mh` (ohne Releases, Stand = Commit).
Nach dem Push: Update im Marketplace auf den neuen Commit, dann Neustart von Home Assistant, nur nach Zustimmung.
Belegen: installierte Version im Marketplace = Commit-Hash, ein `ai_task.generate_data`-Aufruf antwortet.
