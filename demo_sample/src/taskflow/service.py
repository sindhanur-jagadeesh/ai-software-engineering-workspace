from .models import Task
from .utils import normalize_title


class TaskService:
    def __init__(self) -> None:
        self._tasks: dict[int, Task] = {}
        self._next_id = 1

    def create_task(self, title: str, tags: list[str] | None = None) -> Task:
        task = Task(
            task_id=self._next_id,
            title=normalize_title(title),
            tags=list(tags or []),
        )
        self._tasks[task.task_id] = task
        self._next_id += 1
        return task

    def complete_task(self, task_id: int) -> Task:
        task = self._tasks[task_id]
        task.mark_done()
        return task

    def list_open(self) -> list[Task]:
        return [task for task in self._tasks.values() if not task.completed]
