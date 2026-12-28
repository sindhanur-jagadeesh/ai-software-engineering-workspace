from taskflow.service import TaskService


def test_create_and_complete_task() -> None:
    service = TaskService()
    task = service.create_task("  Review pull request  ", tags=["backend"])
    assert task.title == "Review pull request"
    assert len(service.list_open()) == 1

    service.complete_task(task.task_id)
    assert len(service.list_open()) == 0
