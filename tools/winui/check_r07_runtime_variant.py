"""빌드 직후 실제 실행 파일에서 R07 전용 진단 표식의 격리를 확인한다."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import struct
import tempfile


ROOT = Path(__file__).resolve().parents[2]
MARKERS = ("WORKER_POST_PENDING", "FLYEXPLORER_R07_OWNED_", "WAIT_NAV_REFRESH")


def _is_x64_executable(data: bytes) -> bool:
    """Reject incomplete or wrong-architecture build output before marker checks."""
    if len(data) < 64 or data[:2] != b"MZ":
        return False
    pe, = struct.unpack_from("<I", data, 0x3C)
    if pe < 64 or pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        return False
    machine, sections = struct.unpack_from("<HH", data, pe + 4)
    optional_size, flags = struct.unpack_from("<HH", data, pe + 20)
    optional = pe + 24
    if (machine != 0x8664 or not 1 <= sections <= 96
            or optional_size < 112 or optional + optional_size + 40 * sections > len(data)
            or not flags & 0x0002 or flags & 0x2000):
        return False
    return struct.unpack_from("<H", data, optional)[0] == 0x20B


def check_variant(exe: Path, variant: str) -> None:
    if variant not in ("normal", "owned"):
        raise ValueError("R07_BUILD_VARIANT_INVALID")
    data = exe.read_bytes()
    if not _is_x64_executable(data):
        raise ValueError("R07_BUILD_EXECUTABLE_INVALID")
    found = [any(marker.encode(encoding) in data
                 for encoding in ("ascii", "utf-16-le")) for marker in MARKERS]
    if variant == "normal" and any(found):
        raise ValueError("R07_NORMAL_BUILD_TEST_MARKER_PRESENT")
    if variant == "owned" and not all(found):
        raise ValueError("R07_OWNED_BUILD_TEST_MARKER_MISSING")


def _require_plain_path(path: Path, root: Path, *, directory: bool) -> None:
    """Never move a link, reparse point or protected generated path."""
    relative = path.relative_to(root)
    current = root
    for part in (None, *relative.parts):
        if part is not None:
            current = current / part
        info = current.lstat()
        expect_directory = directory or current != path
        expected_type = stat.S_ISDIR if expect_directory else stat.S_ISREG
        if (not expected_type(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & 0x400):
            raise ValueError("R07_BUILD_REJECTED_PATH_UNSAFE")
        if expect_directory and (current / ".keep").exists():
            raise ValueError("R07_BUILD_REJECTED_PATH_PROTECTED")


def isolate_rejected(exe: Path, variant: str, root: Path) -> None:
    """Retain the rejected generated EXE outside all runtime payload roots."""
    if variant not in ("normal", "owned"):
        raise ValueError("R07_BUILD_VARIANT_INVALID")
    root = Path(os.path.abspath(root))
    exe = Path(os.path.abspath(exe))
    branch = "winui" if variant == "normal" else "winui-r07-owned"
    configuration = next((name for name in ("Debug", "Release")
                          if name.casefold() == exe.parent.name.casefold()), None)
    if (configuration is None
            or exe != root / "out" / branch / configuration / "flyExplorer.exe"):
        raise ValueError("R07_BUILD_REJECTED_PATH_UNSAFE")
    obj = root / "out" / "obj" / branch / configuration
    _require_plain_path(exe, root, directory=False)
    _require_plain_path(obj, root, directory=True)
    # A unique directory preserves earlier rejected binaries. rename is a
    # same-volume move, not a copy into the normal runtime or a deletion.
    rejected = Path(tempfile.mkdtemp(prefix="r07-rejected-", dir=obj))
    exe.rename(rejected / exe.name)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("variant", choices=("normal", "owned"))
    parser.add_argument("--isolate-rejected", action="store_true",
                        help="Move a rejected build-owned EXE out of the runtime tree")
    args = parser.parse_args(argv)
    try:
        check_variant(args.exe, args.variant)
    except OSError:
        print("R07_BUILD_EXECUTABLE_UNREADABLE", flush=True)
        return 1
    except ValueError as exc:
        print(str(exc), flush=True)
        if args.isolate_rejected:
            try:
                isolate_rejected(args.exe, args.variant, ROOT)
            except (OSError, ValueError):
                print("R07_BUILD_REJECTED_ISOLATION_FAILED", flush=True)
            else:
                print("R07_BUILD_REJECTED_ISOLATED", flush=True)
        return 1
    print(f"R07_BUILD_VARIANT={args.variant};MARKERS=PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
