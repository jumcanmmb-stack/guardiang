"""Tests for date-specific planner behavior."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from guardian.planner.repository import PlannerRepository


class PlannerRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self._temporary_directory.name) / "guardian.sqlite3"
        self.repository = PlannerRepository(self.database_path)
        self.plan_date = date(2026, 12, 7)

    def tearDown(self) -> None:
        self._temporary_directory.cleanup()

    def test_tasks_are_saved_for_the_selected_date(self) -> None:
        self.repository.add_task(self.plan_date, "  Applied Mathematics  ", 120)

        plan = self.repository.get_plan(self.plan_date)
        other_day = self.repository.get_plan(date(2026, 12, 8))

        self.assertEqual(plan.tasks[0].title, "Applied Mathematics")
        self.assertEqual(plan.tasks[0].planned_minutes, 120)
        self.assertEqual(plan.planned_minutes, 120)
        self.assertEqual(other_day.tasks, ())

    def test_edit_completion_and_current_task(self) -> None:
        task_id = self.repository.add_task(self.plan_date, "Python", 60)
        self.repository.edit_task(task_id, "Python project", 90)
        self.repository.set_current_task(task_id)

        current = self.repository.get_plan(self.plan_date).current_task
        self.assertIsNotNone(current)
        self.assertEqual(current.title, "Python project")
        self.assertEqual(current.planned_minutes, 90)

        self.repository.set_task_complete(task_id, True)
        completed = self.repository.get_plan(self.plan_date).tasks[0]
        self.assertTrue(completed.is_complete)
        self.assertFalse(completed.is_current)
        with self.assertRaises(ValueError):
            self.repository.set_current_task(task_id)

    def test_only_one_task_can_be_current_per_plan(self) -> None:
        first = self.repository.add_task(self.plan_date, "First", 30)
        second = self.repository.add_task(self.plan_date, "Second", 45)

        self.repository.set_current_task(first)
        self.repository.set_current_task(second)
        plan = self.repository.get_plan(self.plan_date)

        self.assertEqual([task.id for task in plan.tasks if task.is_current], [second])

    def test_reorder_and_delete_keep_positions_contiguous(self) -> None:
        first = self.repository.add_task(self.plan_date, "First", 30)
        second = self.repository.add_task(self.plan_date, "Second", 30)
        third = self.repository.add_task(self.plan_date, "Third", 30)

        self.repository.reorder_task(third, 0)
        self.repository.delete_task(second)
        tasks = self.repository.get_plan(self.plan_date).tasks

        self.assertEqual([task.title for task in tasks], ["Third", "First"])
        self.assertEqual([task.position for task in tasks], [0, 1])

    def test_invalid_task_data_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.add_task(self.plan_date, "   ", 30)
        with self.assertRaises(ValueError):
            self.repository.add_task(self.plan_date, "Python", 0)
        with self.assertRaises(TypeError):
            self.repository.add_task(self.plan_date, "Python", True)
        with self.assertRaises(TypeError):
            self.repository.get_plan(datetime(2026, 12, 7))


if __name__ == "__main__":
    unittest.main()
