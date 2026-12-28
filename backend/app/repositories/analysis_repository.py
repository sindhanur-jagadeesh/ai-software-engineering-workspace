from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import RepositoryAnalysis


class AnalysisRepository:
    def get_by_repository_id(
        self,
        db: Session,
        repository_id: int,
    ) -> RepositoryAnalysis | None:
        statement = select(RepositoryAnalysis).where(
            RepositoryAnalysis.repository_id == repository_id
        )
        return db.execute(statement).scalar_one_or_none()

    def upsert(
        self,
        db: Session,
        repository_id: int,
        payload: dict,
        *,
        commit: bool = False,
    ) -> RepositoryAnalysis:
        existing = self.get_by_repository_id(db=db, repository_id=repository_id)
        if existing is None:
            analysis = RepositoryAnalysis(repository_id=repository_id, **payload)
            db.add(analysis)
        else:
            for key, value in payload.items():
                setattr(existing, key, value)
            analysis = existing

        if commit:
            db.commit()
            db.refresh(analysis)
        else:
            db.flush()

        return analysis

    def delete_by_repository_id(
        self,
        db: Session,
        repository_id: int,
        *,
        commit: bool = False,
    ) -> None:
        db.execute(
            delete(RepositoryAnalysis).where(RepositoryAnalysis.repository_id == repository_id)
        )
        if commit:
            db.commit()
