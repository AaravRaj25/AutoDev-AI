"""Data access for Repository (codebase) rows.

Named RepositoryRepository because it is the repository-pattern class for
the `Repository` (codebase) domain model — not the most elegant name in
software history, but the least ambiguous one.
"""
import uuid

from sqlalchemy import select

from app.models.repository import Repository
from app.repositories.base import BaseRepository, PageResult


class RepositoryRepository(BaseRepository[Repository]):
    model = Repository

    async def list_for_owner(
        self, owner_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> PageResult[Repository]:
        stmt = (
            select(Repository)
            .where(Repository.owner_id == owner_id)
            .order_by(Repository.created_at.desc())
        )
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def get_owned(self, repo_id: uuid.UUID, owner_id: uuid.UUID) -> Repository | None:
        result = await self.db.execute(
            select(Repository).where(
                Repository.id == repo_id, Repository.owner_id == owner_id
            )
        )
        return result.scalar_one_or_none()
