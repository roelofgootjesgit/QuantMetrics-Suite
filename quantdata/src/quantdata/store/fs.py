"""Anchored POSIX directory-handle operations for the local fixture store."""

from __future__ import annotations

import errno
import hashlib
import os
import stat
from pathlib import Path

from quantdata.errors import QuantdataError
from quantdata.store import hooks
from quantdata import reasons

_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_STAGE_FLAGS = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
_HEX64 = frozenset("0123456789abcdef")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_sha256_hex(value: str) -> bool:
    return len(value) == 64 and all(ch in _HEX64 for ch in value)


def _map_oserror(exc: OSError, *, symlink_code: str = reasons.STORE_SYMLINK) -> QuantdataError:
    if exc.errno in {errno.ELOOP, errno.EPERM} and "NOFOLLOW" in str(exc):
        return QuantdataError(symlink_code, message="symlink component denied")
    if exc.errno == errno.ELOOP:
        return QuantdataError(symlink_code, message="symlink component denied")
    if exc.errno in {errno.ENOTDIR, errno.ENOENT}:
        return QuantdataError(reasons.STORE_PATH_UNSAFE, message="path component invalid")
    return QuantdataError(reasons.STORE_WRITE_FAILED, message="filesystem operation failed")


def _fsync_fd(fd: int) -> None:
    hooks.fire("dir_fsync")
    try:
        os.fsync(fd)
    except OSError as exc:
        raise QuantdataError(
            reasons.STORE_UNSUPPORTED_PRIMITIVE,
            message="directory fsync failed",
        ) from exc


def open_root(root: str) -> int:
    if root is None or str(root).strip() == "":
        raise QuantdataError(reasons.STORE_ROOT_REQUIRED, message="explicit store root required")
    raw = str(root)
    if "\x00" in raw:
        raise QuantdataError(reasons.STORE_ROOT_INVALID, message="store root invalid")
    absolute = os.path.abspath(raw)
    try:
        fd = os.open("/", _DIR_FLAGS)
    except OSError as exc:
        raise _map_oserror(exc) from exc
    try:
        parts = Path(absolute).parts[1:]
        for part in parts:
            if part in {"", ".", ".."}:
                raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="store root traversal denied")
            try:
                next_fd = os.open(part, _DIR_FLAGS, dir_fd=fd)
            except OSError as exc:
                os.close(fd)
                if exc.errno == errno.ELOOP:
                    raise QuantdataError(reasons.STORE_SYMLINK, message="symlink root denied") from exc
                raise QuantdataError(reasons.STORE_ROOT_INVALID, message="store root is not a directory") from exc
            os.close(fd)
            fd = next_fd
        _deny_if_inside_git(fd)
        return fd
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _deny_if_inside_git(root_fd: int) -> None:
    current = os.dup(root_fd)
    try:
        while True:
            try:
                git_fd = os.open(".git", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=current)
            except FileNotFoundError:
                git_fd = None
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    raise QuantdataError(reasons.STORE_SYMLINK, message="symlink .git denied") from exc
                git_fd = None
            if git_fd is not None:
                os.close(git_fd)
                raise QuantdataError(
                    reasons.STORE_ROOT_IN_GIT,
                    message="store root must be outside every git checkout",
                )
            parent = os.open("..", _DIR_FLAGS, dir_fd=current)
            current_stat = os.fstat(current)
            parent_stat = os.fstat(parent)
            os.close(current)
            current = parent
            if current_stat.st_ino == parent_stat.st_ino and current_stat.st_dev == parent_stat.st_dev:
                break
    finally:
        os.close(current)


def ensure_dir(parent_fd: int, name: str) -> int:
    if name in {"", ".", ".."} or "/" in name or "\\" in name:
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="directory name unsafe")
    try:
        os.mkdir(name, 0o755, dir_fd=parent_fd)
        _fsync_fd(parent_fd)
    except FileExistsError:
        pass
    except OSError as exc:
        raise _map_oserror(exc) from exc
    try:
        child = os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise QuantdataError(reasons.STORE_SYMLINK, message="symlink directory denied") from exc
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="directory open failed") from exc
    st = os.fstat(child)
    if not stat.S_ISDIR(st.st_mode):
        os.close(child)
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="path is not a directory")
    return child


def open_dir_chain(root_fd: int, parts: tuple[str, ...], *, create: bool) -> int:
    fd = os.dup(root_fd)
    try:
        for part in parts:
            if create:
                next_fd = ensure_dir(fd, part)
            else:
                if part in {"", ".", ".."} or "/" in part:
                    raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="path component unsafe")
                try:
                    next_fd = os.open(part, _DIR_FLAGS, dir_fd=fd)
                except OSError as exc:
                    if exc.errno == errno.ELOOP:
                        raise QuantdataError(reasons.STORE_SYMLINK, message="symlink component denied") from exc
                    raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="required directory missing") from exc
            os.close(fd)
            fd = next_fd
        return fd
    except Exception:
        os.close(fd)
        raise


def read_regular(dir_fd: int, name: str, *, max_bytes: int) -> bytes:
    if name in {"", ".", ".."} or "/" in name or "\\" in name:
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="object name unsafe")
    try:
        fd = os.open(name, _READ_FLAGS, dir_fd=dir_fd)
    except FileNotFoundError as exc:
        raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="required object missing") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise QuantdataError(reasons.STORE_SYMLINK, message="symlink object denied") from exc
        raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="object could not be opened") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise QuantdataError(reasons.STORE_NOT_REGULAR, message="object is not a regular file")
        if st.st_size > max_bytes:
            raise QuantdataError(reasons.STORE_BOUNDS, message="object exceeds bound")
        chunks: list[bytes] = []
        remaining = st.st_size
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        if len(data) != st.st_size:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="short object read")
        if len(data) > max_bytes:
            raise QuantdataError(reasons.STORE_BOUNDS, message="object exceeds bound")
        return data
    finally:
        os.close(fd)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    offset = 0
    while offset < len(view):
        written = os.write(fd, view[offset:])
        if written <= 0:
            raise QuantdataError(reasons.STORE_WRITE_FAILED, message="stage write failed")
        offset += written


def publish_bytes(dest_fd: int, final_name: str, data: bytes, *, max_bytes: int) -> str:
    """Atomically publish finalized bytes. Returns 'created' or 'reused'."""
    if not is_sha256_hex(final_name.split(".")[0]) and not (
        final_name.endswith(".json") and is_sha256_hex(final_name[:-5])
    ):
        # CSV/JSON lineage objects use <sha>.csv / <sha>.json; parquet uses <sha>.parquet
        stem = final_name.rsplit(".", 1)[0]
        if not is_sha256_hex(stem):
            raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="final name is not content-addressed")
    if len(data) > max_bytes:
        raise QuantdataError(reasons.STORE_BOUNDS, message="object exceeds bound")

    stage_name = os.urandom(16).hex() + ".tmp"
    stage_fd = None
    try:
        hooks.fire("stage_create")
        try:
            stage_fd = os.open(stage_name, _STAGE_FLAGS, 0o644, dir_fd=dest_fd)
        except OSError as exc:
            raise QuantdataError(reasons.STORE_WRITE_FAILED, message="exclusive stage create failed") from exc
        hooks.fire("stage_write")
        _write_all(stage_fd, data)
        os.fsync(stage_fd)
        hooks.fire("stage_fsync")
        os.close(stage_fd)
        stage_fd = None

        staged = read_regular(dest_fd, stage_name, max_bytes=max_bytes)
        if staged != data or sha256_hex(staged) != sha256_hex(data):
            raise QuantdataError(reasons.STORE_WRITE_FAILED, message="staged bytes mismatch")

        hooks.fire("link")
        try:
            os.link(
                stage_name,
                final_name,
                src_dir_fd=dest_fd,
                dst_dir_fd=dest_fd,
                follow_symlinks=False,
            )
            created = True
        except FileExistsError:
            created = False
        except OSError as exc:
            raise QuantdataError(
                reasons.STORE_UNSUPPORTED_PRIMITIVE,
                message="atomic no-clobber link failed",
            ) from exc

        if not created:
            existing = read_regular(dest_fd, final_name, max_bytes=max_bytes)
            if existing != data:
                raise QuantdataError(
                    reasons.STORE_CONFLICT,
                    message="existing object bytes conflict",
                )

        try:
            _fsync_fd(dest_fd)
        except QuantdataError as exc:
            if created:
                raise QuantdataError(
                    reasons.STORE_DURABILITY_UNCERTAIN,
                    message="object linked but directory sync failed",
                ) from exc
            raise

        try:
            os.unlink(stage_name, dir_fd=dest_fd)
        except OSError:
            pass
        try:
            _fsync_fd(dest_fd)
        except QuantdataError as exc:
            raise QuantdataError(
                reasons.STORE_DURABILITY_UNCERTAIN,
                message="stage cleanup sync failed",
            ) from exc
        return "created" if created else "reused"
    finally:
        if stage_fd is not None:
            try:
                os.close(stage_fd)
            except OSError:
                pass
        try:
            os.unlink(stage_name, dir_fd=dest_fd)
        except OSError:
            pass


def capability_test(root_fd: int) -> None:
    """Prove exclusive stage, fsync, no-clobber link and directory fsync."""
    probe_dir_name = os.urandom(8).hex() + ".cap"
    dir_fd = None
    try:
        dir_fd = ensure_dir(root_fd, probe_dir_name)
        payload = b"qd003-capability"
        first = "a" * 64 + ".probe"
        publish_bytes(dir_fd, first, payload, max_bytes=1024)
        try:
            os.link(
                first,
                first,
                src_dir_fd=dir_fd,
                dst_dir_fd=dir_fd,
                follow_symlinks=False,
            )
            raise QuantdataError(
                reasons.STORE_CAPABILITY,
                message="existing link attempt unexpectedly succeeded",
            )
        except FileExistsError:
            existing = read_regular(dir_fd, first, max_bytes=1024)
            if existing != payload:
                raise QuantdataError(
                    reasons.STORE_CAPABILITY,
                    message="existing bytes changed during capability test",
                )
        _fsync_fd(dir_fd)
        # Capability probes are caller-owned temporary names, not committed objects.
        os.unlink(first, dir_fd=dir_fd)
        _fsync_fd(dir_fd)
    except QuantdataError:
        raise
    except OSError as exc:
        raise QuantdataError(
            reasons.STORE_CAPABILITY,
            message="filesystem capability test failed",
        ) from exc
    finally:
        if dir_fd is not None:
            try:
                os.close(dir_fd)
            except OSError:
                pass
        try:
            os.rmdir(probe_dir_name, dir_fd=root_fd)
        except OSError:
            pass
