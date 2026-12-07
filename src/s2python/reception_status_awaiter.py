"""ReceptationStatusAwaiter class which notifies any coroutine waiting for a certain reception status message.

Copied from
https://github.com/flexiblepower/s2-analyzer/blob/main/backend/s2_analyzer_backend/reception_status_awaiter.py under
Apache2 license on 31-08-2024.
"""

import asyncio
import logging
import uuid
from contextlib import contextmanager
from typing import Dict, Iterator

from s2python.common import ReceptionStatus

logger = logging.getLogger("s2python")


class ReceptionStatusAwaiter:
    """Hand each `ReceptionStatus` to the coroutine expecting it, by subject message ID.

    A reception status that nobody expects is dropped."""

    awaiting: Dict[uuid.UUID, asyncio.Future[ReceptionStatus]]

    def __init__(self) -> None:
        self.awaiting = {}

    @contextmanager
    def expect(
        self, message_id: uuid.UUID
    ) -> Iterator[asyncio.Future[ReceptionStatus]]:
        """Yield a future for the reception status of message_id, while the context lasts.

        Enter before sending the message: its status may arrive during the send.
        Raises RuntimeError if message_id is already expected.
        """
        if message_id in self.awaiting:
            raise RuntimeError(
                f"Already expecting a ReceptionStatus for message_id {message_id}"
            )

        self.awaiting[message_id] = asyncio.get_running_loop().create_future()
        try:
            yield self.awaiting[message_id]
        finally:
            del self.awaiting[message_id]

    def receive_reception_status(self, reception_status: ReceptionStatus) -> None:
        if not isinstance(reception_status, ReceptionStatus):
            raise RuntimeError(
                f"Expected a ReceptionStatus but received message {reception_status}"
            )

        reception_status_future = self.awaiting.get(reception_status.subject_message_id)
        if reception_status_future is None or reception_status_future.done():
            logger.debug(
                "Dropping unexpected reception status for %s",
                reception_status.subject_message_id,
            )
        else:
            reception_status_future.set_result(reception_status)
