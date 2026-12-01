"""빌드 직후 실제 실행 파일에서 R07 전용 진단 표식의 격리를 확인한다."""
from __future__ import annotations

import argparse
from pathlib import Path


MARKERS = ("WORKER_POST_PENDING", "FLYEXPLORER_R07_OWNED_", "WAIT_NAV_REFRESH")


def check_variant(exe: Path, variant: str) -> None:
    if variant not in ("normal", "owned"):
        raise ValueError("R07_BUILD_VARIANT_INVALID")
    data = exe.read_bytes()
    if not data.startswith(b"MZ"):
        raise ValueError("R07_BUILD_EXECUTABLE_INVALID")
    found = [any(marker.encode(encoding) in data
                 for encoding in ("ascii", "utf-16-le")) for marker in MARKERS]
    if variant == "normal" and any(found):
        raise ValueError("R07_NORMAL_BUILD_TEST_MARKER_PRESENT")
    if variant == "owned" and not all(found):
        raise ValueError("R07_OWNED_BUILD_TEST_MARKER_MISSING")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("variant", choices=("normal", "owned"))
    args = parser.parse_args()
    try:
        check_variant(args.exe, args.variant)
    except OSError:
        print("R07_BUILD_EXECUTABLE_UNREADABLE", flush=True)
        return 1
    except ValueError as exc:
        print(str(exc), flush=True)
        return 1
    print(f"R07_BUILD_VARIANT={args.variant};MARKERS=PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
