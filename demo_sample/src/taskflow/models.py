from dataclasses import dataclass, field


@dataclass
class Task:
    task_id: int
    title: str
    completed: bool = False
    tags: list[str] = field(default_factory=list)

    def mark_done(self) -> None:
        self.completed = True
