"""An update check whose controller has gone before its answer comes back.

The tray holds the controller and lets go of it when EDCA quits, while the
launch check may still be waiting on GitHub. The worker then emitted its
answer through a controller Qt had already deleted; the thread died with
"Signal source has been deleted". Nobody is left to tell, so the answer is
dropped; what must not happen is an exception escaping a thread this
application started.

Like the rest of this suite it runs no event loop: the emit fails before any
delivery would be attempted, so none is needed to see it.
"""

from __future__ import annotations

import threading

import shiboken6

from src.runtime.update_check import UpdateCheckController
from src.services.update_service import UpdateService, platform_key_for

CURRENT = "1.0.0"
# Far longer than a check against a stand-in takes, so only a hang reaches it.
WAIT_SECONDS = 5


class HeldSource:
    """A release source that answers only once the test lets it."""

    def __init__(self) -> None:
        self.asked = threading.Event()
        self.answer = threading.Event()
        self.worker: threading.Thread | None = None

    def latest_release(self) -> None:
        """Say it has been asked, then wait to be allowed to answer."""
        self.worker = threading.current_thread()
        self.asked.set()
        self.answer.wait(WAIT_SECONDS)


def test_an_answer_with_nowhere_to_go_is_dropped_not_raised(monkeypatch) -> None:
    escaped: list[BaseException | None] = []
    monkeypatch.setattr(
        threading, "excepthook", lambda raised: escaped.append(raised.exc_value)
    )
    source = HeldSource()
    controller = UpdateCheckController(
        service=UpdateService(
            source=source,
            current_version=CURRENT,
            platform_key=platform_key_for("win32"),
        ),
        load_skipped=lambda: None,
        save_skipped=lambda version: None,
    )
    controller.check_manually()
    assert source.asked.wait(WAIT_SECONDS), "the check never started"
    shiboken6.delete(controller)
    source.answer.set()
    source.worker.join(WAIT_SECONDS)
    assert not source.worker.is_alive(), "the check never finished"
    assert escaped == []
