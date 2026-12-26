"""The first request must not import anything: Home Assistant reports that as a blocking call in the event loop."""

import subprocess
import sys

SCRIPT = """
import asyncio, importlib
from openai import APIConnectionError
from custom_components.extended_openai_conversation.helpers import AsyncAzureOpenAI, AsyncOpenAI

calls = []
real = importlib.import_module
importlib.import_module = lambda *a: (calls.append(a), real(*a))[1]


async def main():
    clients = (
        AsyncOpenAI(api_key="x", base_url="http://127.0.0.1:9/v1", max_retries=0),
        AsyncAzureOpenAI(api_key="x", azure_endpoint="http://127.0.0.1:9", api_version="1", max_retries=0),
    )
    for client in clients:
        try:
            await client.chat.completions.create(model="m", messages=[], stream=True)
        except APIConnectionError:
            pass
        else:
            raise AssertionError("request was not attempted")


asyncio.run(main())
assert not calls, calls
"""


def test_first_request_imports_nothing() -> None:
    """Runs in a fresh process, other tests may have loaded the module already."""
    result = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, timeout=50)
    assert result.returncode == 0, result.stderr
