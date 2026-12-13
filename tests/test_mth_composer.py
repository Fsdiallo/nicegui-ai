"""Tests for mth composer module."""

import gc
from typing import Any

from nicegui import ui

from nicegui_ai.mth.composer import MthComposer, MthModelSelectDialog
from nicegui_ai.mth.state import MthAppState, MthModelOption


def test_mth_composer_init():
    composer = MthComposer()
    assert composer is not None


def test_mth_composer_model_catalog_grouping_and_fallback():
    """set_available_models groups by provider and falls back when unserved."""
    from nicegui_ai.mth.state import MthModelOption

    composer = MthComposer()
    assert composer.available_models == []

    options = [
        MthModelOption(
            provider="pollinations", id="openai-fast", name="openai-fast", badge="Free"
        ),
        MthModelOption(
            provider="openrouter",
            id="nvidia/nemotron-3.5-super-vl:free",
            name="NVIDIA: Nemotron 3.5 Super VL (free)",
            badge="Free",
        ),
        MthModelOption(
            provider="openrouter", id="google/gemma-4-31b-it:free", badge="Free"
        ),
    ]
    composer.current_model = "claude-3-5-sonnet"
    composer.set_available_models(options)
    assert composer.current_model == "openai-fast"  # unserved -> first discovered

    groups = dict(composer._model_options_by_provider())
    assert list(groups) == ["pollinations", "openrouter"]
    assert groups["openrouter"][1].label() == "google/gemma-4-31b-it:free"

    composer.set_available_models(
        [MthModelOption(provider="mock", id="default-chat")], current="default-chat"
    )
    assert composer.current_model == "default-chat"


def test_mth_composer_empty_catalog_keeps_last_selection():
    """An empty host catalog is truthful: no fake entries, last pick retained."""
    from nicegui_ai.mth.state import MthModelOption

    composer = MthComposer(
        current_model="default-chat",
        available_models=[MthModelOption(provider="mock", id="default-chat")],
    )
    composer.set_available_models([])
    assert composer.available_models == []
    assert composer.current_model == "default-chat"


def test_mth_composer_dsh_parity_interactions():
    """Verify >4 models search pane, /model-/plan-/goal, busy queue, question takeover, risk confirm."""
    from nicegui_ai.mth.state import MthModelOption

    sent: list[str] = []
    queued: list[str] = []
    answers: list[dict] = []
    goals: list[str] = []
    composer = MthComposer(
        on_send=lambda t: sent.append(t),
        on_queue_message=lambda m: queued.append(m.text),
        on_goal_change=lambda g: goals.append(g.objective),
    )

    # > 4 models triggers inline search pane
    many = [
        MthModelOption(
            provider="openrouter", id=f"m-{i}", name=f"Model {i}", badge="Free"
        )
        for i in range(6)
    ]
    composer.set_available_models(many)
    assert composer._selected_model_option() is not None
    assert composer._selected_model_option().id == "m-0"

    # /model, /plan, /goal dispatch locally instead of sending chat prompt
    composer.set_text("/model")
    composer.submit()
    assert sent == []
    composer.set_text("/plan")
    composer.submit()
    assert composer.plan_mode is True
    assert sent == []
    composer.set_text("/goal")
    composer.submit()
    assert sent == []

    # Busy-Enter queue mode enqueues and pop_next_queued drains
    composer.set_running(True)
    composer.set_busy_send_mode("queue")
    composer.set_text("queued follow-up")
    composer.submit()
    assert sent == []
    assert queued == ["queued follow-up"]
    nxt = composer.pop_next_queued()
    assert nxt is not None and nxt.text == "queued follow-up"
    assert composer.pop_next_queued() is None

    # Busy-Enter steer mode sends immediately
    composer.set_busy_send_mode("steer")
    composer.set_text("steer now")
    composer.submit()
    assert sent == ["steer now"]
    composer.set_running(False)

    # @ reference live filtering & insertion
    composer.input.set_value("check @READ")
    composer._handle_input_change(None)
    composer._insert_reference("README.md")
    assert "@README.md" in (composer.input.value or "")

    # Permission risk dialog for elevated presets
    composer._request_permission_change("full-access")
    composer._request_permission_change("read-only")
    assert composer.permission_preset == "read-only"

    # User question takeover + settle
    composer.show_user_question(
        "q-1",
        "Which mode?",
        options=["Fast", "Thorough"],
        on_answer=lambda p: answers.append(p),
    )
    composer._settle_question(
        "q-1",
        {"questionId": "q-1", "selected": ["Fast"]},
        on_answer=lambda p: answers.append(p),
    )
    composer._settle_question("q-2", None, on_answer=lambda p: answers.append(p))
    assert answers[0]["selected"] == ["Fast"]
    assert answers[1]["skipped"] is True

    # Goal toggle/clear notify callback
    composer._toggle_goal_pause()
    composer._clear_goal()
    assert len(goals) >= 2


def test_mth_composer_submit_avoids_double_send_with_attachment_callback() -> None:
    """submit() calls on_send_with_attachments exclusively when both handlers are set."""
    from nicegui import ui

    from nicegui_ai.mth import MthApp
    from nicegui_ai.mth.state import MthAttachment

    sent_plain: list[str] = []
    sent_with_attachments: list[tuple[str, list[MthAttachment]]] = []

    composer = MthComposer(
        on_send=lambda text: sent_plain.append(text),
        on_send_with_attachments=lambda text, atts: sent_with_attachments.append(
            (text, atts)
        ),
    )
    composer.set_text("hello world")
    composer.submit()
    assert sent_plain == []
    assert len(sent_with_attachments) == 1
    assert sent_with_attachments[0] == ("hello world", [])

    att = MthAttachment(
        id="att-1",
        name="note.png",
        media_type="image/png",
        size_bytes=4,
        data_b64="AAAA",
    )
    composer.attachments.append(att)
    composer.set_text("with image")
    composer.submit()
    assert sent_plain == []
    assert len(sent_with_attachments) == 2
    assert sent_with_attachments[1] == ("with image", [att])

    # Fallback: on_send still fires when on_send_with_attachments is absent.
    fallback_plain: list[str] = []
    fallback_composer = MthComposer(on_send=lambda text: fallback_plain.append(text))
    fallback_composer.set_text("only plain")
    fallback_composer.submit()
    assert fallback_plain == ["only plain"]

    # End-to-end through MthApp (which registers both composer callbacks):
    app_plain: list[str] = []
    app_with_att: list[tuple[str, list[dict[str, object]]]] = []
    with ui.column():
        app = MthApp(
            on_send_prompt=lambda text: app_plain.append(text),
            on_send_with_attachments=lambda text, imgs: app_with_att.append(
                (text, imgs)
            ),
        )
        sess = app.state.create_session("Test", workspace="/tmp")
        initial_turns = len(sess.turns)
        app.composer.set_text("single submit")
        app.composer.submit()
        assert len(sess.turns) == initial_turns + 1
        assert app_plain == []
        assert app_with_att == [("single submit", [])]


def _label_texts(element: object) -> list[str]:
    return [
        str(descendant.text)
        for descendant in element.descendants()  # type: ignore[attr-defined]
        if isinstance(descendant, ui.label)
    ]


def _button_texts(element: object) -> list[str]:
    return [
        str(descendant.text)
        for descendant in element.descendants()  # type: ignore[attr-defined]
        if isinstance(descendant, ui.button) and getattr(descendant, "text", "")
    ]


def _router_option() -> MthModelOption:
    """Free router model: declares no reasoning efforts (settled contract)."""
    return MthModelOption(
        provider="kilo",
        id="kilo-auto/free",
        name="Kilo Auto (Free)",
        free=True,
    )


def _pinned_option() -> MthModelOption:
    """Pinned model declaring only low/high efforts."""
    return MthModelOption(
        provider="openrouter",
        id="pinned/model",
        name="Pinned Model",
        reasoning_efforts=("low", "high"),
    )


def test_mth_model_option_free_and_efforts_defaults() -> None:
    router = MthModelOption(provider="kilo", id="kilo-auto/free")
    assert router.reasoning_efforts == ()
    assert router.free is False

    pinned = _pinned_option()
    assert pinned.free is False
    assert pinned.reasoning_efforts == ("low", "high")
    assert pinned.effective_effort("low") == "low"
    assert pinned.effective_effort("medium") == ""
    assert router.effective_effort("high") == ""


def test_mth_composer_no_effort_model_clears_effort_and_hides_controls() -> None:
    changes: list[tuple[str, str]] = []
    with ui.column():
        composer = MthComposer(on_model_change=lambda m, e: changes.append((m, e)))
        composer.set_available_models(
            [_pinned_option(), _router_option()], current="pinned/model"
        )
        composer._handle_model_selected("pinned/model", "high")
        assert composer.reasoning_effort == "high"
        assert changes[-1] == ("pinned/model", "high")
        pinned_texts = _label_texts(composer.model_btn)
        assert "Effort" in pinned_texts
        assert "High" in pinned_texts
        assert "Medium" not in pinned_texts

        composer._handle_model_selected("kilo-auto/free", composer.reasoning_effort)
        assert composer.current_model == "kilo-auto/free"
        assert composer.reasoning_effort == ""
        assert changes[-1] == ("kilo-auto/free", "")
        router_texts = _label_texts(composer.model_btn)
        assert "Kilo Auto (Free)" in router_texts
        assert "Free" in router_texts
        assert "Effort" not in router_texts
        assert "High" not in router_texts


def test_mth_composer_declaring_model_rejects_undeclared_effort() -> None:
    changes: list[tuple[str, str]] = []
    with ui.column():
        composer = MthComposer(on_model_change=lambda m, e: changes.append((m, e)))
        composer.set_available_models([_pinned_option()], current="pinned/model")
        composer._handle_model_selected("pinned/model", "medium")
        assert composer.reasoning_effort == ""
        assert changes[-1] == ("pinned/model", "")


def test_mth_model_dialog_efforts_follow_selected_model() -> None:
    selected: list[tuple[str, str]] = []
    with ui.column():
        dialog = MthModelSelectDialog(
            current_model="kilo-auto/free",
            available_models=[_router_option(), _pinned_option()],
            reasoning_effort="high",
            on_select=lambda m, e: selected.append((m, e)),
        )
        # Router selected: stale effort cleared, no effort controls offered.
        assert dialog.reasoning_effort == ""
        assert "Reasoning effort" not in _label_texts(dialog)
        assert _button_texts(dialog) == ["Apply"]
        assert _label_texts(dialog).count("Free") == 1
        dialog._set_effort("high")
        assert dialog.reasoning_effort == ""

        dialog._select_model("pinned/model")
        assert "Reasoning effort" in _label_texts(dialog)
        offered = [t for t in _button_texts(dialog) if t in {"Low", "Medium", "High"}]
        assert offered == ["Low", "High"]
        dialog._set_effort("low")
        assert dialog.reasoning_effort == "low"

        dialog._select_model("kilo-auto/free")
        assert dialog.reasoning_effort == ""
        assert "Reasoning effort" not in _label_texts(dialog)
        dialog._confirm()
        assert selected == [("kilo-auto/free", "")]


def test_mth_composer_free_badge_rendering() -> None:
    legacy_free = MthModelOption(
        provider="openrouter",
        id="legacy/free",
        name="Legacy Free",
        badge="Free",
        free=True,
    )
    paid = MthModelOption(
        provider="openrouter",
        id="paid/model",
        name="Paid Model",
        reasoning_efforts=("low", "medium", "high"),
    )
    with ui.column():
        composer = MthComposer()
        composer.set_available_models([legacy_free, paid], current="paid/model")
        # Picker lists both: legacy Free badge rendered once, never duplicated.
        assert _label_texts(composer.model_btn).count("Free") == 1

        dialog = MthModelSelectDialog(
            current_model="paid/model",
            available_models=[legacy_free, paid],
            reasoning_effort="low",
            on_select=lambda m, e: None,
        )
        assert _label_texts(dialog).count("Free") == 1


def test_mth_app_state_model_selection_clears_effort() -> None:
    assert (
        MthAppState(
            available_models=[_router_option()], current_model="kilo-auto/free"
        ).reasoning_effort
        == ""
    )
    state = MthAppState(
        available_models=[_pinned_option(), _router_option()],
        current_model="pinned/model",
    )
    state.set_reasoning_effort("high")
    assert state.reasoning_effort == "high"
    state.set_model("kilo-auto/free")
    assert state.reasoning_effort == ""
    state.set_reasoning_effort("high")
    assert state.reasoning_effort == ""

    # A model absent from the catalog keeps the legacy pass-through behaviour.
    state.set_model("ghost/model")
    state.set_reasoning_effort("high")
    assert state.reasoning_effort == "high"
    state.set_model("pinned/model")
    assert state.reasoning_effort == "high"
    state.set_reasoning_effort("medium")
    assert state.reasoning_effort == ""


def test_mth_app_model_change_clears_state_effort_for_router() -> None:
    from nicegui_ai.mth.app import MthApp

    with ui.column():
        app = MthApp(
            state=MthAppState(
                available_models=[_pinned_option(), _router_option()],
                current_model="pinned/model",
            )
        )
        app._handle_model_change("pinned/model", "high")
        assert app.state.reasoning_effort == "high"
        app._handle_model_change("kilo-auto/free", "high")
        assert app.state.current_model == "kilo-auto/free"
        assert app.state.reasoning_effort == ""


def test_set_running_from_deleted_slot_does_not_raise() -> None:
    """set_running must not mint a fresh Tooltip element on every toggle.

    The send button's tooltip is created once at build; recreating it per
    turn-end raised ``RuntimeError: The parent element this slot belongs
    to has been deleted`` when turn-end delivery ran inside a detached
    replay task whose captured slot was already torn down — aborting the
    replay batch (and leaking a tooltip element per turn besides).
    """
    composer = MthComposer()

    def _deleted_slot() -> Any:
        with ui.column() as container:
            ui.label("slot-mate")
        slot = container.default_slot
        container.delete()
        return slot

    slot = _deleted_slot()
    gc.collect()  # drop the weakref: slot.parent now raises, as live
    with slot:  # deleted-slot context, like replay delivery
        composer.set_running(False)
        composer.set_running(True)
        composer.set_running(False)
