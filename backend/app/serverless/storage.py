"""Files kept in PostgreSQL, for hosts with no object storage (ADR-074).

Same interface as :class:`ObjectStorage`; access is still only through the API after an ACL
check. Meant for small deployments: the files count against the database size.
"""

from __future__ import annotations

import io
from collections.abc import Iterator
from typing import BinaryIO

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.db import sync_session_scope
from app.core.storage import ObjectStorage, ObjectStream, StoredObject
from app.models.serverless import StoredFile


class _Body:
    def __init__(self, content: bytes) -> None:
        self._buffer = io.BytesIO(content)

    def iter_chunks(self, size: int) -> Iterator[bytes]:
        while chunk := self._buffer.read(size):
            yield chunk

    def close(self) -> None:
        self._buffer.close()


class DatabaseStorage(ObjectStorage):
    def __init__(self) -> None:  # deliberately no S3 client
        self.bucket = "database"

    def check_bucket(self) -> None:
        with sync_session_scope() as session:
            session.execute(select(func.count()).select_from(StoredFile).limit(1))

    def ensure_bucket(self, *, create: bool | None = None) -> bool:
        self.check_bucket()
        return True

    def _save(self, key: str, content: bytes, content_type: str) -> None:
        values = {"content": content, "content_type": content_type, "size_bytes": len(content)}
        with sync_session_scope() as session:
            session.execute(
                insert(StoredFile)
                .values(key=key, **values)
                .on_conflict_do_update(index_elements=[StoredFile.key], set_=values)
            )

    def _load(self, key: str) -> bytes:
        with sync_session_scope() as session:
            content = session.scalar(select(StoredFile.content).where(StoredFile.key == key))
        if content is None:
            raise FileNotFoundError(key)
        return content

    def put_object(self, key: str, fileobj: BinaryIO, *, content_type: str, sha256: str) -> None:
        fileobj.seek(0)
        self._save(key, fileobj.read(), content_type)

    def put_bytes(self, key: str, fileobj: BinaryIO, *, content_type: str) -> None:
        self._save(key, fileobj.read(), content_type)

    def download_to(self, key: str, fileobj: BinaryIO) -> None:
        fileobj.write(self._load(key))
        fileobj.seek(0)

    def open_object(self, key: str) -> ObjectStream:
        return ObjectStream(_Body(self._load(key)))

    def delete_object(self, key: str) -> None:
        with sync_session_scope() as session:
            session.execute(delete(StoredFile).where(StoredFile.key == key))

    def iter_objects(self, prefix: str = "") -> Iterator[StoredObject]:
        with sync_session_scope() as session:
            rows = session.execute(
                select(StoredFile.key, StoredFile.size_bytes, StoredFile.created_at)
                .where(StoredFile.key.startswith(prefix, autoescape=True))
                .order_by(StoredFile.key)
            ).all()
        for key, size, created_at in rows:
            yield StoredObject(key=key, size=size, last_modified=created_at)
