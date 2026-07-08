"""Generic async repository providing CRUD + pagination for any ORM model."""
import uuid
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class PageResult(Generic[ModelType]):
    """A page of results plus pagination metadata."""

    def __init__(self, items: list[ModelType], total: int, page: int, page_size: int):
        self.items = items
        self.total = total
        self.page = page
        self.page_size = page_size
        self.total_pages = max(1, (total + page_size - 1) // page_size)


class BaseRepository(Generic[ModelType]):
    """Base data-access class. Subclass and set `model`."""

    model: type[ModelType]

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, id_: uuid.UUID) -> ModelType | None:
        result = await self.db.execute(select(self.model).where(self.model.id == id_))
        return result.scalar_one_or_none()

    async def create(self, **kwargs: Any) -> ModelType:
        instance = self.model(**kwargs)
        self.db.add(instance)
        await self.db.flush()
        await self.db.refresh(instance)
        return instance

    async def update(self, instance: ModelType, **kwargs: Any) -> ModelType:
        for key, value in kwargs.items():
            setattr(instance, key, value)
        await self.db.flush()
        await self.db.refresh(instance)
        return instance

    async def delete(self, instance: ModelType) -> None:
        await self.db.delete(instance)
        await self.db.flush()

    async def paginate(
        self, stmt: Select, page: int = 1, page_size: int = 20
    ) -> PageResult[ModelType]:
        """Paginate an arbitrary SELECT statement built by the caller."""
        page = max(1, page)
        page_size = max(1, page_size)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await self.db.execute(count_stmt)).scalar_one()

        paged_stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        items = list((await self.db.execute(paged_stmt)).scalars().all())

        return PageResult(items=items, total=total, page=page, page_size=page_size)
