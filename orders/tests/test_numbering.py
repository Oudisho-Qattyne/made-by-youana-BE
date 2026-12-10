import threading

from django.db import connection, transaction
from django.test import TransactionTestCase

from orders.models import OrderSequence
from orders.services.numbering import next_order_number


class OrderNumberTests(TransactionTestCase):
    def test_numbers_start_at_one_per_year(self):
        with transaction.atomic():
            self.assertEqual(next_order_number(2025), "BR-2025-0001")
        with transaction.atomic():
            self.assertEqual(next_order_number(2025), "BR-2025-0002")
        with transaction.atomic():
            self.assertEqual(next_order_number(2026), "BR-2026-0001")
        self.assertEqual(OrderSequence.objects.count(), 2)

    def test_parallel_callers_get_unique_sequential_numbers(self):
        results: list[str] = []
        errors: list[BaseException] = []
        lock = threading.Lock()

        def worker():
            try:
                for attempt in range(5):
                    try:
                        with transaction.atomic():
                            number = next_order_number(2031)
                        with lock:
                            results.append(number)
                        return
                    except Exception:  # sqlite may need a retry
                        connection.close()
                        if attempt == 4:
                            raise
            except BaseException as error:  # pragma: no cover - reported below
                with lock:
                    errors.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(errors, [])
        self.assertEqual(
            sorted(results), [f"BR-2031-{index:04d}" for index in range(1, 6)]
        )
