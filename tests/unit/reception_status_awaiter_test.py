"""Tests for ReceptionStatusAwaiter.

Copied from
https://github.com/flexiblepower/s2-analyzer/blob/main/backend/test/s2_analyzer_backend/reception_status_awaiter_test.py
under Apache2 license on 31-08-2024.
"""

import datetime
import uuid
from unittest import IsolatedAsyncioTestCase

from s2python.common import (
    ReceptionStatus,
    ReceptionStatusValues,
    InstructionStatus,
    InstructionStatusUpdate,
)
from s2python.reception_status_awaiter import ReceptionStatusAwaiter


class ReceptionStatusAwaiterTest(IsolatedAsyncioTestCase):
    async def test__expect__receive_while_expecting(self) -> None:
        # Arrange
        awaiter = ReceptionStatusAwaiter()
        message_id = uuid.uuid4()
        s2_reception_status = ReceptionStatus(  # pyright: ignore[reportCallIssue]
            subject_message_id=message_id, status=ReceptionStatusValues.OK
        )

        # Act
        with awaiter.expect(message_id) as reception_status_future:
            should_be_waiting_still = not reception_status_future.done()
            awaiter.receive_reception_status(s2_reception_status)
            received_s2_reception_status = await reception_status_future

        # Assert
        self.assertTrue(should_be_waiting_still)
        self.assertEqual(s2_reception_status, received_s2_reception_status)
        self.assertEqual(awaiter.awaiting, {})

    async def test__expect__raises_when_already_expected(self) -> None:
        # Arrange
        awaiter = ReceptionStatusAwaiter()
        message_id = uuid.uuid4()

        # Act / Assert
        with awaiter.expect(message_id):
            with self.assertRaises(RuntimeError):
                with awaiter.expect(message_id):
                    pass
            still_expected = message_id in awaiter.awaiting

        self.assertTrue(still_expected)

    async def test__expect__no_longer_expected_after_error(self) -> None:
        # Arrange
        awaiter = ReceptionStatusAwaiter()

        # Act
        with self.assertRaises(ValueError):
            with awaiter.expect(uuid.uuid4()):
                raise ValueError()

        # Assert
        self.assertEqual(awaiter.awaiting, {})

    async def test__receive_reception_status__wrong_message(self):
        # Arrange
        awaiter = ReceptionStatusAwaiter()
        s2_msg = InstructionStatusUpdate(
            message_id=uuid.uuid4(),
            instruction_id=uuid.uuid4(),
            status_type=InstructionStatus.NEW,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
        )

        # Act / Assert
        with self.assertRaises(RuntimeError):
            awaiter.receive_reception_status(s2_msg)  # type: ignore[arg-type]

    async def test__receive_reception_status__drops_duplicate(self) -> None:
        # Arrange
        awaiter = ReceptionStatusAwaiter()
        message_id = uuid.uuid4()
        s2_reception_status = ReceptionStatus(  # pyright: ignore[reportCallIssue]
            subject_message_id=message_id, status=ReceptionStatusValues.OK
        )
        duplicate = ReceptionStatus(  # pyright: ignore[reportCallIssue]
            subject_message_id=message_id, status=ReceptionStatusValues.TEMPORARY_ERROR
        )

        # Act
        with awaiter.expect(message_id) as reception_status_future:
            awaiter.receive_reception_status(s2_reception_status)
            awaiter.receive_reception_status(duplicate)

        # Assert
        self.assertEqual(s2_reception_status, reception_status_future.result())

    async def test__receive_reception_status__drops_unexpected(self) -> None:
        # Arrange
        awaiter = ReceptionStatusAwaiter()
        s2_reception_status = ReceptionStatus(  # pyright: ignore[reportCallIssue]
            subject_message_id=uuid.uuid4(), status=ReceptionStatusValues.OK
        )

        # Act
        awaiter.receive_reception_status(s2_reception_status)

        # Assert
        self.assertEqual(awaiter.awaiting, {})
