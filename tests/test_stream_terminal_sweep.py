"""Terminal sweep: an errored run settles tasks and tool cards."""

import pytest

from nicegui_ai.adapters.base import BaseStreamAdapter
from nicegui_ai.schema import AgUiEvent, AgUiEventType, ToolCall, ToolStatus
from nicegui_ai.stream import StreamBridge


class ScriptedAdapter(BaseStreamAdapter):
    def __init__(self, events):
        super().__init__(source=None)
        self._events = events

    async def stream_events(self):
        for event in self._events:
            yield event


class RaisingAdapter(BaseStreamAdapter):
    async def stream_events(self):
        yield AgUiEvent(type=AgUiEventType.RUN_STARTED, metadata={})
        raise RuntimeError("source died")


class FakeHandle:
    def __init__(self):
        self.completed = False

    def complete(self):
        self.completed = True


class FakeCard:
    def __init__(self, status=ToolStatus.EXECUTING):
        self.tool_call = ToolCall(id="t1", name="search", status=status)
        self.failed_with = None

    def fail(self, message):
        self.tool_call.status = ToolStatus.FAILED
        self.failed_with = message


async def test_adapter_run_error_fails_executing_tool_calls():
    adapter = ScriptedAdapter(
        [
            AgUiEvent(
                type=AgUiEventType.TOOL_CALL_START,
                tool_call_id="t1",
                tool_name="search",
                args={},
                metadata={},
            ),
            AgUiEvent(
                type=AgUiEventType.RUN_ERROR, error="boom", metadata={}
            ),
        ]
    )
    await adapter.collect()
    assert adapter.error == "boom"
    assert adapter.tool_calls[0].status == ToolStatus.FAILED


def test_bridge_run_error_completes_tasks_and_fails_cards():
    bridge = StreamBridge()
    handle = FakeHandle()
    card = FakeCard()
    bridge._active_tasks["a1"] = handle
    bridge._tool_cards["t1"] = card
    bridge._dispatch_event(
        AgUiEvent(type=AgUiEventType.RUN_ERROR, error="boom", metadata={})
    )
    assert handle.completed
    assert bridge._active_tasks == {}
    assert card.tool_call.status == ToolStatus.FAILED
    assert card.failed_with == "boom"


def test_bridge_clean_finish_leaves_cards_for_the_host():
    bridge = StreamBridge()
    handle = FakeHandle()
    card = FakeCard()
    bridge._active_tasks["a1"] = handle
    bridge._tool_cards["t1"] = card
    bridge._dispatch_event(
        AgUiEvent(type=AgUiEventType.RUN_FINISHED, metadata={})
    )
    assert handle.completed
    assert bridge._active_tasks == {}
    assert card.tool_call.status == ToolStatus.EXECUTING
    assert card.failed_with is None


async def test_bridge_consume_exception_settles_then_reraises():
    bridge = StreamBridge()
    handle = FakeHandle()
    card = FakeCard()
    bridge._active_tasks["a1"] = handle
    bridge._tool_cards["t1"] = card
    with pytest.raises(RuntimeError, match="source died"):
        await bridge.consume(RaisingAdapter(source=None))
    assert handle.completed
    assert bridge._active_tasks == {}
    assert card.tool_call.status == ToolStatus.FAILED
    assert card.failed_with == "source died"
