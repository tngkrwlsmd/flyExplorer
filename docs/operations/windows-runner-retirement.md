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

**Current central product CI: `tngkrwlsmd/personal-control-plane`.** This source repository no longer owns a Windows self-hosted Runner, Remote Windows Task, or Windows VM Build workflow.

| Prior invocation | Current request |
| --- | --- |
| Windows VM Build `source` | Central Registered Projects CI, `desktop-a`, `source` |
| Windows VM Build `release` | Central Registered Projects CI, `desktop-a`, `release` |
| Windows VM Build `release-gui` | Central Registered Projects CI, `desktop-a`, `gui` |
| Windows VM Build `full` | **No exact equivalent**. Debug+Release full-suite acceptance requires a separately approved and explicitly scoped BRC validation; a central `gui` PASS does not certify Debug or the old `full` scope. |
| Remote Windows Task 진단·개발 명령 | BRC로 승인된 Windows VM에서 확인한 소스 리비전과 작업 경로를 사용한다. |
| Remote Windows Task 실행 기록 | 과거 기록은 위 인벤토리와 해당 실행을 참조한다. 현재 중앙 GUI 실패 산출물은 비공개로 하루 보관한다. |

Start a central **manual** CI request with a full 40-character commit SHA that belongs to `flyExplorer/main`. For example, after verifying the current main SHA:

```powershell
gh workflow run central-flyexplorer-ci.yml --repo tngkrwlsmd/personal-control-plane --ref main -f project_id=desktop-a -f 'commit_sha=<40-character-main-SHA>' -f scope=release
```

Select `scope=source`, `release`, `gui` or `gui-probe` deliberately. This sends a request to central CI and does **not** assert completion. Observe the central Actions run and the originating commit status; use `gui` for the required final GUI functional gate. The GUI worker needs an unlocked logged-in Windows desktop. Screenshots/pixel acceptance remain a separate gate when UI visuals change.

## 현재 Windows 작업 경로

2026-12-11 중앙 CI 전환으로 기존 Remote Shell과 정형 Windows 요청 워크플로는 퇴역했습니다. 일반 개발·진단·파일 관리에는 BRC를 사용합니다. 제품 검증은 등록 프로젝트 중앙 CI에서 수행합니다. 대상 기기와 소스 SHA를 먼저 확인하고 실제 종료 코드와 결과를 기록합니다. 이전 요청·실행 기록은 당시 Git 이력과 위 인벤토리에서 확인합니다.

## Recheck before retiring anything else

현재 기준은 최신 `main`과 중앙 Actions 상태다. 2026-12-05 조회 기준 flyExplorer 원격 브랜치는 `main` 하나다. 이전 검증 기록은 당시 문서와 해당 실행을 통해 추적한다. 예전 VM 디렉터리의 정리는 복구 요구와 개인정보, 보존할 산출물을 확인한 뒤 별도로 결정한다.
