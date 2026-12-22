import os
import tempfile
import threading
import unittest

from slotsure import ReservationService, SlotUnavailableError


class ReservationServiceTests(unittest.TestCase):
    def setUp(self):
        handle, self.database = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        os.unlink(self.database)
        self.service = ReservationService(self.database)

    def tearDown(self):
        if os.path.exists(self.database):
            os.unlink(self.database)

    def test_overlapping_slots_are_rejected(self):
        self.service.create_slot(
            "doctor-1", "Consultation", "2026-12-23T10:00:00", "2026-12-23T11:00:00", 1
        )

        with self.assertRaises(SlotUnavailableError):
            self.service.create_slot(
                "doctor-1", "Overlap", "2026-12-23T10:30:00", "2026-12-23T11:30:00", 1
            )

    def test_only_one_reservation_wins_for_last_capacity(self):
        slot = self.service.create_slot(
            "doctor-1", "Consultation", "2026-12-23T10:00:00", "2026-12-23T11:00:00", 1
        )
        outcomes = []

        def reserve(customer_id):
            try:
                reservation = self.service.reserve(slot["id"], customer_id, customer_id)
                outcomes.append(("confirmed", reservation["id"]))
            except SlotUnavailableError:
                outcomes.append(("full", None))

        threads = [threading.Thread(target=reserve, args=(f"customer-{number}",)) for number in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len([state for state, _ in outcomes if state == "confirmed"]), 1)
        self.assertEqual(len([state for state, _ in outcomes if state == "full"]), 7)


if __name__ == "__main__":
    unittest.main()
