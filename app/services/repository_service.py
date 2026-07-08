"""Business logic for repository ingestion: upload, GitHub clone, structure parsing."""
import asyncio
import shutil
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError, RepositoryOperationError
from app.models.repository import Repository, RepositorySourceType, RepositoryStatus
from app.repositories.repository_repository import RepositoryRepository
from app.repositories.base import PageResult

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


class RepositoryService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repos = RepositoryRepository(db)

    def _workspace_for(self, repo_id: uuid.UUID) -> Path:
        return Path(settings.REPO_STORAGE_DIR) / str(repo_id)

    async def create_from_github(
        self, owner_id: uuid.UUID, name: str, github_url: str, description: str | None
    ) -> Repository:
        repo = await self.repos.create(
            owner_id=owner_id,
            name=name,
            description=description,
            source_type=RepositorySourceType.GITHUB,
            source_url=github_url,
            local_path="",
            status=RepositoryStatus.PENDING,
        )
        workspace = self._workspace_for(repo.id)
        workspace.parent.mkdir(parents=True, exist_ok=True)
        await self.repos.update(repo, local_path=str(workspace), status=RepositoryStatus.CLONING)

        try:
            proc = await asyncio.create_subprocess_exec(
                "git",
                "clone",
                "--depth",
                "1",
                github_url,
                str(workspace),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            _, _ = await asyncio.wait_for(
                proc.communicate(), timeout=settings.GITHUB_CLONE_TIMEOUT_SECONDS
            )
            if proc.returncode != 0:
                raise RepositoryOperationError(f"git clone failed with code {proc.returncode}")
        except TimeoutError as exc:
            await self.repos.update(
                repo, status=RepositoryStatus.FAILED, error_message="Clone timed out"
            )
            raise RepositoryOperationError("Clone timed out") from exc
        except Exception as exc:  # noqa: BLE001
            await self.repos.update(repo, status=RepositoryStatus.FAILED, error_message=str(exc))
            raise RepositoryOperationError(str(exc)) from exc

        return await self._index_repository(repo)

    async def create_from_upload(
        self, owner_id: uuid.UUID, name: str, file: UploadFile, description: str | None
    ) -> Repository:
        repo = await self.repos.create(
            owner_id=owner_id,
            name=name,
            description=description,
            source_type=RepositorySourceType.UPLOAD,
            source_url=None,
            local_path="",
            status=RepositoryStatus.PENDING,
        )
        workspace = self._workspace_for(repo.id)
        workspace.mkdir(parents=True, exist_ok=True)
        await self.repos.update(repo, local_path=str(workspace))

        zip_path = workspace.with_suffix(".zip")
        try:
            with open(zip_path, "wb") as f:
                shutil.copyfileobj(file.file, f)

            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(workspace)
        except zipfile.BadZipFile as exc:
            await self.repos.update(
                repo, status=RepositoryStatus.FAILED, error_message="Invalid zip archive"
            )
            raise RepositoryOperationError("Uploaded file is not a valid zip archive") from exc
        finally:
            zip_path.unlink(missing_ok=True)

        return await self._index_repository(repo)

    async def _index_repository(self, repo: Repository) -> Repository:
        await self.repos.update(repo, status=RepositoryStatus.INDEXING)
        root = Path(repo.local_path)

        file_count = 0
        size_bytes = 0
        language_counts: dict[str, int] = {}
        tree_lines: list[str] = []

        for path in root.rglob("*"):
            if any(part in IGNORED_DIRS for part in path.parts):
                continue
            if path.is_file():
                file_count += 1
                try:
                    size_bytes += path.stat().st_size
                except OSError:
                    pass
                ext = path.suffix.lstrip(".") or "no_ext"
                language_counts[ext] = language_counts.get(ext, 0) + 1
                tree_lines.append(str(path.relative_to(root)))

        metadata = {
            "language_breakdown": language_counts,
            "file_tree_sample": tree_lines[:500],
        }

        return await self.repos.update(
            repo,
            status=RepositoryStatus.READY,
            file_count=file_count,
            size_bytes=size_bytes,
            repo_metadata=metadata,
        )

    async def get_owned_or_404(self, repo_id: uuid.UUID, owner_id: uuid.UUID) -> Repository:
        repo = await self.repos.get_owned(repo_id, owner_id)
        if repo is None:
            raise NotFoundError("Repository", str(repo_id))
        return repo

    async def list_for_owner(
        self, owner_id: uuid.UUID, page: int, page_size: int
    ) -> PageResult[Repository]:
        return await self.repos.list_for_owner(owner_id, page=page, page_size=page_size)

    async def delete(self, repo: Repository) -> None:
        if repo.local_path and Path(repo.local_path).exists():
            shutil.rmtree(repo.local_path, ignore_errors=True)
        await self.repos.delete(repo)
