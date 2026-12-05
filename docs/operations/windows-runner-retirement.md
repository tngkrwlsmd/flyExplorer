# Windows VM Runner retirement and central request routing

Status: 2026-10-10. The repository-scoped `flyExplorer` GitHub Actions Runner was unregistered and its login scheduled task was removed. The `personal-control-plane` Windows service is now the sole VM GitHub Runner.

## Verified archive inventory

The retired VM runner was `DESKTOP-FJM09OG` at `C:\actions-runner\flyExplorer` (runner package 2.337.0). The directory was intentionally **not deleted**. A read-only inventory established:

- `C:\dev\flyExplorer`: Git checkout at `387efa622f6a9ce6685e3bffb98299df0503de3c`; no tracked changes or untracked files.
- `C:\actions-runner\flyExplorer\_work\flyExplorer\flyExplorer`: Git checkout at `dd658b14eebd4b79138a4efbc262077b0fe30f58`; no tracked changes. Its two untracked entries were `__evidence_repo/` and `__evidence_tooling/`, the evidence checkout and source-tooling checkout produced by the old workflow.
- **당시 보관한 Git 기록.** `evidence/remote-windows`에 `runs/<run-id>/manifest.json`, `remote-result.json`, 허용 필드만 담은 `markers.json`을 보관했다. 이 내용은 2026-10-10 인벤토리 기록이다. 원래 실행 로그는 GitHub 보존 기간에 따라 해당 Actions 실행에서 확인할 수 있다. [당시 인벤토리](windows-runner-retirement-manifest.json)
- The old `control/remote-shell` branch and former workflow files remain recoverable through Git history even after decommissioning; no request transcript needs to be copied into `main`.

Runner credentials (`.credentials*`, `.runner`, tokens), environment settings, diagnostic logs, `_diag`, `_temp`, binaries, generated builds, caches and unchecked screenshots are **not** repository archive inputs. No claim is made that unreviewed local logs or transient desktop material were backed up. Do not delete the retained VM directory without a separate inventory and removal decision.

## Where Windows work goes now

**The authoritative execution entry point is `tngkrwlsmd/personal-control-plane`.** This source repository no longer owns a Windows self-hosted Runner, Remote Windows Task, or Windows VM Build workflow.

| Prior invocation | Current request |
| --- | --- |
| Windows VM Build `source` | Central Registered Projects CI, `desktop-a`, `source` |
| Windows VM Build `release` | Central Registered Projects CI, `desktop-a`, `release` |
| Windows VM Build `release-gui` | Central Registered Projects CI, `desktop-a`, `gui` |
| Windows VM Build `full` | **No exact equivalent**. Debug+Release full-suite acceptance requires a separately approved and explicitly specified central Remote Shell job; a central `gui` PASS does not certify Debug or the old `full` scope. |
| Remote Windows Task 진단·개발 명령 | 제어 저장소의 Remote Shell `vm-control-fjm09og`. 확인한 소스 리비전과 작업 경로를 사용한다. |
| Remote Windows Task 실행 기록 | 과거 기록은 위 인벤토리와 해당 실행을 참조한다. 현재 중앙 GUI 실패 산출물은 비공개로 하루 보관한다. |

Start a central **manual** CI request with a full 40-character commit SHA that belongs to `flyExplorer/main`. For example, after verifying the current main SHA:

```powershell
gh workflow run central-flyexplorer-ci.yml --repo tngkrwlsmd/personal-control-plane --ref main -f project_id=desktop-a -f 'commit_sha=<40-character-main-SHA>' -f scope=release
```

Select `scope=source`, `release`, `gui` or `gui-probe` deliberately. This sends a request to central CI and does **not** assert completion. Observe the central Actions run and the originating commit status; use `gui` for the required final GUI functional gate. The GUI worker needs an unlocked logged-in Windows desktop. Screenshots/pixel acceptance remain a separate gate when UI visuals change.

## Windows VM 요청 종류와 완료 확인

| 용도 | 제어 저장소의 대상과 경로 |
| --- | --- |
| 일회성 명령을 파일로 요청 | `target=vm-control-fjm09og`, `requests/remote-shell/vm-control-fjm09og/<id>.json`, `remote-shell-direct-vm-control-fjm09og.yml` |
| 일회성 명령을 수동 요청 | `target=vm-control-fjm09og`, `remote-shell.yml` 수동 실행 |
| 정형 Windows 관리 요청 | `target=windows-vm`, `requests/windows-vm/<id>.json`, 결과 `results/windows-vm/<id>.json` |

- 새 Remote Shell 파일의 `id`는 소문자 16진수 32자리이며 파일 이름과 일치한다. JSON에 `id`, `target`, `command`를 넣고 필요한 경우 `working_directory`를 지정한다. 같은 대상의 새 파일 요청은 푸시당 하나만 등록한다.
- 실행 전 최신 대상 정의와 실제 워크플로, 승인된 작업 경로와 소스 리비전, 대기·실행 중인 작업의 소유권을 확인한다. 등록한 요청을 수정하거나 재등록하지 않는다. `requests/remote-shell/vm-control-fjm09og.json`은 호환용 고정 파일이다.
- 고유 Remote Shell 파일 요청은 요청 ID·커밋·파일 해시를 Actions 실행과 대조한다. 수동 요청은 해당 실행 ID와 입력을 확인한다. 정형 요청은 해당 결과 파일의 요청 식별값과 종료 결과를 확인한다. 실행 종료와 결과, 소유권을 확인한 고유 요청 파일만 `[skip ci]`로 삭제할 수 있다. 고정 슬롯 복원은 해당 호환 경로를 직접 사용한 경우에만 적용된다.
- 기존 flyExplorer 실행기를 되살리거나 정본에 인증 정보를 복사하지 않는다. 중앙 SYSTEM 서비스에는 신뢰된 소스만 전달한다.

2026-12-05 제어 저장소 `d2ba917d`에서 확인했다. 실제 요청 시 최신 내용을 확인한다. [대상 정의](https://github.com/tngkrwlsmd/personal-control-plane/blob/main/docs/TARGETS.md) · [파일 요청 워크플로](https://github.com/tngkrwlsmd/personal-control-plane/blob/main/.github/workflows/remote-shell-direct-vm-control-fjm09og.yml) · [수동 원격 명령](https://github.com/tngkrwlsmd/personal-control-plane/blob/main/.github/workflows/remote-shell.yml) · [제품 검증 워크플로](https://github.com/tngkrwlsmd/personal-control-plane/blob/main/.github/workflows/central-flyexplorer-ci.yml)

## Recheck before retiring anything else

현재 기준은 최신 `main`과 중앙 Actions 상태다. 2026-12-05 조회 기준 flyExplorer 원격 브랜치는 `main` 하나다. 이전 검증 기록은 당시 문서와 해당 실행을 통해 추적한다. 예전 VM 디렉터리의 정리는 복구 요구와 개인정보, 보존할 산출물을 확인한 뒤 별도로 결정한다.
