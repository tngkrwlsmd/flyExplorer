# Staged Copy interruption and orphan recovery safety contract

**Status:** fail-closed production policy; **no automatic orphan removal**.
Product implementation: `src/base/shell_transfer_core.cpp`. Windows
verification: test-owned native fixture `tests/winui/m22/test_native.py`.
This document describes a future *opt-in* product recovery feature and the
safety guarantees currently established. It does **not** authorize cleaning
arbitrary filesystem folders.

## Current invariant

For fixed-drive regular-file Copy with `Collision::Reject`, the helper writes
`.flyExplorer-copy-{GUID}.partial` into the destination directory. The
requested filename is published only after a successful full `CopyFileExW`
and a no-replace rename of the verified open stage into the held destination
directory. The copy records the destination's identity before writing and
checks that the original directory is still visible before the rename.
On regular failure or cancellation, explicit cleanup compares the volume
and file ID from the copy's destination handle with the reopened stage.
It requests deletion using that verified handle. A conflicting name or unverifiable identity
leaves the file in place.
A force-killed process can strand the stage. **The stage filename pattern,
a GUID, last-modified timestamp or ownership SID alone is not proof of
exclusive stage ownership.** Never scan and purge matching names.

## 원본 파일의 신원 확인

로컬 일반 파일 복사는 읽기 전용으로 연 원본을 최종 이름 확정까지 유지한다.
이 동안 쓰기와 삭제 공유를 허용하지 않는다. 복사 API에서 실제로 읽는 파일의
볼륨과 파일 식별값이 처음 연 원본과 일치해야 한다. 일치하지 않으면 최종 이름을
만들지 않고, 관찰한 임시 파일만 기존 정리 규칙에 따라 처리한다.

## 실행 중 복사 실패의 정리 검증 (2026-12-04)

로컬 일반 파일 복사에서 이미 존재하던 임시 이름, 중간에 같은 경로로 바뀐 파일,
하드링크가 생긴 파일을 모두 보존했다. 이번 작업이 만든 임시 파일은 최종 이름이
뒤늦게 사용 중이어도 해당 파일만 정리했다. 빈 파일과 읽기 전용 파일을 포함해
수정 전 4/7, 수정 후 7/7이었다. [소스와 Windows 검증 기록](CURRENT_STATUS.md)

## 복사 결과의 최종 이름 확정 검증 (2026-12-04)

복사 뒤 임시 파일이 바뀌거나 하드링크가 생기면 최종 이름 확정을 중단한다.
테스트에서는 열어 둔 대상 폴더 덕분에 Windows가 상위 폴더 이동을 차단했다.
최종 이름이 이미 존재하면 덮어쓰지 않는다. 정상 복사와 빈 파일·읽기 전용 파일
복사를 포함해 수정 전 6/9, 수정 후 9/9였다. [Windows 검증 기록](CURRENT_STATUS.md)

## Read-only exact-stage identity inspection (2026-10-11)

`inspectStageFile(exactPath, identity)` in
`src/base/shell_transfer_core.cpp` examines **only** the specifically
supplied staged-Copy pathname. It does not enumerate directories, modify
attributes, rename or delete anything. It fails closed unless the path is
lexically normalized and on an existing fixed-drive folder without junction/
symlink components, the leaf has the exact staged-Copy GUID shape, and a
`FILE_FLAG_OPEN_REPARSE_POINT` handle identifies a regular single-link file.
The resulting `StageFileIdentity` records the OS `FileIdInfo` volume serial
and 128-bit file ID; `sameStageFile` rejects default/unobserved IDs and
compares exact recorded identities.

The owned Windows Release regression
[run #38120473011](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/38120473011)
on source `e8870beada07ad9bf43a80f299a7aa189333e16f`
passed 44 native cases and source contracts, including stable file-ID
comparison, hardlink refusal, replacement of the file behind an unchanged
path, and malformed/un-normalized path refusal. Legacy profile sentinels
remained unchanged.

This API supplies **read-only evidence**, not durable provenance. In
particular a newly created unrelated file can have a plausible stage name
and a valid file ID. A successful inspection alone MUST NEVER trigger
unattended deletion, publication, or recovery. A future feature needs the
private durable receipt and explicit user authorization described below,
with any destructive action targeting the verified open file object rather
than a path subject to replacement.

## Minimum provenance before implementing production cleanup

An interrupted operation must have a durable, versioned and private
receipt written and flushed *before* a stage can be treated as recoverable.
Its provenance must bind all of:

- The exact normalized destination parent and stage leaf path, uniquely
  generated operation ID, kind=Copy and intended final leaf name.
- The NTFS volume identity and file identity captured from an open
  no-reparse-point handle. Path spelling and `st_ino` alone are not a
  production-grade identity contract across all supported volumes.
- The initiating app/helper operation identity, creation state and
  published/unpublished transition. Recovery must not race any live worker.
- Receipt file integrity and application-controlled access restrictions.
  Do not accept filenames or metadata supplied by an unrelated process as
  a cleanup authorization.

There is **no durable receipt implementation today**. Therefore product
cleanup of orphan stages is disabled and remains an open gate.

## Conservative recovery decision

1. Only after user-visible request/authorization for a specific known
   receipt, confirm no owning worker or still-active transfer is using it.
2. Open the exact stage with open-reparse-point semantics and inspect
   final-path identity, same volume/file ID, file type and hard-link count.
   Reject changed identities, reparse points, hard links, directories,
   unexpected destination location and any permission/read failure.
3. A complete staged file is *not* assumed publishable solely from length
   or matching names. Without verified source content and completion
   state, do not rename it into the requested final name.
4. On a mismatch, ambiguous state, active handle or failed cleanup, keep
   the file unchanged and report it for manual review. Never fall back to
   deleting by glob, modified timestamp or directory-wide recursion.
5. Actual removal requires a separately approved exact-file operation;
   record its outcome. Do not touch unrelated files, legacy MFC profiles,
   global Recycle Bin or clipboard.

## Test-owned proof and remaining limits

Windows [run 38119379826](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/38119379826)
proved a **test-only** workflow: kill only a spawned copy fixture after an
active stage was observed; compare its exact known stage path and
(`st_dev`, `st_ino`) before/after; reject symlink/multiple hard links;
delete the one observed stage in a disposable test root while preserving
a same-pattern unrelated file. The fixture is not the production
recoverer and uses its test-owned root as a trusted boundary.

Windows [run 38119197158](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/38119197158)
confirmed a destination ACL mutation after writes began, recursive
folder Copy locked-child failure and preflight cancellation. Existing
Windows Shell Move and directory Copy use different non-transactional
paths. No cross-item rollback is implied.

**Open gates:** durable receipt format/flush/cleanup under crash-restart;
safe explicit recovery UI; process liveness/handle and volume identity
validation; reparse/hardlink/race resistance; Windows restart/power
failure; cross-volume/USB/SMB and arbitrary Shell providers. The
production acceptance bar remains CLOSED until an isolated implementation
and real owned Windows fault-injection tests pass.
