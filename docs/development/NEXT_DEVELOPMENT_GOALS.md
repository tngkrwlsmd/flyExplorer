# 2026-12-04 — 현재 개발 목표·작업 대기열 (후속 개발의 진입점)

**기준:** 공개 `main` `fb1c32746c4e3143754ea8301188197ffeca63e5`에서 저장소의 현행 코드, 최근 커밋, [개발 현황](CURRENT_STATUS.md), [아키텍처](ARCHITECTURE.md), [Explorer 요구사항](EXPLORER_PARITY_REQUIREMENTS.md), [2026-11-11 감사](REPOSITORY_REVIEW_20261111.md)를 대조해 작성한 계획이다. 이전 대화 없이도 다음 작업을 선정할 수 있도록 실제 구현·검증의 경계와 완료 기준을 정리했다. 아래 날짜별 기록은 해당 시점의 이력이며 이 대기열보다 우선하지 않는다. 전체 소스의 모든 함수에 대한 전수 검사나 신규 Windows 실기 검증을 수행한 것은 아니다.

## 제품 방향 및 작업 상태 판정

- 개인용 Windows 11 파일 관리자. WinUI 3/C++/WinRT, 듀얼 패널 및 WindowTab→좌우 Pane→PaneTab 구조를 유지한다. Windows Shell의 공개 기능을 재사용한다. 전체 Explorer 복제나 공개 배포는 목표가 아니다.
- `P0`은 사용자 데이터·작업 대상·운영 안전, `P1`은 재현 가능한 결함과 의미 있는 안정성 검증, `P2`는 측정된 성능/사용성, `P3`는 별도 선택이 필요한 기능, `P4`는 유지보수다. 순위는 작업 필요성이지 결함 확정 판정이나 실행 승인 자체가 아니다.
- **수정**: 현행 코드/문서에서 문제를 확인해 수정할 수 있는 단위. **확인**: 구현은 있으며 아직 수용되지 않은 경계만 검토한다. **조건부**: 재현 증거·필요성·안전한 환경을 확보할 때만 실행한다. **결정**: 정책·기능 확장의 선택/승인이 선행되어야 한다. **완료(한정)**: 해당 소스·환경·사례의 증거로 수용했으며 동일 사례를 반복하지 않는다. 미검증은 제품 결함이 아니다.
- 아래 `Bxx` ID는 이 대기열의 작업 묶음이다. 기존 G/R/EP/PX/M/F/SA 번호는 원래 의미와 증거를 유지하며 서로 다른 항목을 덮어쓰지 않는다. 하나의 묶음에서 한 동작과 실제 의존성만 선정한다.

## 완료 상태로 보존할 기준선 (재구현 금지)

| 분야 | 현재 확인된 구현·수용 범위 | 재개 시 주의 |
| --- | --- | --- |
| 브랜치 | `60a64e46`에서 11월 7일의 검색/최근 파일/실패 증거 수집 작업 세 개를 통합했다. 원격 비기본 브랜치 세 개는 삭제되어 기준 조회 시 `main`만 남았다. | 이전 브랜치 비교·미통합·정리 보류 문장은 당시 이력이다. 다시 병합하거나 작업 브랜치를 생성하지 않는다. |
| Windows 운영 문서 (B01) | 2026-12-05 제어 저장소의 대상 정의와 실제 워크플로를 대조해 원격 명령, 정형 Windows 요청, 제품 검증의 경로를 정리했다. [Windows 운영 절차](../operations/windows-runner-retirement.md) | 새 원격 파일 요청은 대상별 고유 ID를 사용한다. 이전 인계는 [날짜별 기록](../HANDOFF.md)으로 참고한다. 문서 대조와 정적 검사 범위에서 완료했다. |
| 공통 제품 | `cb923da7`의 [전체 통합 GUI #44872332369](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44872332369), [Dark #44873215288](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44873215288), [Light #44873428640](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44873428640)에서 실제 화면 26개(96 DPI, 소유 창 1160×680 한정)를 수용했다. | 이 증거가 최신 커밋 전체의 Release·GUI·픽셀 PASS라는 뜻은 아니다. 바뀐 부분만 근거를 갱신한다. |
| 탐색/탭/목록 | 기본 탐색, 2단계 탭, 8종 보기(R03), 정렬/분류, 필터, 주요 단축키, 탭 X, 상세/미리보기 창 진입(R12/R48) 한정 수용. `9710a0b7` Ctrl+A 소유권, `354dc7d3` 부분 로드 수의 `+` 유지, `8f842c65` 목록 재구성 시 현재 행만 선택 복원 등의 코드·회귀 추가. | 최신 수정의 Windows 실기 수용은 별도 증거를 확인한다. 기존 동일 사례를 신규 기능으로 재등록하지 않는다. |
| 검색/주소 | 현재/하위 폴더, 직접/Windows 인덱스, 조건·취소·검색 결과 원본 위치, SA01~SA03 안내/결과 펼치기/추천 없음 구현. 주소 편집 중 F5·Ctrl+R 보호, 잘못된 새 검색의 오래된 응답 차단, 홈→빠른 검색, ‘내 PC’ 범위 보호는 [최근 현황](CURRENT_STATUS.md)에서 실제 실행 범위를 확인할 수 있다. | 캐시 밖 자동완성·추가 검색 공급자는 현재 지원 한계 또는 선택 후보이지 기존 오류가 아니다. |
| 파일 열기/최근 활동 | 기본 앱 부재 실제 GUI [#47243244841](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/47243244841), 최근 활동 지연 완료·기록 삭제 우선권 [#47245886783](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/47245886783), 파일 목록 기본 열기·연결 프로그램의 지연 응답 [#47291441899](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/47291441899) 한정 수용. `d1d7f976` 반영. | 등록된 앱이 실제로 실행되지 않는 환경은 미검증. 성공한 동의 기록과 새로운 화면 안내를 구분한다. |
| 클립보드/파일 작업 | 경로 텍스트 복사 구현. `1e8cab20`, `45c88eda`, `2eef2311`, `fb1c3274`에서 표시 행/상한/갱신 중 차단/메뉴를 연 시점의 표시 경로 일치 검사를 보강했다. 로컬 동일 앱 Copy·충돌 Skip/Cancel/Keep Both는 [M23 한정 수용](M23_ACCEPTANCE_BOUNDARY.md)을 재사용한다. | 실제 전역 클립보드 시험은 별도 승인. Move·반대 충돌 유형·실제 탭 전환 등은 정의된 미수용 범위다. |
| 개인 설정/세션 | v4 PaneTab 정렬과 v1~v3 읽기 호환. 수동 세션 저장본 없음, 잘린 v4 저장본, 복원 요청 교체 중 중단/늦은 응답 차단 구현 및 [12월 검증 기록](CURRENT_STATUS.md). | Pane별 보기/열 너비와 PaneTab별 정렬을 혼동하지 않는다. 영속 탭별 보기 확장은 별도 제품 선택이다. |
| R07 복원 | [#42366071785](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42366071785)의 소유 정상 Rename→private 복원, [#47104358038](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/47104358038)·[#47105842825](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/47105842825)의 정상 복원 및 완료 등록 거절 시 보존 확인. | 일반 사용자 Undo/Redo·Ctrl+Z·사용자 파일 복원은 미연결. 일반/시험 Release 산출물 격리 보강이 이후 들어갔으므로 정확한 새 증거 없이 과거 미수용을 그대로 반복하지 않는다. |
| Explorer 위임 | 속성(R01), 배경 그룹(R02), 보기 8종(R03), 선택 항목 하나 바로 가기(R04), Terminal(R05), 압축 위임(R08), 메뉴 단축키(R11), 세부 정보(R12)를 각 기록 범위에서 수용했다. | 공유 OS 시트 실제 실행·취소는 별도 경계. 자체 ZIP 엔진 제거는 의도된 결정이다. |

## 앞으로 진행할 작업

**작업 선택 순서:** 최신 `main`과 진행 중 작업을 먼저 조회한다. 가장 높은 우선순위의 확인된 문제 또는 미수용 변경에서 독립적인 한 단위를 선택한다. 안전한 실행이 불가능한 조건부 항목은 근거와 재개 조건을 남기고 독립적인 다음 단위로 이동한다. 아래 표의 각 행은 범위 전체를 한 번에 구현/시험하라는 뜻이 아니다. 새 사용자 요청의 범위가 명확하면 그 범위를 우선한다.

### P0 — 사용자 데이터·파일 작업·운영 안전

| ID · 상태 | 작업 및 시작 지점 | 최소 완료 기준 / 한계 |
| --- | --- | --- |
| B02 · 확인 (M21/M23) | 복사·이동·삭제/이름 변경·새 항목 생성: 원본 변경/삭제, 대상 경로 교체, 파일/폴더 충돌, 확인창 동안 창/탭/패널/route 변경, 늦은 충돌 및 종료. `app/winui/file_operation_controller.cpp`, `m22_transfers.cpp`, `src/base/shell_transfer_core.cpp`, `file_command_core.cpp`; `tests/winui/test_transfer_confirmation_identity_contract.py`, [M23](M23_ACCEPTANCE_BOUNDARY.md). | 기존 소유 Copy 성공과 로컬 일반 파일 복사의 원본 식별·임시 파일 정리·최종 이름 확정 보호의 [Windows 검증](CURRENT_STATUS.md)을 재사용한다. 남은 실제 위험 한 개를 선정해 실행 직전 원래 대상·취소·부분 완료·실제 파일 ID/바이트/경로 보존을 검사. 반대 유형 충돌/Move/실제 탭 전환은 별도 시나리오. 무단 덮어쓰기·재시도·전체 조합 반복 금지. |
| B03 · 결정 (중단 파일 복구) | 강제 종료로 남을 수 있는 `.flyExplorer-copy-*.partial`. `src/base/shell_transfer_core.cpp::inspectStageFile`, [STAGED_COPY_RECOVERY](STAGED_COPY_RECOVERY.md). 현재 정확한 파일 신원 검사만 존재, 영속 복구 영수증/복구 UI 없음. | 채택 시 먼저 versioned private 영수증·flush·작업 생존 여부·볼륨/파일 ID·재분석점/하드링크·경합 검사와 실패 시 보존 정책을 설계한다. 소유 fixture의 강제 종료/재시작에서 증명 전 실제 파일 정리·자동 삭제·일괄 glob 탐색 금지. |
| B04 · 확인 (R07) | private Rename 복원: 창 종료/탭·패널/route 전환, 실패한 native 복원, 큐 등록 거절 `Post=false`, 일반 Release 진단 표식 격리. `src/base/file_command_core.cpp`, `app/winui/file_operation_controller.cpp`, `m22_transfers.cpp`, `tests/winui/test_r07_*`, `test_owned_r07_restore_runtime_gui.py`; [R07 내부 계약](R07_UNDO_RECEIPT_POLICY_20261103.md). | 이미 수용된 정상/등록 거절 및 이후 일반 Release 격리 코드를 대조한다. 아직 확인되지 않은 하나의 시나리오에서 단회 완료·busy 해제·파일 무결성·현재 화면 보호를 확인. 개인 파일/사용자 명령 연결은 B20 결정 전까지 금지. |
| B05 · 확인 (저장 무결성) | 세션 v4·환경 설정·북마크·검색/필터 프리셋의 손상, 읽기 실패, 저장/삭제 동시 요청, 교체된 편집기. `app/winui/session_coordinator.cpp`, `preferences_coordinator.cpp`, `bookmark_features.cpp`, `search_preset_features.cpp`, `filter_rule_features.cpp`, `src/base/ui_session.cpp`, `ui_preferences.cpp`, `filter_rule_store.cpp`, `search_preset_store.cpp`, `bookmark_store.cpp`. | 필터 초안 보존, 저장본 교체 직전 확인과 필터·검색 파일의 읽기 중 길이 변동 확인은 [현재 검증](CURRENT_STATUS.md)을 재사용한다. Windows의 실제 저장 경합과 편집 상태는 별도 확인한다. 남은 저장소는 한 곳씩 실패 원인을 구분하고 기존 파일·사용자 편집·새 작업의 안내를 보존하는지 검사한다. 영속화 정책/스키마 변경은 별도 결정. |

### P1 — 기존 기능 안정성 및 실제 검증 공백

| ID · 상태 | 작업 및 시작 지점 | 최소 완료 기준 / 한계 |
| --- | --- | --- |
| B06 · 조건부 (O01) | 등록된 기본 앱 실행 불가의 실제 Windows 동작. `app/winui/file_open_controller.h`, `m22_transfers.cpp`, `m19_features.cpp`, `tests/winui/test_file_open_association_contract.py`, `test_file_open_no_association_gui.py`. | 기본 앱 없음은 이미 실제 확인했으므로 재시험하지 않는다. 등록된 앱 실행 실패를 OS 연결 설정 변경 없이 소유 fixture에서 유도할 안전한 조건을 확인할 때만 실행. 안내·원본·현재 화면·다음 요청 정상성 검사. |
| B07 · 조건부 (G01) | 과거 초기 좌측 Shell 탐색 `0x8007006D` 간헐 장애. `src/base/shell_isolated_supervisor.cpp`, `app/winui/shell_navigation_controller.cpp`, `helper/FlyShellIsolationHelper.cpp`(app/winui 아래), `tests/winui/gui_failure_evidence.py`, [ERROR_HISTORY](ERROR_HISTORY.md). | 새 실패 증거가 생기면 정확한 SHA/종료 코드/IPC 응답/DispatcherQueue UI 완료 중 최초 실패 경계를 분리한다. 정상 시작 반복을 해결 근거로 삼지 않는다. 현재 원인 미확정. |
| B08 · 확인 (EP01/EP03) | 뒤로/앞으로/상위·주소 입력 및 후보·새 폴더 탭·가상 위치, 이전 버튼 이벤트와 연속 입력. `app/winui/MainWindow.xaml.cpp`, `shell_navigation_controller.cpp`, `window_workspace_controller.cpp`; `tests/winui/test_address_cached_tabs_contract.py`, `test_px12_address_chrome_gui.py`. | 현행 소유권/실패 안내/주소 편집 초안 보존을 대조. 미수용 경계 한 개에서 마지막 정상 주소·목록·히스토리/포커스 및 새 작업 안내가 유지되는지 검증. 캐시 외 탐색은 B24. |
| B09 · 확인 (watcher/F5) | 폴더 이동·탭 재사용·좌우 패널 숨김/복구·가상 위치에서 이전 watcher 구독, 변경 신호 연속 발생, 등록 실패·재연결·수동 F5 동시 실행·창 종료. `app/winui/shell_navigation_controller.cpp`, `MainWindow.xaml.cpp`, `src/base/shell_namespace_watcher.cpp`, `tests/winui/test_directory_watch_refresh_contract.py`. | `f041a7f6`의 연속 변경 갱신 보강부터 확인. 실제 현재 handler/model을 쓰는 합성 watcher 시험으로 stale 구독 차단·필요 재갱신·불필요 중복 방지·최종 주소/선택 보존 확인. 선택 알고리즘/파일 작업/검색을 동시에 수정하지 않는다. |
| B10 · 확인 (EP04/PX10) | 파일·폴더·다중/범위 선택, Ctrl/Shift/Ctrl+A·전체 선택 해제/반전, 정렬/필터/그룹/가상화 이후 선택·스크롤·포커스, 빈/합성/선택 불가 행. `app/winui/MainWindow.xaml.cpp`, `file_list_state.h`, `tests/winui/test_px10_selection_owner_contract.py`, `native_selection_restoration_rows.cpp`, `test_px10_selection_projection_gui.py`. | `9710a0b7`, `8f842c65` 등 최신 수정 재사용. 선택 (경로/ID)·포커스·푸터 개수가 같은 실제 화면을 참조하는 검증만 추가. 입력란 Ctrl+A가 파일 목록을 건드리지 않아야 한다. |
| B11 · 확인 (EP02/EP03) | WindowTab/PaneTab 식별자 변경·닫기·최소 1개·패널 표시 및 분할 비율, 이전 메뉴·키 반복·지연 이벤트·탭 복원. `app/winui/window_workspace_controller.cpp`, `MainWindow.xaml.cpp`, `workspace_restore_coordinator.cpp`, `m23_session.cpp`. | 기존 v4 PaneTab 정렬/Pane 보기, 정상 복원 및 탭 X 수용을 재사용. 미수용 동작에서 다른 탭 상태가 바뀌지 않고 올바른 화면과 소유권만 갱신되는지 검증. 탭별 보기 정책 변경은 B22. |
| B12 · 확인 (EP05/EP11) | 파일 행 Enter·더블클릭·가운데 클릭·우클릭/속성·연결 프로그램, 확인 대기/창 종료·이전 컨텍스트 메뉴와 드래그. `app/winui/MainWindow.xaml.cpp`, `m22_transfers.cpp`, `m23_drag.cpp`, `tests/winui/test_file_open_association_contract.py`, `test_outbound_drag_contract.py`. | `3d249b47`, `d1d7f976`, `f6af1a91`, `fcd7c219` 등의 보호 코드 및 관련 회귀를 먼저 대조. 실제 표시 행·선택 ID·메뉴/포인터/목적지·탭이 일치할 때만 동작하는 새 사례를 검증. |
| B13 · 확인 (경로 복사/클립보드) | Ctrl+Shift+C/메뉴의 경로 텍스트 복사, 파일·폴더/다중 선택·공백·한글·인용 및 구분 형식, 가상/빈 행 제외, 늦은 행/갱신 및 제출 실패. `app/winui/m22_transfers.cpp::CopySelectedToWindowsClipboard`, `src/base/shell_clipboard_core.cpp`, `tests/winui/test_copy_paths_contract.py`. | `1e8cab20`, `45c88eda`, `2eef2311`, `fb1c3274`의 표시 행·상한·갱신 중 차단·메뉴 생성 시 표시 경로 일치 보호를 재사용. 모의 API/실제 코드 계약으로 실패 안내와 다음 정상 요청 보호를 확인. 실제 전역 클립보드 사용은 별도 승인. Ctrl+C/X/V 파일 전송 자체 또는 외부 Explorer 상호운용은 필요한 별도 단위로 분리. |
| B14 · 확인 (M19/EP08) | 검색 및 이름 필터: 새 조건·취소·이탈·범위·파일 이름/내용/확장자/수정일·부분 결과·원본 위치·프리셋·스크롤. `app/winui/m19_search.cpp`, `m19_features.cpp`, `search_controller.cpp`, `search_preset_features.cpp`, `tests/winui/test_search_scope_contract.py`, `test_px06_search_cancel_gui.py`. | 12월의 실제 취소/잘못된 정규식/내 PC/원본 위치 보호를 대조하고 현재 남은 하나의 동작에서 최신 결과만 보여주는지·상한·실패 안내·선택 유효성 검증. 색인 실패를 다른 방식으로 자동 우회하지 않는다. |
| B15 · 확인 (F03/F16) | 미리보기·세부 정보·썸네일: 선택 변경·동의가 다른 탭에 전파·창 종료·지원하지 않는 문서·손상·큰 파일·메타데이터 갱신. `app/winui/m24_preview.cpp`, `preview_controller.cpp`, `file_detail_controller.cpp`, `file_metadata_controller.cpp`, `src/base/file_preview_safe_open.cpp`, `file_preview_supervisor.cpp`, `tests/winui/native_preview_late_events.cpp`, `native_preview_tab_consent.cpp`. | 최근 선택/창 수명 보호와 안전한 읽기·크기/시간 상한 유지. 선택 변경 시 이전 화면이 오염되지 않고 worker 정리·오류 안내가 맞는지 필요한 한 사례만 확인. 새 파일 형식 지원은 B25. |
| B16 · 확인 (R06) | 기존 단일 일반 로컬 파일의 Windows 공유 시트 및 Explorer 위임 경계. `app/winui/m22_transfers.cpp`, [R06b](R06B_DIRECT_SHARE_20261103.md), `tests/winui/test_r06b_direct_share_contract.py`, `test_r06_share_menu_gui.py`. | 동작 변경 필요성/승인 범위가 있을 때 공유 시트의 실제 열기·취소·원래 선택 보호·실패 시 위임을 따로 확인. 앱 메뉴 표시만으로 OS 공유 시트 성공을 주장하지 않는다. 실제 외부 전송 금지. |
| B17 · 확인 (V7) | 세션 복원 실패/잘린 파일·없는 폴더·요청 교체·새 탐색·창 종료·다음 탭 진행. `app/winui/session_coordinator.cpp`, `workspace_restore_coordinator.cpp`, `m23_session.cpp`, `tests/winui/test_session_coordinator_contract.py`. | 수동 복원 없음/잘린 v4의 기존 증거와 저장·삭제 중 복원 차단 및 한쪽 폴더 실패의 [모의 검사](CURRENT_STATUS.md)를 재사용한다. 실제 Windows에서 작업이 겹칠 때 열린 폴더·안내가 유지되고 다음 복원이 정상인지 확인한다. B05는 저장본 무결성, B17은 적용 수명에 한정한다. |

### P2 — 성능·사용성 (기존 동작 유지)

| ID · 상태 | 작업 및 시작 지점 | 최소 완료 기준 / 한계 |
| --- | --- | --- |
| B18 · 조건부 (G08/EP13/PX13) | 대량 폴더 최초 표시·추가 페이지·부분 항목 수·정렬/그룹/이름 필터·스크롤·썸네일·검색 취소·캐시/IPC 비용. `app/winui/MainWindow.xaml.cpp`, `file_list_state.h`, `file_metadata_controller.cpp`, `file_detail_controller.cpp`, `m19_search.cpp`, `src/base/shell_isolated_supervisor.cpp`, `tests/winui/benchmark_app_folder.py`, `benchmark_filtered_folder_gui.py`, `test_large_folder_streaming_contract.py`. | `354dc7d3`의 부분 표시 보강과 기존 8k/필터 실측을 보존. 실제 새 병목 증거가 있으면 같은 로컬 소유 fixture/정확한 바이너리에서 첫 표시·입력 지연·메모리·취소 시간 중 관련 지표를 전후 비교하고 목표를 사전 설정. 2만 모델/2.5만 색인/1천 검색 결과 상한을 임의로 올리지 않는다. |
| B19 · 조건부 (EP14/PX15) | 좁은 창·듀얼 패널, 긴 이름/경로, 메뉴/입력란/검색 결과 가시성, active/선택/포커스/hover/disabled, 빈·오류·진행 화면, 단축키/사용자 안내 일치. `app/winui/MainWindow.xaml`, `FileToolbar.xaml`, [UI_VISUAL_RETEST](UI_VISUAL_RETEST.md), `tests/winui/test_px15_search_layout_gui.py`, `test_px15_search_horizontal_gui.py`. | 이전 26장 검토를 재사용. 실제 변경 또는 중요한 재현 공백 한 화면만 이전/이후 동일 환경에서 GUI와 픽셀을 각각 판정. excluded 고배율/고대비 시험으로 확대 금지. |

### P3 — 정책 결정·안전 검증 선행 신규 기능 후보

아래는 우선순위가 낮은 미지원/확장 후보이며 자동으로 구현할 확정 기능이 아니다. 별도 결정이 필요한 후보를 B01~B19의 완료 조건으로 만들지 않는다.

| ID · 상태 | 구현 후보 및 기존 경계 | 채택 시 첫 완료 기준 |
| --- | --- | --- |
| B20 · 결정 (R07) | 사용자용 Undo/Redo·Ctrl+Z. B04 private Rename 복원만 존재. | B04와 필요한 안전 근거를 충족하고 단일 이름 변경의 지원/충돌/만료/실패/중복/재실행 정책부터 결정. 복사·이동·다시 실행·영속 이력은 이후 독립 확장. 자동 복원 금지. |
| B21 · 결정 | B03의 명시적 중단 복구 UI/작업 기록. | B03의 파일 신원과 영속 영수증 안전 근거를 충족한 뒤 사용자 선택과 복구 불가 안내를 구현할지 결정. |
| B22 · 결정 (EP02/PX11/F14) | 폴더 탭별 보기·열 너비/표시 설정 및 폴더 보기 재시작 복원. 현재 정렬은 PaneTab별, 보기/열은 Pane별, F14는 세션 내 기억. `app/winui/folder_view_controller.h`, `window_workspace_controller.cpp`, `src/base/ui_session.cpp`. | 소유권·저장 스키마·v1~v4 호환/이전 정책·충돌 우선순위를 먼저 승인받고 한 항목부터 검증. |
| B23 · 결정 | 폴더/창 탭을 별도 창으로 분리. `app/winui/window_workspace_controller.cpp`, `session_coordinator.cpp`. | 창 간 작업 소유권·이관/취소·세션/프로필 연계 및 실제 닫기/독립 작업 구분부터 설계. |
| B24 · 결정 (SA05/SA06) | 캐시 외 경로 자동완성, 검색 조건 추천·확장 및 가상 Shell/제공자 범위 확대. `app/winui/MainWindow.xaml.cpp`, `m19_search.cpp`, `search_controller.cpp`. | 공개 API·지원 로컬/가상 범위·읽기/시간/개수 제한·취소·오래된 요청 거부를 정한 후 한 기능 채택. 전체 디스크/네트워크/계정 자동 조회 금지. |
| B25 · 결정 (EP12) | PDF·추가 문서 미리보기와 메타데이터. 현재 안전한 옵트인 텍스트/이미지 범위. `src/base/file_preview_*`, `app/winui/m24_preview.cpp`. | 공개 API·의존성/라이선스·격리·손상/큰 파일·취소 정책부터 평가. 임의 Shell 확장 DLL을 앱 안에 로드하지 않는다. |
| B26 · 결정 (R09/F07) | 파일 즐겨찾기·폴더 북마크 순서/표시 개선·최근 활동의 영속 저장. `app/winui/bookmark_features.cpp`, `recent_activity_controller.h`, `m19_features.cpp`. | 저장 범위·삭제·보존 기간·개인정보 동의와 상한을 결정하고 기존 앱 소유 북마크/옵트인 세션 기록을 유지. OS 탐색기 기록 자동 연계 금지. |
| B27 · 결정 (PX17/R04/EP11) | 추가 안전한 새 파일 템플릿/빈 배경의 바로 가기 마법사. | 이미 지원하는 새 폴더·.txt/.md·선택 항목 바로 가기 엔진 재사용. 새 확장자/포맷·충돌·취소·무덮어쓰기 증명. 전체 Shell New 확장 복제 금지. |
| B28 · 결정 (R06/R08/R10) | 필요한 공유 진입점, 압축 위임 안내, 설치 프로그램별 명령. | B16과 기존 Windows Explorer 위임 범위부터 확인. 실제 외부 전송/계정·장치 변경은 별도 승인. 자체 압축 엔진을 다시 구현하지 않는다. |
| B29 · 결정 (EP15/F12/F15/F17/F18) | 사용자 지정 사진 갤러리 및 클라우드 상태·공급자별 기능/AI 후보. | 실제 개인 사용 가치·기능 제공 환경·공개 API·취소/데이터 접근·개인정보/의존성 검토. 사진·클라우드 계정 자동 검색/업로드/다운로드 금지. 필요성이 없으면 채택하지 않는다. |

**B26 파일 즐겨찾기 한정 수용 (2026-12-05):** 북마크 관리에서 선택한 일반 파일을
즐겨찾기에 추가하고, 원본이 없으면 안내를 읽고, 실제 파일을 지우지 않고 목록에서만
제거할 수 있다. [제품 변경](https://github.com/tngkrwlsmd/flyExplorer/commit/a8bc477c5d0f7b7f1da3d75d1d0658f40de99acc)의 Windows x64 Release와
같은 바이너리로 [실제 WinUI 검사](https://github.com/tngkrwlsmd/flyExplorer/blob/395ec98064dffe04dbd4f0dee18241849464fcac/tests/winui/test_b26_file_favorites_gui.py)를
직접 실행했다. 합성 파일로 **추가·별도 저장, 앱 재시작 후 목록 유지·누락 안내,
목록만 제거·원본 바이트 보존**을 확인했고 앱과 검사는 정상 종료했다. GitHub Actions는
실행하지 않았다. 파일이 있을 때 기본 앱이 정상으로 열리는 흐름과 픽셀 검토는 이 검사의 범위가 아니다.

폴더 북마크의 기존 `bookmarks-v1.txt` 및 `schema=1`은 유지한다. 파일 즐겨찾기는 별도
`file-favorites-v1.txt` / `schema=file-favorites-1`에 사용자가 직접 선택한 드라이브 절대경로의
일반 파일만 최대 100개, 256 KiB 이내로 저장한다. UNC·가상 위치·상대 경로·중복은 지원하지
않으며 OS 최근 기록을 수집하지 않는다. **최근 활동의 선택적 영속 저장은 오프라인 모델
단계이며, 앱 화면·실제 저장소에 아직 연결하지 않았다. B26 전체 완료로 계산하지 않는다.**

**B25 추가 텍스트 문서:** XML은 명시적으로 켠 기존 미리보기에서 UTF-8 원문으로만
표시한다. 태그·엔터티를 해석하지 않으며, 기존 로컬 경로·256 KiB·잘못된 UTF-8
차단은 유지한다. PDF·HTML·SVG 렌더링은 이 변경에 포함하지 않는다.

**B03/B21 중단 복사 복구:** 검토 모델의 합성 검사는 실제 기능 수용이 아니다.
현재 제품은 앱 화면에 중단 복사 검토 목록을 표시하거나 복구·삭제하지 않는다.


### P4 — 코드·검증·문서 유지보수

| ID · 상태 | 작업 및 시작 지점 | 최소 완료 기준 / 한계 |
| --- | --- | --- |
| B30 · 조건부 (구조) | MainWindow의 반복 상태 소유/수명 오류에서 책임 경계를 개선. [ARCHITECTURE](ARCHITECTURE.md)의 기존 Workspace/Session/Navigation/FileOperation/Search/Detail/Preferences/Restore 컨트롤러를 우선 사용한다. | 실제 중복 책임 또는 실패의 근거가 있는 한 동작만 추출. 동작/데이터/스키마 불변 유지. 인터페이스·팩토리의 대규모 증가 또는 파일 분할만으로 구조 개선을 주장하지 않는다. |
| B31 · 조건부 (검증/보안) | 검증 도구의 UIA 행·포커스·오류 표식·증거 수집, 실제 의존성과 공급망/패키지 출처 관리. `tools/winui/run_checks.py`, `tests/winui/gui_failure_evidence.py`, `requirements-gui.txt`, `app/winui/NuGet.Config`, `packaging/provenance.py`. | 최근 완료된 71개 열거/정렬 회귀와 준비 실패 이력을 보존. 구체적인 실패나 보안 경고가 확인될 때만 관련 단위 검증. 최신 활성 보안 경고/실제 설치 의존성은 이번 검토에서 미조회이며 취약점 존재 또는 부재를 단정하지 않는다. |
| B32 · 조건부 (개인 설치/런타임) | 개인용 빌드·실행/설치 패키지의 소스/바이너리·전체 sibling runtime 일치, 설치/삭제 안전성. `README`, `fly.bat`, `packaging/provenance.py`, [VERIFICATION_PROFILE](VERIFICATION_PROFILE.md). | 실제 개인 설치 또는 패키지 요청 시에만 최신 정확한 Release와 provenance, 설치 대상/복구 및 기존 사용자 파일 보호를 확인. 공개 배포·일반 PC 전체 설정 변경은 제외. |

### 작업 소진 시 최종 확인 (기존 지침 유지)

실행 가능한 독립 작업이 없다고 판단하면 완료 선언 전에 AGENTS.md의 실제 Windows 11 Explorer 재대조 게이트를 적용한다. 승인된 Windows VM의 동일 소유 fixture/환경에서 최신 앱과 실제 Explorer를 직접 비교하고, 새로 확인된 차이만 Bxx 또는 새 ID로 등록한다. 기존 수용 범위·고유 듀얼 패널/탭·제외 항목을 유지한다. 별도 승인이나 환경이 없으면 구체적인 미관측 범위와 차단 조건을 기록한다. 문서 비교만으로 실기 비교를 완료했다고 하지 않는다.

## 다음 개발자가 따라야 할 절차

1. **최신 상태 체크포인트:** GitHub `main` 정확한 SHA, 최근 10개 이상 커밋, 비기본 브랜치, 최근 중앙 Windows CI 상태/대기·실행 작업, [CURRENT_STATUS](CURRENT_STATUS.md) 최신 절을 대조한다. PR·chatgpt-codex-connector는 사용하지 않는다. 기준 SHA보다 main이 진행했으면 최신 코드를 우선하며 다른 작업의 변경을 덮지 않는다.
2. **작업 등록:** Bxx/기존 ID, 사용자 증상이나 검증 공백, 정확한 파일·메서드·수용 기준/제외 범위, 관련 진행 작업의 중복 여부를 기록한다. 구현되어 있고 수용된 경우 새 결함으로 올리지 않는다. 요청된 범위의 한 단위를 선택한다.
3. **검사부터:** 관련 기존 소스 계약/호스트 C++ 모의 및 Windows 수용 증거를 확인한다. 실제 제품 handler/model을 사용한 재현을 우선하며 원인이 확인되면 기존 컨트롤러/정책을 보존하는 최소 변경을 한다. 증상·원인·수정 효과·미검증을 구분한다.
4. **필요한 검증만:** `git diff --check`, 영향 소스/계약·필요한 네이티브 검사부터 수행한다. 실제 Windows Release/GUI/픽셀·OS 전역 부작용은 사용자가 승인한 정확한 범위와 [AGENT_EFFICIENCY](AGENT_EFFICIENCY.md), [UI_VISUAL_RETEST](UI_VISUAL_RETEST.md)를 따른다. 동일 성공·전체 빌드/GUI를 관성적으로 반복하지 않는다. 중앙 실행 전 최신 `personal-control-plane`의 AGENTS·TARGETS·실제 워크플로·요청 계약/runner 상태·lease 확인은 필수다.
5. **수용과 반영:** 변경 전후 코드·정확한 SHA·검사 결과·남은 위험·사용자 데이터/설정 보존을 기록한다. 허용 범위에서 비강제 `main` 직접 반영, 원격 재조회, 소유 작업/브랜치 정리. 테스트만 통과한 결과를 제품 전체·Windows GUI·실제 픽셀 PASS로 표현하지 않는다.
6. **후속 갱신:** [CURRENT_STATUS](CURRENT_STATUS.md)에 정확한 완료 근거를 추가하고 이 대기열 해당 Bxx의 남은 경계를 정정한다. 새 결함이 없고 한정 수용이 끝났으면 완료 기준선으로 옮긴다. 미완료가 중요하면 구체적인 다음 행동과 막힌 조건을 남긴다. 성공한 단위를 과거 계획에서 다시 끌어오지 않는다.

### 검증 기록 양식 (각 개발 단위의 종료 시 사용)

| 필드 | 기록할 내용 |
| --- | --- |
| 과제 식별 | Bxx 및 기존 ID, 실제 증상/확인 경계, 변경 목적 |
| 기준/반영 | 시작 main SHA, 수정 파일, 반영 SHA/트리와 범위 |
| 근거 | 재현 명령/fixture, 관측 결과, 원인 분류, 수정 전후 비교 |
| 검증 상태 | 소스·네이티브·Release·GUI·시각 각각 PASS/FAIL/NOT TESTED/BLOCKED, 실제 수행한 것만 |
| 실제 안전 | 파일/설정 보존·정상 종료·소유 정리, 해당할 때만 정확한 증거 |
| 다음 | 미완료 항목 하나와 재개 조건; 완료된 동일 사례 반복 금지 |

## 제외 및 별도 승인 경계 (변경 없음)

- G03 실제 125/150/200% OS DPI, G04 고대비/Narrator, G05 실제 USB/SMB/UNC/매핑 드라이브 시험은 USER-EXCLUDED, G07 실제 한국어 IME는 중단. 자동 재개·일정화하지 않는다.
- PR 전면 금지. chatgpt-codex-connector 명시 승인 없이 사용 금지. 공개 배포·스토어·서명은 개인용 방향에서 제외이며 태그도 별도 요청 없이 생성하지 않는다.
- 사용자 파일/실제 휴지통/전역 클립보드/OS 연결 설정 변경, 외부 공유·전송·클라우드 계정/개인 기록 영속화, 사용자용 Undo/Redo/복원/자동 임시 파일 삭제는 개별 결정과 안전 근거가 필요하다. 기존 일반 개발 승인으로 확대하지 않는다.
- 본 대기열 작성은 문서 변경뿐이다. 새 빌드/GUI/픽셀/보안 실행을 하지 않았다. 위 기준선 및 최근 중앙 성공은 정확한 해당 소스/시험 범위에서만 사용한다.

---

# 이전 날짜별 개발 계획 및 검증 이력 (보존)

이하의 과거 우선순위, 당시 미병합 브랜치, 조건부 PR 허용, 미검증 표기, 이전 실행 방법 등은 역사적 기록이다. 현재 작업 선택은 위 **앞으로 진행할 작업** 및 최신 사용자 지시와 실제 main/검증 결과가 우선한다.

# 2026-12-03 — 검증된 변경과 다음 개발 순서

[최신 검증 현황](CURRENT_STATUS.md)에 실제 Windows 실행과 소스·C++에 그친 범위를 분리했다. 아래 11월 기록은 당시의 이력이다. 검색창 취소·화면 이탈, 빠른 검색, ‘내 PC’ 검색 범위, 주소 편집 중 새로고침, R07의 소유 정상 복원·완료 등록 거절을 다시 미완료로 넣지 않는다.

1. **등록된 기본 앱 실행 불가의 실제 Windows 확인.** 기본 앱이 없는 파일의 실제 열기와 안내, 홈·최근 활동의 지연 응답과 기록 보존은 확인했다. 등록된 기본 앱을 실행할 수 없는 환경은 기본 앱 연결이나 OS 설정을 바꾸지 않는 재현 조건이 확인될 때 검증한다. [최신 검증 현황](CURRENT_STATUS.md)
2. **G01 시작 오류.** 과거 `0x8007006D` 최초 실패 경계에 새 증거가 생기면 helper 종료·응답 전달·UI 완료를 분리한다. 근거 없이 동일 정상 시작을 반복하지 않는다.
3. **그 밖의 Windows GUI 공백.** 최신 `main`과 완료 근거를 비교하고, 재현 가능한 사용자 결함 또는 중요한 미검증 동작 한 가지를 골라 수정·검증한다. 안전한 독립 작업이 남아 있으면 앞선 검증 대기 때문에 이를 보류하지 않는다.

제품 변경은 해당 동작으로 확인한다. 문서나 소스 검사만 변경하면 기존 빌드를 대체하지 않는다. 공개 배포, PR, 기존 브랜치 임의 처리, 사용자 파일·OS 설정 변경, Undo/Redo 연결 및 기존 제외 항목은 범위 밖이다.

---

# 2026-11-21 — 전체 통합 GUI·실제 화면 검토 완료 범위와 다음 경계

정확한 일반 Release 소스 `cb923da7f06d1db3e5130343c42160e51156cfd3`의 [정식 통합 GUI #44872332369](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44872332369)는 정책·전체 소스·Release·창 탭·단축키·필터·폴더 트리·통합 체인까지 PASS다. [실제 어두운 화면 #44873215288](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44873215288)과 [유효한 밝은 설정의 화면 #44873428640](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44873428640) 총 26개를 실제 픽셀로 검토했다. **96 DPI, 1160×680 소유 창의 캡처된 앱 내부 상태에 한정한 수용**이며 OS DPI/접근성/IME/외부 장치 또는 모든 UI 조합을 뜻하지 않는다. 런타임 305개 해시, M19 전체 경로/빈 저장/정상 종료/설정 보존, 자동화 실패와 잘못된 테마 fixture, 증거·정리는 [CURRENT_STATUS.md 최신 절](CURRENT_STATUS.md)을 따른다.

이번 사용자 확대 승인에 따른 통합 GUI/픽셀 작업이 아래의 '이번 범위가 아님' 서술보다 우선한다. 해당 M19 삭제·재시작·조건 세트와 통합 정상 경로를 다시 구현하거나 같은 전체 검사를 기본 반복하지 않는다. 첫 잘못된 Light 묶음은 밝은 테마 수용에서 제외하고 이력만 보존했다. 제품 코드를 바꾸지 않고 수집 코드/fixture만 수정하여 미완료 테마를 재개했다.

**다음 최우선은 G01 과거 실패와 최신 성공의 근거 대조다.** 이번 정상 시작/종료 한 번으로 `0x8007006D` 간헐 원인 해결을 선언하지 않는다. 기존 실패의 정확한 SHA·단계·helper 종료/응답/UI 완료 경계를 먼저 분리하고, 새 실제 재현이 없다면 원인은 NOT VERIFIED로 둔다. R07의 일반 Release 표식 격리·전환 경합·실패/`Post=false`는 독립 미검증 후보다. 이미 통과한 정상 복원·M19·전체 GUI를 자동 반복하지 않는다.

다른 DPI, 고대비/Narrator, 실제 USB/SMB/UNC/매핑 작업 및 중단된 IME는 자동 재개하지 않는다. 사용자 파일·OS 설정·클립보드 변경, Undo/Redo 연결, 공개 배포, PR 및 세 기존 브랜치 임의 처리는 승인 범위에 추가하지 않는다.

---

# 2026-11-21 — M19 삭제 집중 GUI 완료, 다음은 G01 근거 분리

**완료(한정):** `236a240c3106a970b7f229b32153165140ad3b11`의 [Windows VM #44871244054](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/44871244054)에서 소유 최근 위치 두 개의 실제 삭제, 빈 UTF-16 저장·저장 0개, 입력창 재표시·전체 검색 경로 보존, 앱 종료 코드 0, 원본/검사 대상 기존 설정 보존과 fixture 정리를 수용했다. 일반 Release와 전체 런타임 파일별 해시는 재확인했고, 전용 Python 환경·예약 작업·이번 빌드 작업공간 두 개 제거 및 요청 슬롯 idle 복원/읽기 확인도 완료했다. 정확한 실행 파일·해시 목록 SHA-256과 준비 실패는 [CURRENT_STATUS.md의 최신 수용 절](CURRENT_STATUS.md)에 보존한다.

앱 생성 전 Pillow 불일치, 가상환경 래퍼 판정, CRLF 원시 해시 오류는 제품 GUI 실패와 구분한다. 고정 의존성·정확한 커밋 원본·실물 버튼/소유권/저장/경로 판정은 유지했고 실제 삭제 단계는 한 번 실행했다. **M19 전체 통합/재시작/프리셋 조합 및 픽셀 검토는 이번 범위가 아니다.** 이미 수용한 집중 경로를 새 미완료 작업으로 되돌리거나 같은 성공을 반복하지 않는다. 이 요약이 아래 수용 전 계획보다 우선한다.

| 다음 순서 | 남은 단위 | 선택·중단 조건 |
| --- | --- | --- |
| 1 / G01 | 초기 왼쪽 Shell 탐색 `0x8007006D`의 최초 실패 경계 분리 | 기존 실행의 정확한 SHA·단계·helper 종료/응답/UI 완료 증거부터 대조한다. M19 한 번의 정상 시작/종료를 간헐 실패 해결로 확대하지 않는다. 원인·수정 효과는 NOT VERIFIED이며, 새 GUI는 별도 범위 확인 후 한 사례만 선택한다. |
| 2 / GUI·키보드 | M21, V7, 폴더 탭 포커스/Enter, F5, 검색 스크롤, 최근 파일 비동기 완료 중 중요 공백 한 개 | 최신 구현과 실제 수용을 대조해 이미 완료된 사례를 제외한다. 제품 결함·자동화·환경을 최초 실패로 구분한다. |
| 3 / 브랜치 | 세 기존 브랜치의 의미 차이 보존 | 최근 파일 보호와 검색 계약의 main 반영은 재사용한다. 실패 증거 전체 순회와 최초 71개 표본의 의미/비용 차이는 새 필요 근거가 있을 때만 검토한다. 임의 병합·삭제하지 않는다. |
| 4 / R07 | 일반 Release 표식 격리·전환 경합·실패/`Post=false` 중 독립 경계 | G25 정상 소유 복원 한정 성공은 보존한다. 별도 승인/근거 없이 개인 파일 복원·Undo/Redo·Ctrl+Z·영속 이력에 연결하지 않는다. |

이번 요청의 실행 범위는 M19 집중 수용과 정리·문서 갱신까지다. 후속 G01 실행을 자동 시작하지 않는다. G03~G05는 사용자 제외, G07은 중단, 공개 배포와 PR은 금지 상태를 유지한다.

---

# 2026-11-21 — 집중 GUI 수용 전 계획(이력)

작업 시작 기준은 원격 `main` `fe8c29ab5b76447f6f47ec4e3ad4a856df0ec0c6`이다. [현재 현황의 최신 요약](CURRENT_STATUS.md)에 소스·로컬 검증·중앙 증거 접근 한계 및 세 브랜치의 의미 비교를 기록했다. 아래 11월 11일 감사와 그 이전의 다음 작업은 **당시 이력**이며, 최신 main에서 이미 반영된 일을 다시 구현하지 않는다. 이번 작업에는 사용자 지시에 따른 **PR 전면 금지**를 적용한다.

**이번에 완료한 범위:** M19 삭제 후 검색 범위의 부분 문자열 판정을 전체 경로 일치로 강화했다. 실제 검사식을 사용하는 회귀에서 수정 전 잘못된 경로 2개가 허용됨을 재현했고, 수정 후 정상·거부 7조건을 포함한 관련 로컬 계약 27/27 및 변경 Python 2개 정적 검사가 통과했다. 제품 동작·실제 Windows GUI의 수용을 뜻하지 않는다.

| 우선순위 | 실제 남은 단위 | 수용·중단 조건 |
| --- | --- | --- |
| 1 / M19 | 삭제 뒤 소유 SearchPanel 상단 복귀, 입력창 표시와 전체 검색 경로 보존의 실제 집중 GUI | 새 원격 GUI는 별도 허용 범위가 확인된 경우에만 실행한다. 삭제·빈 UTF-16 저장·저장 0개 역사적 성공 기록을 보존하며 정확한 소스/런타임, 소유 fixture, 기존 프로필 불변, 정상 종료/정리를 확인한다. 전체 GUI 재생·가시성/경로 조건 완화·재시도 확대 금지. |
| 2 / G01 | 초기 왼쪽 Shell 탐색 `0x8007006D`의 최초 실패 경계 | `0273b9d`의 소유 helper 종료 분류 구현 이후 실제 증거가 필요하다. 종료·응답 전달·UI 완료 중 최초 실패를 구별하고 제품/자동화/환경으로 분류한다. 현재 원인과 수정 효과는 NOT VERIFIED. 과거 정상 시작/종료를 반복하지 않는다. |
| 3 / GUI·키보드 | M21, V7 세션, 폴더 탭 방향키/Enter/포커스, F5, 검색 스크롤, 최근 파일 비동기 완료 중 중요 공백 한 개 | 최신 커밋과 정확한 수용 근거를 대조한 뒤 실제 실패 또는 별도 미검증 경계 한 개만 선정한다. 이미 구현된 기능과 자동화 선택/포커스 오류를 구별한다. |
| 4 / 브랜치 | 고유 변경·완료 여부 판단 기록 보존 | `619e992` 의미는 `34aa2c6`/`371888a`, `7eddea9` 계약은 `09db5bd`로 반영돼 중복 구현하지 않는다. `f885801`의 전체 순회는 main의 최초 71개 표본과 의미/비용이 다르다. 세 브랜치를 임의 병합·삭제하지 않는다. |
| 5 / R07 | 일반 Release 표식 격리, 창/탭/패널/route 경합, 실패 복원과 `Post=false` 중 독립 경계 | G25 정상 소유 Rename→private 복원 성공은 재사용한다. 별도 승인·새 근거가 있는 한 단위만 검토하며 개인 파일·Ctrl+Z/Undo/Redo·영속 복원 이력으로 확대하지 않는다. |

**권한·검증 범위:** 로컬 소스/계약 검사는 완료했다. 새로운 Windows 빌드·GUI·픽셀·사용자 데이터/OS 설정 변경·공개 배포는 이번에 수행하지 않았다. 과거 실행 #43428178428은 현재 API 404여서 커밋에 남은 성공/실패 기록만 보존하며, 최신 SHA GUI PASS나 해당 실행이 삭제됐다는 결론을 내리지 않는다. G03~G05는 사용자 제외, G07은 중단 유지다. 실행 가능한 미완료 단위가 남아 있으므로 탐색기 실기 재대조나 신규 기능으로 넘어가지 않는다.

---

# 2026-11-11 — 당시 저장소 현황 감사와 후속 판단 기준

[전체 저장소 정적·문서 검토](REPOSITORY_REVIEW_20261111.md)는 `main` `6f7fd9e7fcc058400399f4a3b9b104bb469ace97`을 기준으로 한다. 기능 코드는 변경하지 않았고, 새 Windows 빌드·실기 GUI·시각·보안 동적 검증은 수행하지 않았다.

- **긴급 문서 정합성:** 중앙 Remote Shell 요청 대상/경로가 오래된 지침에 남아 있었으므로 현재 `personal-control-plane`의 per-target 계약으로 정정한다. 새 명령은 실행 직전 live 대상·워크플로로 재확인한다.
- **우선 검토할 기존 코드 후보:** `work/f07-recent-open-stale-completion-20261107`의 최근 파일 열기 완료 콜백 소유권 보호 변경은 `main`에서 빠져 있다. 코드상 완료 처리의 소유권 재검사 부재가 확인됐으나 실제 사용자 GUI 결함은 **미재현**이다. 별도 승인된 기능 수정 단위로 최소 검증 후 판단한다.
- **독립 테스트 후보:** `work/gui-failure-bounded-directory-20261107`의 대형 소유 폴더 실패 증거 수집 메모리 상한 개선, `automation/search-scope-quoted-recursive-20261107`의 검색 작은따옴표 회귀 계약도 `main` 미통합이다. 세 브랜치는 각자 고유 커밋이 있으므로 먼저 비교하고 임의 삭제·병합하지 않는다.
- **R07-23E:** 2026-11-07 테스트 소유 WinUI 정상 경로의 한정 수용은 보존한다. 일반 Release 테스트 전용 표식 부재, 창 종료·탭/패널/route 전환 경합, `Post=false` 실패 분기 및 사용자용 Undo/Redo는 별도의 **미검증/미연결** 경계로 유지한다. 신규 실기/개인 파일 변경 권한이 생긴 것이 아니다.

이 상단 요약이 아래 과거 시점의 '다음 R07-23E' 문구보다 우선한다. 완료된 동작을 다시 결함으로 등록하지 않고, 후속 개발은 승인·실제 검증 범위 안에서만 선택한다.

---

# 2026-11-07 — R07-23E 정상 소유 런타임 집중 수용, 확대 연결 금지

**현재 우선순위 판단:** 정확한 소스 `19101f3baf9a6f4012f3e933ec3bf2d46280de25`에서 [중앙 Windows #42366071785](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42366071785)의 테스트 전용 WinUI x64 Release와 소유 TEMP F2 Rename→private 복원, DispatcherQueue 완료·단회 추적·바이트/파일 ID 보존·기존 설정 불변이 **PASS**했다. [영향 소스 #42366517090](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42366517090)에서 계약 **11/11 PASS**했다. 직전 [#42362156652](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42362156652)의 첫 거절 원인인 `START_CONTEXT_NAV_PENDING`은 정확한 동일 소유 Refresh 요청 완료를 기다린 뒤 원래 소유권을 재검사하는 테스트 전용 수정으로 해결한 범위에서 확인됐다. **이전 worker Post→UI 전달 추적 작업은 반복하지 않는다.**

**남은 미검증 경계:** 이번 빌드는 테스트 전용이므로 새로운 일반 Release의 진단 문자열 미포함 재검증, 창 종료·WindowTab/패널/PaneTab·route 변경과 복원 대기 경합의 추가 실제 GUI, `Post=false`의 실제 UI busy 해제, 실패한 복원 분기 및 시각적 픽셀 결과를 수용한 것으로 확대하지 않는다. 사용자용 Undo/Redo·Ctrl+Z·개인 파일 복원·영속 이력은 계속 비활성화한다. 추가 작업은 별도의 사용자 승인·새 근거가 있을 때에만 선택하고 자동 후속 실행하지 않는다.

---

## 과거 계획(2026-11-06, G25 집중 검증으로 충족): R07-23E worker Post → OnFileCommandCompleted 전달 분리

R07-23E의 실제 F2 Rename은 세 중앙 실행에서 대상 파일 생성까지 완료됐지만, 테스트 전용 trace와 `acceptFileCommand` 이후 계측이 모두 없었다. 따라서 watcher stale이나 private 복원 자체를 다시 시험하지 않는다.

다음 한 단위는 일반 제품에 훅을 넣지 않는 명시적 소유 런타임 빌드에서만 다음 두 사실을 분리한다.

1. 파일 작업 worker의 `FileOperationUiPost` 호출이 true/false 중 무엇을 반환했는지, 그리고 false라면 controller busy 해제가 수행됐는지 기록한다.
2. true라면 DispatcherQueue에 들어간 `UiTask`가 실제 UI 스레드에서 실행돼 `OnFileCommandCompleted`에 진입했는지 정확히 한 번 기록한다.

소유 TEMP의 정확한 원본/대상/trace 경계, 일반 Release 문자열 미포함, 사용자 설정·클립보드·휴지통·외부 전송 금지는 유지한다. 이 계측에서 최초 경계를 확인하기 전 동일 F2→복원 GUI를 반복하거나 사용자 Undo/Redo에 연결하지 않는다. 완료 기준은 변경 소스 계약, 테스트 전용 Windows Release, 실제 소유 GUI의 전달 단계 표식, fixture/설정 보존 및 사용 슬롯 idle 정리다.


## 마지막 개발 단위 완료 후의 필수 후속 점검 (2026-11-07 사용자 지시)

**현재 상태(2026-11-11 정정):** R07-23E의 정상 소유 전달·복원 경계는 2026-11-07 G25에서 한정 수용됐다. 그 이전의 '전달 경계 미완료' 서술은 당시 기록이다. 미검증 경합·일반 Release 격리·실패 경로 및 기존 비기본 브랜치의 고유 변경 검토가 남아 있으므로, 이를 자동으로 완료하거나 탐색기 동등성 종료 게이트가 발동했다고 단정하지 않는다. 최신 `main`과 정확한 증거를 다시 확인한다.

나중에 우선순위 대기열에서 더 이상 실행 가능한 작업을 찾지 못하면, **그 판단만으로 개발을 끝내지 않는다.** `AGENTS.md`의 '미완료 작업 소진 시 Windows 11 탐색기 실기 재대조' 규칙에 따라 승인된 Windows VM에서 현재 기본 파일 탐색기와 최신 flyExplorer를 같은 테스트 소유 폴더·화면·입력 조건으로 직접 비교한다. 기존 [2026-10-31 직접 대조](WIN11_LIVE_COMPARISON_20261031.md)는 과거 기준이며 새로운 실기 대조를 대신할 수 없다.

비교 결과는 누락·오동작, 기존 지원의 다른 진입점, 제품 고유 설계, 설치 환경에 따른 차이, 미검증 영역으로 구분한다. **확인된 미완료 차이만** 재현 방법·필요성·우선순위·완료 기준을 적어 '앞으로 진행할 작업'에 추가하고, 실제 관측과 충돌하는 요구사항·개발 지침만 갱신한다. 확인된 차이가 없더라도 관측 환경과 범위 및 미확인 영역을 기록한 뒤 종료 여부를 판단한다. 기설정 제외 작업, 중단된 테스트, 외부 전송·개인 데이터·OS 설정 변경을 자동으로 재승인하거나 기존 수용 항목을 다시 미완료로 돌리지 않는다.

---

# flyExplorer 향후 작업 전체 정리

기준: **2026-10-31 실제 Windows 탐색기 대조**. 상세 요구사항과 범위는
[직접 대조 보고서](WIN11_LIVE_COMPARISON_20261031.md)의 R01~R12를 따른다.
**2026-11-06 최신 PR·도구 지침:** PR은 독립 검토·격리 통합·실제로 필요한 ChatGPT 이벤트 전달 등 목적이 있을 때 **조건부 허용**한다. 다만 PR 생성·댓글·갱신 전에 해당 저장소의 자동 Codex 리뷰 및 `chatgpt-codex-connector` 개입 가능성을 확인하고, 자동 개입을 차단하거나 개입하지 않음이 확인되지 않았다면 이벤트 전달용 PR을 사용하지 않는다. `chatgpt-codex-connector`는 사용자가 해당 작업에서 명시적으로 금지를 해제하지 않는 한 사용하지 않는다. 이 문서 변경만으로 GitHub 자동 연동이 비활성화됐다고 간주하지 않는다.
**기존 직접 반영 원칙 유지:** 안전성과 필요한 검증을 확인한 변경은 PR 대기 없이 `main`에 직접 반영할 수 있다. PR은 기본 필수 절차가 아니다. 검토한 과거 변경은 72743bf7에서 `main`에 직접 반영했으며, 당시 PR #70과 통합된 임시 브랜치도 정리했다.
과거 계획·PR 대기 기록보다 위 최신 지침과 실제 완료 결과를 우선한다.

## 현재 결론

**2026-11-03 폴더 탭 X 및 붙여넣기 표시 개선 수용:** [제품 `fd149bdc`](https://github.com/tngkrwlsmd/flyExplorer/commit/fd149bdc3dd346227d024872c429c213e11994eb)로 `main`에 직접 반영했다. 원본 C++/XAML `b0c834f6`의 [x64 Release·소스 검사 #41573058875](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41573058875), [실제 비활성 폴더 탭 X·최소 1개 보호·활성/반대 패널 유지 #41578744229](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41578744229), [다크 화면 2장 검토 #41579052393](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41579052393), [19개 파일 범위·공백 검사 #41579279533](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41579279533)를 확인했다. 수용 범위를 넘어서는 라이트·다른 배율·전체 기능 회귀는 미실행으로 유지하고, 이미 통과한 탭 X를 새 미완료 작업으로 재등록하지 않는다.

**2026-11-03 의존성 보안:** `tests/winui/requirements-gui.txt`의 Pillow `12.3.0`을 `13.0.0`으로 올린 [`main` 변경 `8ed3631`](https://github.com/tngkrwlsmd/flyExplorer/commit/8ed3631a67b6f17bd1c5b00b153912ae2d9c8b43) 후 [중앙 조회 #41576527179](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41576527179)에서 이전 Dependabot 경고 **41건 전부 Pillow, 41건 `fixed`, 열린 경고 0건**을 확인했다. Windows 실제 설치 버전 및 다른 공급망 도구의 취약점 0건을 확인한 것은 아니다.

기본 탐색·두 단계 탭·선택·보기·검색·안전한 새 문서 생성·속성 열기는 기록된
범위에서 구현·검증됐다. Windows 탐색기 전체와 같은 기능·환경을 지원한다는
뜻은 아니다. 이미 통과한 사례는 완료로 보존하고 다시 할 일로 세지 않는다.
일반 기능 개발은 사용자 지시로 계속할 수 있지만 데이터·세션 소유권·OS 설정·
외부 전송 등 중요한 정책을 바꾸는 확장은 별도 결정 경계를 유지한다.

## 당시 진행할 작업 (이력)

**R07-23D 후보 단일 인출 경계 수용 및 R07-23E 다음 작업(2026-11-06):** 정확한 소스 `405972874b47a76c64f64a2b7e8ff9dabca8738c`의 [Windows VM #42100556669](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42100556669)에서 관련 계약 **17/17 PASS**, WinUI x64 Release 빌드 PASS, EXE SHA-256 `d6deecc4e1f7268c75701c298bcaa4f5d26bff4328647f2e0b500cd14ace4a3f`, 소유 작업공간 정리 PASS를 확인했다. private WinUI 조합 경계가 현재 owner를 확인한 뒤 컨트롤러에서 후보를 직접 한 번만 인출·이동하므로 호출자가 이미 인출한 후보를 주입·재사용하는 내부 API를 제거했다. 다음 R07-23E는 일반 빌드나 사용자 명령에 테스트 훅을 노출하지 않고, 테스트 소유 WinUI 런타임에서 이 private 경계를 실제 호출해 정상 단회 완료와 창 종료·WindowTab·활성 패널·PaneTab·route 변경 시 알림 폐기를 관측할 최소 실행 경계를 설계·검증한다. 구현 전에 실제 앱 프로세스에서 안전하게 소유 후보를 준비할 방법이 없으면 억지 private handler 호출 대신 그 환경 한계를 기록한다. **Ctrl+Z·Undo/Redo·개인 파일 복원은 활성화하지 않는다.**

**R07-23A 창별 비동기 소유권·결과 단회 전달 한정 수용(2026-11-06):** 정확한 소스 `457b9f11a803202528eb766524ed78d17261b3a1`의 [Windows VM #42058086853](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42058086853)에서 관련 소스 계약 **14/14 PASS**, 실제 테스트 소유 파일 기반 네이티브 C++ **38/38 PASS**, WinUI x64 Release 빌드 PASS, 기존 사용자 프로필 불변·전용 작업공간 정리 PASS. 원래 소유자와 다른 WindowTab/패널/PaneTab/route/파일시스템·Shell 폴더가 작업을 시작하지 못하고, 서로 다른 두 창의 결과가 각 대기열로만 전달되며, 동일 `UiTask`가 재실행돼도 결과 콜백은 한 번만 호출된다. **실제 WinUI 복원 시작·결과 표시 연결과 GUI/사용자 파일 Undo는 미완료·미검증**이다.

**R07-21A WinUI 완료 알림 약한 창 참조 수용(2026-11-05):** `MainWindow::FileOperationUiPost()`가 실제 WinUI 큐에 작업을 등록하되 창 객체를 worker에서 해석하지 않고, UI 대기열에서 실행될 때에만 `weak.get()`과 `mClosing`을 확인한다. 기존 M21 파일 작업 완료 경로에서 사용 중이며, `startTakenRenameRestoreAsync`는 아직 GUI에 연결되지 않았다. 정확한 소스 `50d2e7f87fa8e27d949aae7440b78d30149be203`의 [Windows VM #42052008690](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42052008690)에서 관련 계약 **7/7 PASS**, WinUI x64 Release 빌드 PASS, 소유 작업공간 정리 PASS. 최초 [#42051238274](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42051238274)의 반환형 컴파일 오류는 수정했으며 해당 실행은 빌드 FAIL이었다. GUI 화면, 실제 Undo/Redo 및 기존 네이티브 30건은 이번에 재검증하지 않았다.

**R07-20 백그라운드 복원 수명 보호 한정 수용(2026-11-05):** 정확한 소스 `26b8aaad1922dfde044fc64ea2d68859a9c7c23a`의 [Windows VM #42044879231](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42044879231)에서 관련 소스 계약 **24/24 PASS**, 실제 테스트 소유 파일의 C++ 네이티브 동작 **30/30 PASS**, WinUI x64 Release 빌드 PASS, 개인 설정 보존·임시 작업공간 정리 PASS를 확인했다. 백그라운드 작업은 창 객체가 아닌 공유 상태를 보유하며, 완료 대기열 등록 전과 실제 실행 직전에 창 종료·작업 번호·탐색 세대를 재검증한다. 사용자 GUI·실제 DispatcherQueue·Undo는 NOT TESTED다.

**R07-19 UI 비차단 복원 실행 한정 수용(2026-11-05):** 정확한 소스 `3a2f99674e2c7747d22014e84f19259a636e319d`의 [Windows VM #42040643673](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42040643673)에서 관련 소스 21/21, 전용 네이티브 Release와 소유 파일·동시성 22/22, WinUI x64 Release, 프로필 불변·소유 작업공간 정리 PASS. EXE SHA-256 `731d291b5a827b3ba0b5066955b03fc47f88fccbdccc829ac0da190f25fa03b3`. UI/단축키/실사용 파일/화면은 NOT TESTED이며 아직 연결하지 않았다.

**R07-18 일회성 실행 경계 한정 수용(2026-11-05):** 정확한 소스 `37f566dca823dae13f9cb54ea48f289433d4761c`의 [Windows VM #42036519845](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42036519845)에서 관련 소스·안전 계약 **24/24 PASS**, 실제 C++ 컨트롤러+네이티브 전용 콘솔 **13/13 PASS**, WinUI x64 Release 빌드 **PASS**, 기존 프로필 불변·자체 임시 작업공간 정리 PASS를 확인했다. 처음 [#42036224625](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42036224625)은 옛 UI 미연결 계약이 격리된 컨트롤러 호출까지 금지해 23/24로 중단됐으며, GUI 미연결을 보존하는 한 항목만 수정한 후 성공했다. 실제 테스트 소유 Rename 영수증으로 정상 복원/파일 ID·바이트 보존, 거짓 영수증·중복 실행·탭/경로 변경·창 종료·원본 충돌·동시 호출 거부를 검증했다. **실제 GUI Undo, 사용자 파일 복원 및 네이티브 호출 도중 UI 이탈 경합은 NOT TESTED**이며 아직 연결하지 않았다.

**R07-17 복원 직전 경합 한정 수용(2026-11-05):** 정확한 소스 `06d6c6097c97278b672695ab40c67f3dec3db832`의 [Windows VM #42032411343](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42032411343)에서 관련 소스 13/13, 전용 네이티브 Release 빌드와 소유 파일 경합 8/8, WinUI x64 Release 빌드, 프로필 불변·소유 작업공간 정리 PASS. EXE SHA-256 `7929f60ffadcde1325438dbeca668d707b5b1cbab9ccb8de9d139b3fdb46be4d`. 원본명 선점은 최종 재검사 또는 OS 무덮어쓰기 호출에서 안전하게 거부되고, 부모 이동 시도는 오류 32로 차단됐다. GUI Undo/Redo·실사용 파일·픽셀은 NOT TESTED.


**R07-16 탐색 왕복 소유권 무효화 한정 수용(2026-11-05):** `invalidateRenameOwnerOnNavigation()` 및 작업 시작 세대 재검증을 실제 탐색 승인 경로에 추가했다. [Windows VM #42019376501](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42019376501)에서는 정확한 소스 `27e6586421d2826c8e0cda3343bee26b4a602765`의 관련 소스 **11/11 PASS**, 실제 컨트롤러 네이티브 **26/26 PASS**이나 전체 WinUI 빌드 **C1020 FAIL**이었다. R07-15에서 사용한 조건부 PCH 포함과 제품 MSVC PCH 설정의 충돌로 확인하여 컨트롤러 파일 하나의 프로젝트 설정을 NotUsing으로 수정했다. 수정된 정확한 소스 `1999db07b102965dedbbda88bea457cd7549c783`에서 [Windows VM #42020414704](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42020414704) **WinUI x64 Release 빌드 PASS**, 체크아웃 정리 PASS. UI GUI/픽셀 및 실제 파일 복원은 **NOT TESTED**이고, 변경되지 않은 네이티브 동작 26건은 기존 정확한 소스 근거를 재사용했다.

**R07-15 실제 C++ 컨트롤러 23/23 한정 수용(2026-11-05):** 정확한 소스 `ee39c31ea928b31bccabbae6425ac75de583bdd9`의 [Windows VM #42017316589](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42017316589)에서 네이티브 Release 빌드 PASS, 실제 제품 `FileOperationController.cpp`를 포함하는 전용 테스트 23/23 PASS 및 소스 보호 계약 3/3 PASS, 기존 프로필 불변·소유 작업공간 정리 PASS를 확인했다. 합성된 성공 영수증, 무효한 파일명, 전송 함수 호출 시 중단하는 테스트 전용 경계로 검사한 결과다. **전체 WinUI 제품 빌드·GUI·실제 파일 복원은 NOT TESTED.** 기존 R07-13의 79건을 다시 실행하지 않았고 사용자용 Undo/Redo는 미구현으로 유지한다.

**R07-14 소스·빌드 한정 수용(2026-11-05):** 정확한 제품 소스 `3b055ce1a76924c399e91c6ae266caf823c81717`에서 인출 후 일회성 재확인·대기 후보 폐기 코드를 반영했다. [Windows 소스 #42003245497](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42003245497)의 관련 7/7 및 [Windows Release #42004028953](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42004028953)의 x64 제품 빌드와 소유 체크아웃 정리 PASS. 첫 빌드 [#42003728525](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42003728525)는 NuGet 임시 경로가 260자를 넘어 소스 C++ 컴파일 이전 FAIL이었고, 짧은 전용 경로에서 해결했다. **독립 컨트롤러 C++ 실행 사례/GUI/픽셀/파일 복원은 NOT TESTED**, 이미 검증된 R07-13의 네이티브 79건은 재실행하지 않았다. 파일 시스템 변이와 실행 시점 리스크를 여전히 미수용으로 보존한다.

**R07-13 한정 수용(2026-11-05):** 부모 폴더 이동과 원래 경로의 다른 폴더 재점유 시 기존 영수증의 파일 복원 거부·ID/바이트 보존 2건을 추가했다. 정확한 소스 `68d614a97e08bfc672c75cf0b6d213aaa0e6d385`에 대해 [Windows VM #42000391557](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/42000391557)에서 R07 소스 계약, M21 x64 Release 네이티브 컴파일 및 테스트 소유 파일 **79/79 PASS**, 기존 설정 불변·전용 작업공간 정리 PASS를 확인했다. 이 수용은 순차적 폴더 변경 사례에만 해당하며 실제 동시 경합·전체 WinUI 빌드·GUI·화면은 **NOT TESTED**다. 기존 77건 수용도 정확한 당시 SHA에 보존한다.

**R07-14 다음 미완료 작업:** 복원 후보를 한 번 인출한 이후에도 **실제 복원 호출 순간** 창·패널·폴더 탭·route/ticket과 작업 유효성이 유지되는지 재확인하고, stale 후보·중복 호출을 안전하게 거부할 계약을 분리한다. 인출 시점 검사만으로 실행 시점 권한을 인정하지 않는다. 호출 직전/도중 부모 폴더의 동시 변경은 별도 안전성 검증 문제로 남긴다. **검증 전 사용자용 Undo/Redo·Ctrl+Z 또는 전역·영속 이력으로 연결하지 않는다.**

**이전 R07-12 이후 계획(당시 R07-13 미완료 기록, 현재는 위 한정 수용이 우선):** R07-12의 정확한 소스 `fa1771934c744e60eec9e53c950f40dc0909477f`는 [Windows VM #41995665162](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41995665162)의 M21 x64 Release **컴파일 PASS, 테스트 소유 파일 네이티브 77/77 PASS**, 사용자 설정 불변·소유 체크아웃 정리 PASS로 확인됐다. **복원 원시 함수의 해당 테스트 범위는 수용됐으므로 동일 조건을 불필요하게 재실행하지 않는다.** 다음 단위는 실제 사용자용 Undo 연결이 아니라, **외부에서 부모 디렉터리를 이동·삭제하거나 원본 이름을 점유하는 경합**을 분리한 테스트 전용 보호 계약을 설계하고 기존 파일 ID·최종 경로 검증이 보장하는 것과 보장하지 못하는 것을 검증하는 것이다. 창·패널·탭·route/ticket의 **복원 실행 순간** 소유권 재확인과 인출 이후 재사용 차단도 별도 미완료이며, 검증 전에는 Undo/Redo·Ctrl+Z·세션 저장 연결을 하지 않는다. GUI/화면·제품 전체 빌드 및 다른 OS 버전은 미검증이다. 아래의 R07-10/9/8 항목은 당시 실패/대기 기록이며 최신 R07-12 네이티브 수용 결과를 뒤집지 않는다.

**2026-11-05 R07-10 NULL 루트 복원 오이동 차단(소스 한정 수용):** Win32 확장 이름 변경의 `RootDirectory`만 부모 디렉터리 핸들에서 NULL로 바꾼 [정확한 소스 `c1ab5b2c` Windows #41987547104](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41987547104)에서 소스 **35/35**, x64 Release 네이티브 컴파일 PASS, 테스트 파일 77건은 **75/77 FAIL**. 이전의 오류 87 대신 API 성공(`error=0`)을 얻었으나 원본/대상 폴더 어느 쪽에도 파일이 없었다. [추가 ID 진단 #41988089601](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41988089601)의 `cwd_id_match=1`은 **파일이 프로세스 작업 폴더로 잘못 이동**했음을 입증한다. 해당 폴더는 테스트용 격리 체크아웃 내부였고 정리됨. **위험한 NULL 루트 설정을 즉시 폐기**, `RootDirectory=parent.h`로 되돌리고 재도입 금지 계약을 추가했다. 정확한 안전 수정 소스 `43dcef7c`의 [#41988475539](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41988475539)는 **관련 Python 8/8 PASS**, 독립 작업공간 정리 PASS. 이후 테스트 함수 이름만 명확히 바꿨으며 해당 최신 이름 변경은 실행 재검증하지 않았다. **복원 네이티브 77/77은 여전히 미통과**이고 부모 핸들 방식도 오류 87이므로 GUI Undo/Redo·Ctrl+Z를 연결하지 않는다. **다음 우선 작업: 원래 파일의 실제 디렉터리에 바인딩하는 지원 API/권한/버퍼 계약을 별도 테스트 소유 파일에서 증명하고, 그 뒤에만 독립 복원 원시 함수와 단일 작업 소유권을 연결할지 판단**. 원본명 덮어쓰기, 단순 프로세스 상대명, 상위 경로 경쟁을 무시한 절대 경로 대체는 금지한다.

**2026-11-05 R07-9 복원 실행 차단(두 Win32 방식 모두 75/77 FAIL):** R07-8 네이티브 복원 코드가 포함된 정확한 `3d02558fe5467eebf211bf9709d47666e3997813`의 [#41981398953](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41981398953)는 **M21 x64 Release 컴파일 PASS**, 소유 파일 검사 **75/77 PASS, 2 FAIL**이었다. [진단 #41981791738](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41981791738)은 `FileRenameInfo` 호출의 Windows 오류 **87(ERROR_INVALID_PARAMETER)**과 원본명 부재·대상명 보존을 확인했다. 부모 핸들 유지와 `ReplaceIfExists=FALSE` 조건을 보전한 채 `FileRenameInfoEx` + 플래그 0을 한정 비교했으나 SHA `9065d22c1c0aeb4436efdd411ca8b7dc64cc4352`의 [#41982303138](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41982303138)도 **R07 소스 34/34 및 C++ 컴파일 PASS, 네이티브 75/77 FAIL, 같은 오류 87**이었다. **정상 복원/중복 요청 거부 2건은 미완료, UI Undo/Redo·Ctrl+Z 연결 금지**다. 원인 인자가 특정되지 않았으므로 더 위험한 절대 경로/덮어쓰기 API로 우회하지 않는다. **다음 개발 우선순위: 격리된 테스트 소유 파일만 사용하는 디렉터리 핸들 바인딩 대안의 원자성/경합 안전 계약을 먼저 검증하고, 성공 근거가 있을 때만 코드 적용**. 기존 75건 PASS, 설정 불변·임시 작업공간 정리 증거는 재사용하고 같은 실패 사례를 그대로 반복하지 않는다. 앱 빌드/GUI/픽셀은 이번에 실행하지 않았다.

**2026-11-05 R07-8 복원 네이티브 테스트 작성 완료·실행 대기:** 독립 복원 함수의 테스트 전용 파일 사례를 기존 M21에 **8건 추가(전체 기대 77건)**했다. 정상 복원 후 파일 ID/바이트 동일성, 비검증·위조 영수증, 대상 누락, 원본 이름 충돌, 기존 쓰기 핸들, 중복 복원 거부를 검증 대상으로 정했다. 정확한 소스 `608404a7c9f1cf83cd557f7260259af7e5212bbf`의 [Windows VM #41977843188](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41977843188)에서 **R07 Python 소스 계약 34/34 PASS**, 소유 체크아웃 정리 PASS만 확인했다. 첫 [#41977661567](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41977661567)의 오래된 69건 기대값으로 인한 **33/34 FAIL**은 보존한다. **네이티브 C++ 컴파일·실제 77건 실행·앱 GUI/픽셀은 수행하지 않았다.** 다음 우선 단계는 검증 실행 허용 범위 안에서 **변경된 M21 x64 Release 컴파일 + 테스트 소유 로컬 파일 77건의 실제 결과 확인**, 실패 발생 시 첫 원인만 수정하는 것이다. 성공하더라도 정확한 작업 소유권의 실복원 호출 연동, 부모 폴더 외부 이동·경합, 사용자용 Undo/Redo는 별도 미완료다.

**2026-11-05 R07-8 원자적 무덮어쓰기 복원 원시 함수(소스 32/32 PASS, 네이티브 미수용):** 독립 `restoreRenameNoReplace`는 검증된 단일 Rename 영수증에서 부모 디렉터리·파일 핸들 ID 및 내용 메타데이터를 확인하고 `DELETE` 권한 핸들로 `FileRenameInfo`의 `ReplaceIfExists=FALSE`, `RootDirectory=유지된 부모 핸들`을 지정해 원래 이름으로 복원을 시도하도록 구현했다. 네이티브 실패·성공 후 재검증 실패를 명확히 구분하며, 덮어쓰기·수동 삭제·재시도·롤백은 금지한다. **UI/작업 소유권 ticket과 연결하지 않았으며** 정확한 소스 `9cfba11ba63e0daeba3a84702d106991f6ed4f73`의 [Windows VM #41962356186](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41962356186)에서 **R07 소스 32/32 및 신규 5/5 PASS**, 테스트 전용 체크아웃 정리 PASS를 확인했다. 첫 [#41962094352](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41962094352)의 주석 기반 소스 범위 오류 **31/32 FAIL**은 보존한다. **C++ 컴파일·테스트 소유 실제 복원은 NOT TESTED**. 이름/부모 이동 경합 및 반환 값의 사후 재사용 가능성에 대한 실증 수용 전에는 사용자용 Undo를 활성화하지 않는다. **다음 우선 작업은 수정된 C++의 별도 컴파일 검증 허용 범위 확인 및 승인된 테스트 소유 로컬 파일에서의 원자적 복원/원본 이름 충돌/핸들 경합/부모 변경 사례 검증**이다. 소스 계약 통과를 실제 복원 검증으로 확대하지 않는다. 사용자 데이터, 기존 세션 형식, 전체 앱 빌드·GUI는 이번에 변경/검증하지 않는다.

**2026-11-05 R07-7 단일 후보 인출(전용 소스 계약 5/5 PASS):** 기존 임시 Rename 후보를 `takeRenameRestoreCandidate`로 **동일 mutex 아래 한 번만 반환·삭제**하도록 변경했다. 다중 호출 중복 인출, 오래된 ticket/창·패널·탭·route/폴더의 불일치 및 예외 시 안전하게 실패하도록 계약을 추가했다. 후보를 가져간 후의 재사용·UI 탭 이동 이벤트·원본 이름 충돌을 막는 보증은 아니며 **파일 쓰기·실제 복원·Ctrl+Z/Redo 없음**. 정확한 R07-7 SHA `15251587b3e22b655a3bd0b67ad7dd76584ad925`의 [Windows VM 전용 #41959646943](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41959646943)에서 **Python 소유권 계약 5/5 PASS**, 소유 체크아웃 정리 PASS를 확인했다. **다음 우선 단위: 작업 소유권 재확인·파일과 경로 식별자·유지된 DELETE 핸들·원본 이름 무덮어쓰기 원자적 복원을 별도 안전 경계로 설계·검증**. 이 변경의 C++ 빌드·GUI·실제 복원은 NOT TESTED다.

**2026-11-05 R07-6 작업 소유권 후보(소스 한정 수용):** `FileOperationController`가 성공한 단일 Rename의 검증된 파일 ID·완료 ticket·창 탭·패널·폴더 탭·route·표시 경로를 일치시켜 임시 후보를 보관하고, 새 작업/창 종료/조회 불일치에서 폐기하는 범위는 정확한 SHA `67d9ba35be3fb10d1ed466fa8a854772453be26f`의 [Windows VM #41958774791](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41958774791)에서 R07 Python 소스 계약 **26/26 PASS**(신규 4건 포함), 소유 체크아웃 정리 PASS로 확인했다. **C++ 빌드·GUI·사용자 파일 복원은 미검증·미구현**. R07-7은 별도 변경이므로 동일 SHA의 통과로 대신하지 않는다.

**2026-11-05 R07-5 안전 관측 네이티브 한정 수용:** 이전 [#41951610572](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41951610572)에서는 부모 DELETE 공유 차단을 잘못 가정해 **67/69 PASS, 2 FAIL**이었다. 이 가정을 폐기하고 부모 폴더 128비트 ID, 대상 파일 핸들의 파일 유형·ID·링크 수·삭제 대기·크기·수정 시각 및 원래 이름 비점유를 재관측하도록 수정한 정확한 소스 `33c7d1d0625a2b653c63f87159bbd59b050e924b`를 [중앙 Windows #41955278343](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41955278343)에서 **R07 소스 계약 22/22, M21 네이티브 Release 컴파일, 소유 파일 검사 69/69, 사용자 설정 보존, 임시 작업공간 정리 PASS**로 한정 수용했다. **원래 이름을 원자적으로 예약하지 않으며 보호 해제 뒤 안전 보증은 없다.** 제품 전체 WinUI Release·GUI·픽셀·실제 복원은 이번 검증에서 NOT TESTED다. **다음 우선 작업은 원본 이름 무덮어쓰기 복원을 위한 정확한 소유권·경합 방지 계약을 설계하는 것**이다. 실제 Undo/Redo, Ctrl+Z, 원자적 복원, window/pane/tab/route/ticket 바인딩은 미구현이며 정책 결정과 별도 수용 전에는 UI로 노출하지 않는다.

**2026-11-04 R07-4 짧은 대상 파일 핸들 보호 한정 네이티브 수용:** `RenameTargetLease`는 R07-3의 유효한 순간 관측에 대해서만 대상 파일을 `FILE_READ_DATA|FILE_READ_ATTRIBUTES`, `FILE_SHARE_READ`로 열어 핸들을 유지하고, 같은 볼륨/128비트 파일 ID·크기·수정 시각과 원래 이름의 비점유를 재검증한다. [정확한 소스 `ec44b50d` Windows #41781670269](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41781670269)에서 **R07 소스 계약 21/21, 네이티브 Release 빌드, 테스트 소유 파일 명령 60/60, 기존 설정 보호·임시 체크아웃 정리 PASS**. 첫 [#41781410527](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41781410527)은 `std::equal_n` 오기로 컴파일 실패였고 이후 정확한 표준 `std::equal`로 고쳤다. R07-3과 Rename의 `CompareStringOrdinal` 실패(0)도 `CSTR_LESS_THAN`/`CSTR_GREATER_THAN`만 허용하도록 수정했다. [현재 제품 x64 Release #41781872051](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41781872051)은 기록 시점 진행 중으로 **별도 완료 확인 대상**. **원래 이름은 원자적으로 예약되지 않으며, 임대 해제 뒤 파일 보호도 종료**된다. 실제 Undo/Redo·Ctrl+Z·복원 핸들/DELETE권한·원본 이름 원자적 무덮어쓰기·정확한 작업 소유권은 **미구현**. GUI·픽셀·실제 Undo 미검증. [정책](R07_UNDO_RECEIPT_POLICY_20261103.md).

**2026-11-04 R07-3 복원 전 읽기 전용 재검증 한정 네이티브 수용:** `inspectRenameRestore`에서 R07-2의 검증된 이름 변경 결과·원래 경로 미점유(`ERROR_FILE_NOT_FOUND`만 허용)·현재 대상의 같은 볼륨/128비트 ID/크기/수정 시각을 확인한다. 불확실한 경로·외부 변경·원래 이름 충돌·대상 누락을 모두 거부한다. [Windows VM #41662348650](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41662348650)에서 정확한 소스 `cd3c83d604ac5da4704cfba240a60ef1f6152683`의 **소스 14/14, 네이티브 Release 빌드, 실제 테스트 소유 파일 명령 55/55, 변경 공백·임시 공간/기존 설정 보호 PASS**. [제품 x64 Release #41662666694](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41662666694)는 정확한 R07-3 소스에서 **최종 SUCCESS**였다. 새 R07-4 코드의 Release 결과는 위 #41781872051로 별도 판정한다. 다음 우선 작업은 **원본 경로 원자적 무충돌 예약, 유지되는 대상 파일 핸들·외부 수정 검증, 창·탭·route/ticket 소유권, 복원 안전성**을 설계·검증하는 단계다. 현재 일치 판정은 **즉시 만료할 수 있는 관측**일 뿐, Undo/Redo 파일 쓰기 권한이 아니며 사용자용 Ctrl+Z/Redo는 **미구현**이다. GUI·픽셀·실제 복원 미검증. [세부사항](R07_UNDO_RECEIPT_POLICY_20261103.md).

**2026-11-03 R07-2 읽기 전용 파일 동일성 증거 구현·네이티브 수용:** `RenameSelected`의 기존 `MoveFileW`를 바꾸지 않고 일반 로컬 파일의 이름 변경 전후 **볼륨 번호·128비트 파일 ID·크기·수정 시각**이 같을 때만 증거를 남긴다. 재분석 지점·부모 재분석 지점·다른 드라이브·폴더·복수 하드링크·조회 실패에는 영수증을 발급하지 않으며, 어떠한 실제 Undo/Redo·덮어쓰기·전역 이력·세션 포맷도 추가하지 않았다. [Windows 소스·독립 네이티브 #41657292869](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41657292869)는 정확한 소스 `c3486e1b247a22ecec388168eb23166650b59b9c`에서 **소스 5/5·M21 native Release 빌드·실제 48/48 파일 명령·소유 정리 PASS**. 처음의 Remote Shell 명령 인자 실패 [#41656448397](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41656448397)와 오래된 Python 예상 건수 실패 [#41656844843](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41656844843)는 보존했다. [제품 x64 Release #41657641687](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41657641687)는 정확한 소스의 `release-build-only` 실행에서 **runner-health·x64 Release EXIT=0, 최종 SUCCESS**로 확인됐다. 이 빌드 전용 PASS는 전체 소스·실제 GUI·Undo 수용이 아니다. **실제 Undo/Redo는 여전히 미구현**, 다음은 복원 전 원본 경로 비어 있음/대상 ID·외부 수정·핸들 기반 경합 보호를 별도로 안전 검증하는 단계다. GUI·픽셀·파일 되돌리기 실행 NOT TESTED. [R07 정책](R07_UNDO_RECEIPT_POLICY_20261103.md).

**2026-11-03 R06 앱 공유 메뉴 한정 Windows GUI 수용:** 제품 소스 변경 없이 단일 로컬 파일의 실제 우클릭 메뉴에서 R06b 직접 공유·R06a 탐색기 위임 **둘 다 활성화**, 폴더·복수 선택의 `Shift+F10` 메뉴에서 R06b **비활성화**·R06a **활성화**를 소유 WinUI 창으로 확인했다. [신규 소스·중앙 계약 #41647512565](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41647512565) 3/3 PASS. [첫 Windows GUI #41647705586](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41647705586)는 단일 파일 PASS 후 폴더의 물리 우클릭 메뉴가 보이지 않아 FAIL로 보존한다. 키보드 메뉴로 한정한 검사 수정의 [소스 3/3 #41649149905](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41649149905) PASS 후 [정확한 SHA `dee652f1` 중앙 GUI #41649330703](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41649330703)에서 GUI 의존성·x64 Release·메뉴 집중 GUI **모두 PASS**, 앱 종료/기존 설정 SHA·소유 원본/fixture 보존 필수 표식 통과. **Windows 공유 시트 자체 열기/취소·수신 대상·외부 전송·독립 화면 픽셀은 NOT TESTED**이며, 공유 시트 자동 클릭·전송을 수행하지 않는다. [수용 범위](CURRENT_STATUS.md).

**2026-11-03 SA01/SA02 기능 GUI 한정 수행·수용, 중앙 판정기 증거 오류 수정:** 처음 [Windows GUI #41625266953](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41625266953)는 압축 창의 `SearchPanel` 결과 영역을 스크롤하지 않은 테스트 문제로 FAIL했다. 스크롤 처리만 교정한 `b0acf9dc`의 [실제 Windows GUI #41628765731](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41628765731)는 x64 Release 및 앱 소유 GUI 프로세스 **EXIT=0**, SA01 4개/SA02 2개/원본 파일·기존 설정 보존·정상 종료 표식 PASS를 기록했다. 다만 중앙 Actions 결과 자체는 `PRESENT 6`인 설정 보존 표식을 단독 행으로 오판한 상위 판정기 때문에 **FAIL로 보존**한다. 최신 `run_checks.py`는 숫자 접미사·원본 6개 SHA 동일성·전 기능 표식을 엄격하게 검증하도록 수정했고, [Windows 한정 소스·실제 표식 재현 #41629897365](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41629897365) **4/4 PASS**, 변경 공백·임시 소유 정리 PASS. **수정 판정기로 실제 GUI를 새로 실행한 것은 아니다.** SA01/SA02 실제 기능 동작은 기록된 한정 GUI에서 관측됐으며 독립 픽셀 비교·라이트 테마·전체 GUI는 미실행이다. SA03의 기존 GUI PASS를 다시 검증하지 않는다. [증거와 경계](CURRENT_STATUS.md).

**2026-11-03 SA03 주소 후보 없음 안내 한정 GUI 수용:** `f8afd19d`의 전용 소스 5/5·GUI 하네스 9/9 [#41619560572](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41619560572) PASS. 첫 GUI 실행 [#41619741501](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41619741501)은 사용자 Python에 Pillow 12.3.0이 설치돼 있어 고정된 13.0.0 확인에서 중단된 환경 실패였다. 중앙 CI 작업공간의 일회용 Python 가상환경으로 해결하고 [정적 계약 #41621281211](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41621281211) PASS를 확보했다. **[실제 Windows GUI #41621456846](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41621456846)에서 격리 패키지·Release·SA03 안내/ESC 복원/기존 후보 숨김과 PX12 한정 실제 GUI 모두 PASS**. 해당 한정 GUI 성공을 재시험 대상으로 되돌리지 않으며, R06 공유 GUI와 SA03 독립 화면 픽셀/다른 테마·전체 회귀는 별도 미검증으로 둔다. SA01/SA02의 후속 실제 한정 GUI 성공과 중앙 판정기 FAIL 이력은 위 최신 기록이 우선한다. [근거](CURRENT_STATUS.md).

**2026-11-03 소스·Release 검증 갱신:** 보기 8종/열 크기 조절/새 항목 메뉴에 관한 오래된 검사 5건을 제품 코드를 바꾸지 않고 교정했다. [현재 정확한 제품·검사 SHA `eabfebd4` 중앙 Windows CI #41617142673](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41617142673)에서 runner-health·policy·전체 source·**x64 Release 빌드 EXIT=0 PASS**가 확인됐다. 아래 SA01~SA03·R06a/R06b·R07-1 항목의 `Release 미검증` 문구는 **각 기능의 최초 코드 반영 당시 기록**이며, 현재의 컴파일 공백은 해소됐다. **그러나 R06a/R06b 실제 공유 메뉴·공유 창 실행/취소, R07 실제 Undo 실행, 관련 화면 시각 검증은 미검증 또는 미구현**이다. SA01~SA03 검색·주소창의 후속 한정 GUI 수용 기록은 위 최신 항목이 우선한다. 이후 작업은 관련 실제 사용 경계를 한 단위씩 검증하고, 이미 수용된 소스/빌드/다른 UI 결과는 반복하지 않는다. [근거 및 변경 파일](CURRENT_STATUS.md).

### 2026-11-03 검색·주소창·Windows 11 탐색기 잔여 격차 검토 (현재 우선순위)

[전용 소스·요구사항 검토](SEARCH_ADDRESS_WIN11_GAP_REVIEW_20261103.md)에 검색·주소창 기능과 2026-10-31 Windows 11 직접 대조의 수용 상태를 새 `main` 기준으로 정리했다. 이번은 **문서·소스 검토만** 수행했고 Windows GUI·Release·실제 탐색기 직접 비교를 새로 실행하지 않았다.

- **SA01 코드 반영·한정 기능 GUI 관측 PASS (픽셀 미검증):** Windows 인덱스 선택 시 미지원 조건(정규식·내용·대소문자 구분·폴더 대상)과 현재 설정의 충돌을 실행 전에 안내하도록 `MainWindow.xaml`·`m19_features.cpp`·관련 선언과 전용 소스 계약을 추가했다. 기존 `validateSearchQuery` 실패 차단·인덱스 자동 우회 금지는 유지한다. 당초 구현 시점에는 Release·GUI·화면을 미검증했다. **후속 x64 Release 및 실제 한정 GUI 성공 표식은 위 #41628765731에서 관측**, 상위 판정기 오류와 미검증 픽셀 범위는 위 최신 요약에 따르며 **중앙 Actions FAIL 자체를 PASS로 바꾸지 않는다**.
- **SA02 구현·한정 기능 GUI 관측 PASS (픽셀 미검증):** 검색 결과 목록의 기본 64px은 유지하고 사용자가 `결과 펼치기`를 누르면 160px로 확대, `결과 접기`로 원복할 수 있게 했다. 검색 결과·선택·검색 조건·엔진은 변경하지 않으며 기존 검색 패널 최대 400px/파일 패널 최소 160px 보호를 유지한다. [전용 소스 4건+기존 레이아웃 1건 #41585429901](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41585429901)은 **5/5 PASS**이며 정확한 소스 변경 공백 검사와 테스트 소유 작업 정리도 PASS. 당초 구현 당시에는 Windows 빌드·실제 GUI·화면 검증이 없었다. **후속 x64 Release 및 실제 한정 GUI 성공 표식은 위 #41628765731에서 관측**했으며, 같은 Actions 실행의 상위 표식 판정 실패 이력과 미검증 화면 픽셀은 위 최신 요약에 따른다.
- **SA03 구현·수용 검증 대기:** 주소를 입력하는 동안 기존 캐시의 추천 후보가 0개이면 `추천할 주소가 없습니다. 경로를 입력하고 Enter를 누르면 직접 이동을 시도합니다.`를 **비클릭 안내문**으로 표시한다. 추천 후보가 있으면 기존 버튼 목록만 표시한다. 최대 8개 후보/캐시 검사 2,048개·Enter 경로 직접 제출·ESC·키보드 후보·기존 실패/보류 탐색 보호를 유지하고 입력 중 디스크·네트워크 조회를 추가하지 않는다. [전용 소스 계약 4/4 #41586541585](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41586541585)과 변경 공백 검사, 소유 작업공간 삭제는 PASS. Windows Release·실제 GUI·화면 시각 수용은 별도 기록까지 **미검증**으로 취급한다.
- **조건부 SA04/SA05:** 기존 검색 취소·늦은 결과 보호, 주소 후보 키보드·탭 전환 성공은 재사용한다. 미관측 경계는 새 재현 증거가 있을 때만. 캐시 외 후보 수집·공급자 확장은 범위/취소/시간 상한의 설계 후 별도 채택.
- **R06b 단일 로컬 파일 공유 시트 소스 구현·검증 대기:** 공식 창별 `IDataTransferManagerInterop`으로 파일 한 개에 한해 Windows 공유 시트를 요청하도록 구현했다. Share 대상 선택·외부 전송은 사용자가 Windows에서 직접 결정한다. [명확한 범위/수명/오류 경계](R06B_DIRECT_SHARE_20261103.md). [신규 5건+R06a 4건 #41590098369](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41590098369) **9/9 PASS**, 메뉴 로컬 경계 보완 [1/1 #41590400588](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41590400588) PASS. 최초 구현 당시 Release·실제 GUI는 NOT TESTED였다. 후속 [x64 Release·앱 공유 메뉴 #41649330703](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41649330703)는 한정 PASS이나 **Windows OS 공유 시트 자체 열기·취소·외부 전송 및 화면 픽셀은 NOT TESTED**이며 오류 시 R06a 위임 경로를 유지한다.
- **R06a 공유 진입점 구현·수용 검증 대기:** 선택 항목 메뉴에 `공유 옵션: Windows 탐색기에서 선택`을 추가해 기존 파일 선택 위임을 재사용한다. 사용자가 Windows 탐색기에서 공유 메뉴를 직접 선택해야 하며 앱은 파일을 자동 전송하지 않는다. [범위·안전 계약](R06_SHARE_DISCOVERY_20261103.md). [최초 소스 15건 #41588257250](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41588257250)의 1건 실패(기존 R08 안내 문구 기대값)는 수정 후 [해당 1건만 #41588581717](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41588581717) **PASS**, Git 공백 검사와 실패/후속 소유 작업공간 정리도 PASS. Windows Release·실제 GUI·화면은 미검증이며, R06b는 별도 소스 구현 후 Windows 공유 시트 실행 검증이 남아 있다.
- **R07-1 이름 변경의 원래 경로 보존 완료 (당시 검증 이력):** 성공한 단일 Rename 요청의 원래 경로만 기존 비동기 파일 명령 완료에 더했다. [Undo 안전 설계](R07_UNDO_RECEIPT_POLICY_20261103.md)대로 당시에는 실제 파일 ID·기존 대상 충돌·외부 변경·경합 검증이 없어 **Ctrl+Z/Redo·실제 복원 작업은 아직 구현하지 않는다**. [첫 소스 4건 #41591666994](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41591666994)는 3 PASS·테스트 구조체 범위 오해 1 FAIL, [수정된 1건 #41591962701](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41591962701) **PASS**, 변경 공백 검사·테스트 소유 디렉터리 정리 PASS. 당시 별도 Windows 빌드·GUI는 미검증이었다. 후속 R07-2의 ID·충돌 네이티브 PASS와 미구현 Undo 범위는 위 최신 항목이 우선하며, 실제 Undo GUI는 여전히 미구현이다.
- **R08~R10:** ZIP은 기존 Windows 위임 수용, 파일 즐겨찾기와 공급자별 명령은 별도 검토한다. R01~R05·R11~R12·탭 X를 미완료로 재등록하지 않는다.

**R48 빈 배경 세부 정보 창: 정확한 제품 main 실행 파일 실제 마우스 한정 수용 (2026-11-03):** [Windows VM R48 #41570052882](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41570052882)에서 수용 R39 제품 소스 `a5a721f21ceab812ea9894d15d08184e35062296`와 현재 `main`의 `app/winui`·`src/base`를 직접 비교해 제품 코드 차이 **0건**, EXE SHA256 `5a1098cdd77cee4f7a33cedb55e1573e73f97219d921fc1d828c6d407db8c202` 및 Shell helper 해시를 확인했다. 계측 없는 실제 제품 EXE를 **별도 소유 실행 폴더**에 복사해 빈 배경 우클릭 → 보기 → 세부 정보 창을 실제 마우스로 두 번 열기·닫기 **PASS**. 메뉴 체크/닫힘·암묵 미리보기 차단, 원본 파일 바이트·기존 설정 보존, 정상 종료, 소유 프로필·fixture·예약 작업·실행 폴더 정리 PASS. 원본 R39/R46 바이너리와 빌드 체크아웃은 수정하지 않았고 새 빌드나 픽셀 시각 비교는 실행하지 않았다. 이전 R44/R45 실패는 해당 시점의 이력, R47 계측 GUI 성공은 구별된 증거로 유지한다. **제품 `main`의 R44 진입 미검증 공백은 이 한정 환경에서 해소됐다.** 신규 제품 코드 병합·재검증은 불필요하다.

**R11 단축키 안내 한정 수용:** [R11 개발·검증 기록](R11_MENU_SHORTCUT_HINTS_20261031.md)과 [Windows 소스·Release #41195478631](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41195478631)의 26/26 소스·Release PASS, [GUI 실행 #41199151346](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41199151346)의 앱 소유 메뉴 5종·원본 보존·정상 종료, [GUI 증거 확인 #41199490778](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41199490778) 및 1160×640 다크 화면의 Ctrl+X/Ctrl+C/Ctrl+Shift+C/F2/Delete 표시를 수용한다. 최초 GUI 실행의 상위 결과 경로 오류는 제품 실패로 취급하지 않고 로그로 보존한다. 코드가 독립적으로 분리돼 있어 R12 미수용 기능은 포함하지 않는다.

**R12 보기 메뉴 세부 정보 창 한정 수용 (2026-11-03):** [R39 x64 Release #41469825133](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41469825133)에서 소스 계약·C++ 컴파일 PASS, [R42 실제 마우스 #41548314025](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41548314025)에서 보기 버튼과 세부 정보 메뉴를 실제 두 번 눌러 열기·닫기, 명령 정확히 2회, 보완 Tapped 1회, 오래된 명령 0회 PASS, [R43 키보드 #41548691840](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41548691840)에서 Alt+Shift+P와 Alt+P PASS. 원본 파일·기존 설정 보존 및 정상 종료를 확인했으며 [main `d268c421`](https://github.com/tngkrwlsmd/flyExplorer/commit/d268c42190fab65125281ddb627a5adafba113b0)에 반영하고 수용된 임시 브랜치를 삭제했다. 이전 R17~R38 실패·격리 문제는 [역사적 진단 기록](R12_VIEW_SECOND_CLICK_20261102.md)에 남긴다. 별도 픽셀 검토와 빈 배경 우클릭 하위 보기 메뉴는 미검증이다.

**R44 빈 배경 우클릭의 세부 정보 창 진입: 당시 미수용 (R48에서 후속 수용):** 기존 `ShowAppBackgroundContextMenu`에는 같은 패널 토글을 호출하는 체크 메뉴가 있다. [첫 소유 GUI #41551471623](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41551471623)와 [R45 소유 목록 영역 확인 후 GUI #41552172203](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41552172203)는 모두 첫 하위 ‘보기’ 메뉴 항목을 찾기 전에 중단됐다. [소유 진단 #41552732665](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41552732665)은 오른쪽 클릭 픽셀이 앱 소유 `LeftFiles` 목록 내부이고 앱이 전면에 있지만 기본 네 메뉴 항목이 모두 검색되지 않았음을 확인한다. 따라서 **메뉴 항목의 두 번 실제 마우스 클릭은 아직 미검증**이며 제품 결함 여부도 단정하지 않는다. R42 툴바 메뉴·R43 키보드 수용은 유지하고, 후속 작업은 우클릭 이벤트 도달과 `MenuFlyout.ShowAt` 표시·닫힘 경계를 분리한다. 실패 증거를 보존하고 동일 시나리오만 재실행하지 않는다.

**R46 원인 분리 진단 (Windows 소스 3/3·x64 Release PASS, GUI 전면 창 확보 실패):** [후보 브랜치](https://github.com/tngkrwlsmd/flyExplorer/tree/diag/r44-background-details-context-20261103)에 환경 변수로만 켜지는 빈 배경 우클릭·메뉴 생성·ShowAt·Opening/Closed 단계 기록을 마련했다. [소스 계약 #41554376099](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41554376099)은 3/3 PASS. 최초 빌드 요청은 안전 검사 단계에서 차단됐으나 이후 [Windows Release #41555206143](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41555206143)은 정확한 R46 소스 `3d8082a0fcaaa62b388ba4bd34aa853cd2c9e642`를 빌드해 종료 코드 0 PASS, EXE SHA256 `e4a0f06f72c31decd734b4d6b8310f97d5114fafdd0efdfe1dc030cfab608006`을 확인했고 기존 R39 수용 EXE 백업을 보존했다. **[R46 소유 GUI #41561310294](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41561310294)는 첫 물리 우클릭 전에 앱 전면 창 확보 실패로 중단됐다.** [작업자 오류 확인 #41561447481](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41561447481)에서 `Test-owned app did not regain foreground`가 최초 실패이고, 앱은 정상 종료·원본 파일 및 기존 설정 보존으로 확인됐다. `missing_test_owned_trace`는 우클릭을 수행하지 못해 발생한 미관측으로, 메뉴 결함 증거가 아니다. 다음은 동일 GUI 반복이 아니라 테스트 소유 창의 전면 전환 경계만 제한 진단한 뒤 안전한 입력 환경이 확보된 경우에 한해 R46 이벤트 단계를 수집하는 일이다. 기존 R12/R42/R43 수용을 재시험하거나 R44 진단 코드를 제품 `main`에 병합하지 않는다.

**R47 빈 배경 세부 정보 창 실제 GUI 한정 PASS (소스 4/4, 두 번의 물리 마우스 클릭):** [격리 진단 브랜치](https://github.com/tngkrwlsmd/flyExplorer/tree/diag/r47-background-foreground-precondition-20261103)의 테스트 파일 2개만 변경해, 소유 앱이 이미 전면이면 중복 포커스 전환을 생략하고 그렇지 않을 때 한 번만 요청하도록 했다. 전면 전환 실패 시 소유 창/프로세스의 제한된 상태만 기록하며 다른 앱 창 정보·이름·PID는 수집하지 않는다. [Windows VM 읽기 전용 세션 점검 #41563115463](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41563115463)에서 Explorer 사용자 세션 1개를 확인했으나 실제 잠금/전면 가능 여부는 미확인이다. [소스 계약 #41563593031](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41563593031)은 정확한 R47 후보에서 **4/4 PASS**, 변경 파일 2개/소유 디렉터리 정리 PASS. **당시에는 GUI·실제 우클릭이 미검증**이었으므로 R44 제품 결함 여부를 단정하지 않는다. 진단 코드는 제품 `main`에 병합하지 않고 기존 R46 실행 파일·R12 성공 증거를 보존한다. **GUI 실행 전 사전 준비 이력:** [전용 중앙 스크립트](https://github.com/tngkrwlsmd/personal-control-plane/blob/main/scripts/tasks/Invoke-FlyExplorerR47ForegroundBackgroundGUI.ps1)는 R47 테스트 변경 2개만 격리 적용하고 기존 EXE 해시를 재확인하며 새 증거 경로를 쓴다. [Windows VM 문법·정적 계약 #41565413509](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41565413509)은 PASS, **당시에는** 실제 GUI 입력/토글이 NOT TESTED였다. 이후 사용자가 실제 실행을 요청했다. **빌드 작업공간 보존 보완 (후속):** 동일 전용 스크립트의 `git checkout` 동작을 제거하고, R47 테스트 2개를 별도 `overlay` 디렉터리로 읽어 원본 Git blob과 대조하도록 개선했다. [Windows VM 스크립트 문법·정적 보호 검사 #41566522191](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41566522191) **PASS**. R46 빌드 체크아웃은 변경하지 않도록 설계했지만, 실제 overlay 생성 및 GUI 실행 결과는 **당시 미검증**이었다. **후속 실제 GUI 검증 완료:** [Windows VM R47 #41568799194](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41568799194)에서 소유 앱 전면 `already_owned` 확인 후 빈 배경 우클릭→보기→세부 정보 창 **실제 마우스 두 번으로 열기·닫기 PASS**, 세부 정보 창 체크 상태·메뉴 닫힘·미리보기 비자동화 PASS. 이벤트 `right_tapped`·`background_show`·`background_open`·`background_closed`를 포함한 **20개(각 경로 2회)** 기록. 사용자 기존 설정 및 소유 원본 바이트 보존, 앱 정상 종료, 테스트 폴더·프로필·예약 작업 정리 PASS. **한계:** 해당 결과는 R46 계측 빌드 EXE SHA256 `e4a0f06f72c31decd734b4d6b8310f97d5114fafdd0efdfe1dc030cfab608006` + R47 테스트 조합에만 해당하며 R47 당시 정확한 제품 `main`의 R39 바이너리 별도 우클릭 GUI와 픽셀 리뷰는 미실행이었다. **후속 R48 #41570052882에서 제품 원본 실행 파일의 실제 마우스 검증은 PASS**, 픽셀 리뷰는 여전히 미실행이다. R46 진단 계측 코드의 제품 `main` 병합은 하지 않는다.

**R18 세부 정보 창 키보드 바로 가기 Windows 한정 수용:** Windows 탐색기의 `Alt+Shift+P`를 기존 세부 정보 창 열기·닫기에 연결했다. [R18 개발·검증 기록](R18_DETAILS_KEYBOARD_SHORTCUT_20261101.md) 및 [소스 24/24·Release #41284881498](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41284881498), [실제 키보드 GUI #41286258463](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41286258463) **PASS**. 기존 `Alt+P`와 파일 본문 미리보기 동의, 테스트 원본/실제 설정 및 정상 종료·정리를 확인했다. 다크 테마/소유 로컬 환경 한정; 화면 픽셀 검토는 미실시. 이 키보드 단축키의 기존 성공은 이후 R12 실제 마우스 수용과 구분해 보존한다.

**R05 Terminal GUI 수용 완료:** [R05 후속 수용](R05_TERMINAL_FALLBACK_20261031.md)과 [Windows GUI #41182673672](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41182673672)의 메뉴 클릭·새 Terminal 창 생성·닫기·원본/설정 보존·정상 종료 PASS를 재사용한다. 과거 HEAD 사전 조건 FAIL은 해결 전 이력이다. 픽셀 검토 및 다른 환경은 미검증이다.

**R04 선택 항목 바로 가기 한정 수용:** [R04 구현·검증](R04_SELECTED_SHORTCUT_IMPLEMENTATION_20261031.md)의 고정 로컬 일반 파일/폴더 한 개에 대한 .lnk 생성은 [Windows native+Release #41184095052](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41184095052) 및 [실제 GUI #41184675172](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/41184675172)에서 PASS. 빈 배경 새 바로 가기 마법사, 다중 선택, 픽셀 검토는 별개 미수용 범위다. 초기 GUI 메뉴 조회 실패는 기록을 보존한다.


**R03 내용 보기 종료 결함 해결·8종 한정 수용:** [원인·실제 Release/GUI/화면 근거](R03_CONTENT_ACCEPTANCE_20261031.md)를 확인한다. 과거 [GUI 실패](R03_CONTENT_RUNTIME_FAILURE_20261031.md)는 이력으로 유지하되 이제 현재 미완료 작업으로 반복하지 않는다. 기존 R03 여섯 모드·타일·v4 소유 정책과 G03~G05/G07 경계는 그대로다.

**R03 타일 및 내용 보기 완료:** [타일 수용](R03_TILES_ACCEPTANCE_20261031.md)과 [내용 보기 수용](R03_CONTENT_ACCEPTANCE_20261031.md)으로 기본 탐색기 보기 8종의 한정 진입·표현을 구현했다. 과거 [타일](R03_TILES_PENDING_20261031.md)·[내용](R03_CONTENT_RUNTIME_FAILURE_20261031.md) 실패 기록을 유지한다.

R02 빈 배경 분류 4종은 [제품·Release·실제 GUI·Dark 화면](R02_BACKGROUND_GROUPING_20261031.md)의 정확한 범위에서 수용했다. R03는 [아주 큰 아이콘](R03_EXTRA_LARGE_ICONS_20261031.md)·[타일](R03_TILES_ACCEPTANCE_20261031.md)·[내용 보기](R03_CONTENT_ACCEPTANCE_20261031.md)를 추가해 **8종 한정 수용**했다. 기존 0~6 번호·세션 v4 포맷·패널 소유 계약을 유지한다. R04 선택 항목 한 개의 바로 가기와 R05 현재 폴더 Terminal도 각각 검증한 범위에서 수용했다. 추가 구현 후보는 아래에서 별도 결정하되, 미관측 공유/압축/Undo/세션 정책을 자동 채택하지 않는다.

### 직접 대조 후 우선 진행할 개발 목록

Menu 키의 Windows 검사8/8·Release, 실제 선택/빈 배경 메뉴·취소/포커스 복귀와
Dark/96 DPI 화면은 수용했다. 기존 출력 처리 실패 #41153452286은 보존하고,
교정 후 빌드 #41154212946 및 실제 대조 #41154600002, 화면 #41155003190을 재사용한다.

| 순서 | 작업 | 실제 확인한 차이와 완료 조건 |
| --- | --- | --- |
| 완료 / R02 | 빈 배경의 분류 방법 | 기존 상단 보기 메뉴의 그룹화 4종을 빈 배경에서도 사용. 체크 상태와 활성 패널/탭·확인창 차단을 유지하며 새 엔진을 만들지 않는다. |
| 완료 / R03 | 아주 큰 아이콘·타일·내용 보기 추가 | 앱 8종 지원. Dark/96 DPI 소유 GUI·픽셀 한정 수용이며 다른 OS/DPI/제공자/재시작 복원은 미검증. |
| 완료(한정) / R04 | 선택 항목 한 개의 바로 가기 만들기 | Windows native 45/45·Release 및 실제 마우스 우클릭→.lnk 생성 GUI PASS. 빈 배경 새 바로 가기 마법사·픽셀 검토는 별도 후보. |
| 완료(한정) / R05 | 현재 폴더에서 Windows Terminal 열기 | 실제 새 Terminal 창 열기·닫기·원본 보존·정상 종료 GUI PASS. 별도 픽셀 검토와 다른 환경은 미검증. |
| 별도 설계 / R06~R10 | 공유·Undo/Redo·압축 위임 안내·파일 즐겨찾기·환경별 명령 | 실제 진입점 차이는 확인했으나 실제 전송/압축/Undo·계정 기능을 실행하지 않았다. 외부 전송·기록/데이터 영향 정책을 유지한다. |
| 완료(한정) / R11 | 선택 항목 우클릭 메뉴의 기존 단축키 5종 안내 | 소스 26/26·Windows Release·소유 GUI·Dark/96 DPI 1160×640 실제 화면에서 Ctrl+X/Ctrl+C/Ctrl+Shift+C/F2/Delete 글자 표시 PASS. 명령 핸들러·클립보드·파일 변경 정책 불변. |
| 완료(한정) / R12 | 보기 메뉴에서 세부 정보 창 접근 | R39 소스·Release, R42 완전 마우스 두 번 클릭, R43 Alt+Shift+P·Alt+P, 원본·설정 보존 PASS 후 main 직접 반영. 빈 배경 우클릭 하위 보기 메뉴는 별도 R44 검증 범위. |

### 기존 기능에 남은 검증 공백

아래는 확인된 버그 목록이 아니다. 사용자 영향이 있거나 다음 수정이 실제로
해당 경계를 바꿀 때 한 건씩 선정한다. 단순히 미검증 표시를 없애기 위한
전체 조합 검사·동일 성공 반복은 하지 않는다.

| 항목 | 남은 경계 | 진행·완료 조건 |
| --- | --- | --- |
| 검색 취소와 늦은 결과 | 새 검색 조건/범위 변경 뒤 이전 응답이 표시·선택·이동을 덮지 않는 경계 | 기존 로컬 취소와 현재/하위 폴더 검색·원본 항목 선택 성공은 재사용한다. 새 범위에서 실제로 미관측한 경계 중 의미 있는 한 사례만 선정한다. |
| 주소 후보의 탐색·탭 상태 | 다른 탭/반대 패널 캐시를 쓰는 도중 탐색 중 상태·탭 전환·중복/상한 처리 | 기존 반대 패널 후보 이동 및 모델 성공을 재사용한다. 임의 경로 입력 중 디스크·네트워크 I/O를 자동 추가하지 않는다. |
| 확인창 중 명령 차단 | 빈 배경 변경 메뉴와 파일 작업 내부 직접 진입의 실제 차단 | F6 우회 수정과 충돌 취소 복구는 완료다. 새로 노출되는 실제 진입점이나 증상이 있을 때만 확인하며 private handler 강제 호출이나 전체 전송 변형을 만들지 않는다. |
| 미검토 화면·키보드 전환 | 실제로 검토하지 않은 한 화면의 겹침·선택·스크롤·포커스 등 | 새 UI 변경 또는 중요 사용자 동작과 연결된 한 단위만 고른다. 소유 화면을 직접 검토하고 전체 테마/환경 수용으로 확대하지 않는다. |

### 추가 개발 후보 — 현재 미구현 범위 또는 부분 지원 확장

R01~R12 중 직접 관측한 차이는 위 우선순위를 적용한다. 아래 Home/클라우드/검색 등의 미관측 범위는 기존 후보이며, 이 표는 모든 항목의 일괄 구현 일정이 아니다. 기존 기능과 소스부터 대조해
필요한 차이와 사용자 가치를 확인한 뒤 가장 작은 단위를 순서대로 채택한다.
특히 아래 '결정 필요' 항목은 기존 정책을 임의로 바꾸지 않는다.

| 분야 | 앞으로 검토·구현할 수 있는 작업 | 현재 기능과 구분할 점 / 완료 기준 |
| --- | --- | --- |
| 기본 조작·단축키 | 남은 Windows 기본 조작과 도움말/메뉴의 일치 | Menu 키는 완료했다. R01은 한정 수용됐다. R02를 먼저 진행한다. 이미 구현한 Ctrl+1~9·Backspace·Alt+Enter 등은 다시 만들지 않는다. 두 단계 탭의 명령 대상을 명확히 한다. |
| 새 항목 만들기 | 추가 문서 종류·안전한 템플릿 | .txt/.md와 새 폴더는 기존 엔진을 재사용한다. 새 종류의 이름·확장자·충돌·취소를 확인한다. 전체 Shell New 확장 지원을 약속하지 않는다. |
| 검색 확장 | 검색 조건·제안, 인덱스/제공자 범위와 결과 제한 안내 개선 | 현재 폴더/하위 폴더·직접/Windows 인덱스 검색은 이미 있다. 실제 지원 대상·취소·늦은 결과 거부를 확인하고 클라우드 검색과 구분한다. |
| 주소·가상 위치 | 캐시에 없는 경로 후보, Shell 가상 위치/공급자 경로 지원 확대 | 현재는 제한된 캐시 기반 후보다. 대상·읽기 비용·취소/상한·실패 시 마지막 경로 보존을 먼저 정한다. |
| 세부 정보·미리보기 | 추가 메타데이터와 지원 파일 형식, PDF 등 문서 미리보기 | 현재 안전한 opt-in 텍스트/이미지 범위를 유지한다. 공개 Windows 기능과 격리 경계를 우선하며 임의 확장 DLL을 앱 안에 로드하지 않는다. |
| 홈·최근 활동 | 채워진 최근 항목/자주 쓰는 폴더의 사용성, 항목 정리·빈 상태 | 로컬 홈·즐겨찾기·동의한 세션 내 활동은 있다. 영속 기록은 개인정보·지우기·보존 기간 결정이 먼저다. 기존 빈 홈/축소 화면 성공을 반복하지 않는다. |
| 빠른 액세스 | 즐겨찾기 순서·표시 개선 또는 Windows 고정 폴더 연계 | 앱의 private bookmarks와 OS Quick access는 다르다. OS 기록을 자동 읽기/가져오기/변경하지 않는다. |
| 연결 프로그램·공유 | 기존 연결 프로그램 기능의 필요한 검증 및 Windows 공유 UI 확장 | 파일 열기와 외부 전송을 구분한다. 정확한 선택 대상·취소를 확인하며 실제 공유 전송은 별도 승인 경계다. |
| 실행 취소·다시 실행 | 안전하게 되돌릴 수 있는 파일 작업과 이력 | 복사/이동/이름 변경 중 지원 범위, 충돌·만료·복구 불가 작업을 먼저 설계한다. 실제 복구가 보장되기 전에 활성 명령을 표시하지 않는다. |
| 탭·창·보기 저장 | 탭별 보기/열 너비, 폴더별 보기의 재시작 복원, 탭을 별도 창으로 분리 | 결정 필요. 현재 PaneTab별 정렬/v4, 패널별 보기·열, 세션 내 폴더 보기 기억은 의도된 동작이다. 별도 창/세션 정책을 자동 변경하지 않는다. |
| 압축 관련 사용성 | Windows 탐색기로 넘기는 경로의 안내·지원 범위·오류 피드백 | 기존 Windows 위임은 수용됐다. 자체 ZIP/7z/TAR 엔진을 자동 복원하거나 압축 기능 전체를 새로 만들지 않는다. |
| 갤러리 | 사용자가 고른 사진 폴더의 통합 보기·날짜별 묶음·원본 위치 이동 | 결정 필요. 개인 사진 라이브러리를 자동 스캔하지 않는다. 선택 루트·취소·표시 제한을 정한다. |
| 클라우드 상태 | OS/공급자가 제공하는 동기화·온라인/오프라인 상태 표시 | 결정 필요. 공개 제공 정보가 있을 때만 표시한다. 새 계정 연결·업로드·다운로드·클라우드 성공 판정을 자동 추가하지 않는다. |

### 조건이 생겼을 때만 재개할 유지보수

| 항목 | 재개 조건 | 처리 원칙 |
| --- | --- | --- |
| 대량 폴더 성능·메모리 | 새 체감 저하 또는 실제 병목 근거 | 한 시나리오를 계측하고 바뀐 병목만 수정한다. 기존 8k 개선과 필터 실측을 재사용하며 20,000/25,000 제한을 근거 없이 늘리지 않는다. |
| 시작·종료 안정성 | 닫힌 #68/#69와 같은 문제가 새로 재현되거나 새 종료 실패 관측 | 정확한 소유 프로세스/코드·첫 오류·필요한 스택을 확보한다. 이전 실패 기록만 보고 완료 이슈를 다시 열거나 전체 GUI를 반복하지 않는다. |
| 검증 실행기·검사 코드 | stderr 처리·UIA 행 재생성/포커스 등 구체적 결함 관측 | 실행 요청·검사 결함과 제품 실패를 분리한다. 성공한 빌드/동작을 유지하며 실패한 단계만 고친다. 새로운 범용 제어 체계를 임의로 추가하지 않는다. |

## 별도 승인·결정 경계

- 전역 Windows 클립보드를 실제로 읽거나 쓰는 시험(경로 복사 포함).
- 실제 휴지통 변경, 사용자 파일 변경, 실제 외부 공유/전송.
- 새 클라우드 계정 연결, 활동 기록 영속 저장 또는 OS 탐색기 기록 연계.
- 탭별 보기·열/별도 창 등 현행 세션 v4와 상태 소유권을 바꾸는 선택.
정상 사용과 필요한 변경 검증을 통과한 변경의 main 직접 반영은 이미 승인됐다. 같은 범위의 PR 생성이나 반복 승인 요청을 기본 단계로 두지 않는다.

이 항목들은 지금 자동 실행할 확정 작업이 아니다. 구체적인 결과와 영향을
준비해 필요한 시점에 결정한다. 사용자 파일·설정과 기존 세션은 보존한다.

## 제외·중단 상태 유지

- 실제 125/150/200% OS DPI 시험, 고대비·Narrator 시험, 실제 USB/SMB/UNC/매핑 드라이브 시험은 사용자 제외다. 재제안·일정화하지 않는다.
- 실제 한국어 IME 시험은 사용자 중단 상태다. 자동 재개하지 않는다.
- 공개 배포·스토어·서명·공개 릴리스는 개인 사용 제품의 현재 목표가 아니다.
- 개인 PC/로컬 desktop/RDC/chatgpt-codex-connector로 우회하지 않는다.

## 완료 상태로 보존할 최근 작업

- [R01 선택 항목·현재 일반 로컬 폴더의 속성 메뉴](R01_PROPERTIES_MENUS_20261031.md): 코드25/25·Release 및 정확한 파일/폴더 창·Dark 메뉴/96 DPI 실제 화면을 한정 수용. 준비/reader 실패는 보존하며 기존 루트/가상/네트워크 제한은 유지한다.

- Menu 키의 선택/빈 배경 메뉴·취소/포커스·정상 종료와 실제 Dark/96 DPI 화면.

- F3/F4/Alt+D/Ctrl+R 별칭, 지원 보기 단축키와 F11 창 최대화/복원.
- 표시 항목 선택 해제/반전, 새 폴더·빈 .txt/.md 생성과 이름 편집 포커스.
- 검색 범위 선택·원본 항목 선택, 반대 패널 캐시 주소 후보의 기록된 범위.
- Backspace 이력 이동, Ctrl+D 확인창 진입, Ctrl+휠 보기 전환, Ctrl+1~9 작업공간 선택.
- Alt+Enter 단일/복수 속성의 Release·실제 입력·Light/96 DPI 화면/보존 확인.
- 기존 홈·검색 축소·열 조절·점파일 유형/.txt 아이콘·미리보기 문자/포커스·탭 정렬/v4 복원과 시작/종료 이슈의 한정 수용.

각 항목의 정확한 코드·실행 파일·환경·성공과 미검증은 CURRENT_STATUS와 개별
기능 기록을 따른다. 완료가 전체 Windows 탐색기 동등성이나 모든 환경의 성공은 아니다.

## 다음 단위의 완료 기준

최신 상태 확인 → 현재 차이/목표 한 가지 확정 → 기존 구조로 최소 구현 →
변경 부분과 실제 의존성 검사 → 필요한 영향 부분 Windows 빌드/소유 GUI →
해당 실제 화면 직접 검토 → 파일/설정 보존·성공 소유 정리 → 검토·PR/문서 반영.
이미 검증된 범위는 재사용한다. 코드·모델·빌드·GUI·실제 화면의 결과를 분리한다.

## 최근 변경의 기존 검사 증거

### 2026-10-29 후속 1~4순위 실행 현황 (기준: `7e28366c`)

| 순위 | 진행 결과 | 수용 경계 |
| --- | --- | --- |
| 1 EP05/PX01 | **제품 수정 + 집중 소스 통과** — 파일 충돌 확인 대화상자 중 상단·빈 배경 메뉴와 실제 전송 진입의 차단 조건 일치 | [코드·검사](FOUR_PRIORITY_EP05_EP01_PX11_PX13_20261029.md), 집중 계약 3/3의 일부. Release·실제 선택/포커스 GUI 미검증 |
| 2 EP01 | **제품 수정 + 집중 소스 통과** — 폴더 탐색 pending 중 상위 버튼, 직접 뒤로/앞으로/상위 호출 차단 | [코드·검사](FOUR_PRIORITY_EP05_EP01_PX11_PX13_20261029.md), 탐색 계약 13/13. 실제 연속 요청·실패 복원 GUI 미검증 |
| 3 PX11 | **기존 v4 정책 유지, 기능 추가 보류** — PaneTab별 정렬/패널별 보기·열 너비는 의도된 계약. 임의의 v5 마이그레이션 없음 | [기존 제품 결정 제안](PX11_TAB_PRESENTATION_PROPOSAL.md). 탭별 보기 저장은 미채택·미구현 |
| 4 PX13/G08 | **제품 수정 + 결정적 모델 검사 통과** — 숨김/파일명 필터 먼저, 기존 안정 정렬 나중. 8개 모드·8천 합성 항목의 최종 항목 순서 동등 | [코드·검사](FOUR_PRIORITY_EP05_EP01_PX11_PX13_20261029.md), 2/2. 실제 Windows 성능·GUI·Shell 콜레이션 미검증 |

집중 18/18 [중앙 #40844041193](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40844041193) + 기존 영향 의존 계약 26/26 [중앙 #40844503080](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40844503080), **44/44 소스/모델 PASS**. 지난 완료 항목의 전체 회귀를 다시 요구하지 않으며 실제 Windows 빌드/GUI 검사는 해당 변경 기능의 후속 게이트로만 둔다. PX11 상태 소유 규칙을 사용자 승인 없이 전환하지 않는다.

## 완료 상태로 보존할 작업

2026-10-30 추가: [Ctrl+1~9 작업공간 번호 선택](NUMBER_TABS_20261030.md)의 두 작업공간 기능/Light 화면 수용을 보존한다.

2026-10-30 추가: [파일 목록 Backspace와 이름 포커스 화면](KEYBOARD_BACKSPACE_20261030.md)의 정확한 로컬 수용을 보존한다. 다른 테마/모든 비동기 상태/전체 제품 수용으로 확대하지 않는다.

아래는 한정 수용 범위이며, 새 수정의 미검증 게이트와 구분한다.

| 항목 | 현행 판정과 정확한 범위 | 근거 / 남는 경계 |
| --- | --- | --- |
| PX02 통합 홈 | 제한된 로컬 홈의 Release·집중 GUI 수용 완료 | [유한 수용 기록](PX02_HOME_OVERVIEW_ACCEPTANCE.md), 제품/테스트 `66b2c6a4`. 기본 기록 OFF·즐겨찾기 모음·명시적 세션 활성화·즐겨찾기 이동 범위다. 채워진 활동 타일·클라우드 Home·별도 화면 수용으로 확대하지 않는다. |
| PX06 검색 취소 | 로컬 직접 탐색 중 취소·표시 결과 지우기·늦은 결과 거부 수용 완료 | [유한 수용 기록](PX06_SEARCH_CANCEL_STATUS.md), `6bbc94f4`, 중앙 #40691104646. 색인/클라우드 검색 전체나 성능 수용은 아니다. |
| PX10/L08 열 조절 | 좌·우 이름/유형/크기 열의 네이티브 커서·실제 드래그·너비 복원 수용 완료 | [최신 UI 점검](UI_UX_AUDIT.md): 왼쪽 `b5e6e11f`와 오른쪽 `e887f64d`의 각 기록 범위. 독립 커서 픽셀 검토·모든 드래그 경합은 별개다. 과거 Arrow/오른쪽 잠금 데스크톱 기록으로 재개하지 않는다. |
| PX12 주소 후보 키보드 | 제한된 후보 Up/Down·경계 유지·Escape 및 기존 유효/실패 후보 동작 수용 완료 | [키보드 수용 기록](PX12_KEYBOARD_CANDIDATE_ACCEPTANCE.md), 정확한 `3bbfc73b`, 중앙 #40778973319. 임의 디스크/제공자 자동완성과 [기존 부분 화면 비교](PX12_VISUAL_COMPARISON_20261023.md)는 별도다. |
| M23 앱 내부 로컬 Copy | 명시한 파일/폴더·충돌·대화상자 안전 시나리오 수용 완료 | [유한 수용 경계](M23_ACCEPTANCE_BOUNDARY.md). 자동으로 충돌 변형을 늘리거나 모든 Move/제공자로 확대하지 않는다. |
| G01 집중 시작·종료 문제 | 초기 탐색 #68과 열 조절 후 ToolTip 종료 충돌 #69의 집중 이슈는 완료로 닫힘 | [현재 상태](CURRENT_STATUS.md)·[오류 이력](ERROR_HISTORY.md). 기록된 초기 탐색 12/12·종료 24/24와 별도 ToolTip 종료 수정 범위다. 전체 경로의 무결함은 아니며 새 동일 조건 재현이 있을 때만 해당 경계를 재개한다. |
| G02/G06 키보드·탭 포커스 | 기존 로컬 범위 수용 완료 | [현재 상태](CURRENT_STATUS.md)의 시작 순회·메뉴 복귀·두 수준 탭 결과를 보존한다. 전체 음성/화면 수용은 아니다. |
| EP04/L03 점파일 유형 문구 | 정확한 로컬 점파일 유형 변경/기존 확장자 유형 유지·화면 수용 완료 | [한정 Windows 증거](L03_DOTFILE_TYPE_ACCEPTANCE_20261029.md): 소스 11/11, Release + 이전 Dark·변경 후 Dark/Light GUI PASS, 실제 PNG 3장. `.gitignore`·`.env`는 `파일`로 표시하고 `.env.local`·`.txt` 등록 유형 보존. 모든 아이콘/파일 유형/Explorer parity 수용은 아니다. |
| 오래된 소스 계약 실패 | 테스트 관련 파일 5개 수정 반영, 로컬 제품 소스 301/301·집중 계약 47/47 PASS | [커밋 8ebf3d8](https://github.com/tngkrwlsmd/flyExplorer/commit/8ebf3d8980864c19d935a1532faabb779d1586b9). 로컬 소스 증거다. 과거 중앙 실패·새 중앙 CI·빌드/GUI 상태를 소급 변경하지 않는다. |
| EP04/M24 .txt 아이콘 | 등록 아이콘 준비 상태의 Release·Light/Dark 화면 한정 수용 완료 | [정확한 소스·실행 파일·수용 증거](M24_TXT_ICON_READINESS_ACCEPTANCE_20261029.md): 등록 Image 요소와 유형 문구, 정상 종료·설정/소유 파일 보존·정리 수용. 모든 아이콘 문양/연결/부하의 신뢰성으로 확대하지 않는다. |
| PX02/PX15 | PX02 홈 복원·축소 시 파일 영역 보존과 화면 검토 — 한정 수용 완료 | [2026-10-29 실제 화면 기록](PX02_HOME_VISUAL_REVIEW_20261029.md): Light/Dark 넓은·작은 창, 홈 스크롤, Dark 북마크 포커스 및 정상 종료 수용. 11/11 집중 소스·증분 Release 성공. Light 제목 표시줄 대비는 아래 별도 캡션 수용 기록에서 해결했다. 채워진 활동·긴 홈 타일·다른 환경·전체 PX15 수용으로 확대하지 않는다. |
| PX13/G08 | PX13/G08 로컬 대량 폴더 응답성 — 한정 수용 완료 | [수신 대기 제거](PX13_PIPE_DRAIN_PERFORMANCE_20261029.md): 같은 8k 시나리오에서 supervisor 3.420→0.998초, 전체 앱 정렬 4.289→1.738초. 소스·네이티브·Release·진행 중 탐색·보존 수용. [이전 입력 응답성 3회](PX13_UI_RESPONSIVENESS_20261029.md)는 해당 이전 바이너리의 별도 기록으로 보존한다. 다른 정렬/제공자/픽셀/장기 분포는 별도 선정 범위이며, 같은 수신/입력 변형을 자동 반복하거나 20,000/25,000 제한을 늘리지 않는다. |
| PX17/PX15 | Light 캡션 대비와 PX17 명령 모음의 새 항목 선택 — 한정 수용 완료 | [집중 수용](CAPTION_PX17_ACCEPTANCE_20261029.md): Light/Dark 캡션 전후 화면, 기본 창 명령, 메뉴로 빈 .txt 생성·충돌·잘못된 이름·취소·활성 오른쪽 패널 확인. 기존 엔진 재사용. 전체 Shell New 템플릿·Windows 공유 구현/외부 전송은 별도 미채택 범위다. |
| PX15 | 작은 창 검색 패널과 파일 목록 공존 — 한정 수용 완료 | [한정 화면 수용](PX15_COMPACT_SEARCH_REVIEW_20261029.md): 1220×700/960×519, Light 전후·Dark 변경 후, 결과 스크롤·선택·폴더 이동 및 정상 종료 수용. 18/18 소스·Release·집중 GUI PASS. 다른 미검토 화면은 별도 선정하고 같은 검색 창 변형을 자동 반복하지 않는다. 긴 미리보기 본문의 별도 후속 수용은 아래 기록을 따른다. |
| PX15 | 작은 창 검색 가로 스크롤 접근 — 한정 수용 완료 | [한정 수용](PX15_HORIZONTAL_SEARCH_ACCEPTANCE_20261029.md): 같은 Release EXE로 Light/Dark 800×519 가로 100% 이동, 960×519 결과/양쪽 파일 목록, 정상 종료·원본 설정/파일 보존 및 실제 PNG 6장 검토. 최초 Dark 초기 탐색 단계 실패는 별도 증거로 유지하며 PX15 전체나 G01 완료로 확대하지 않는다. |
| F03/PX15 | F03 긴 미리보기의 문자 경계 — 한정 수용 완료 | [전후 수용 기록](F03_PREVIEW_PANE.md): 표시 상한에서 이모지의 절반이 남는 결함 수정, 소스 6/6·Release·집중 GUI·Light/Dark 넓은/작은 창 픽셀 수용. 기존 상한/지원 포맷/읽기 안전 경계 유지. 같은 문자 경계 변형을 자동 확대하지 않는다. |
| F03/PX15 | F03 창 축소 후 포커스된 미리보기 버튼 표시 — 한정 수용 완료 | [전후 수용](F03_PREVIEW_PANE.md): 1220×700→960×519에서 보이지 않던 포커스 버튼 복구. 소스 7/7·Release·Light/Dark 집중 GUI와 한정 픽셀 수용. 자동 읽기/포커스 이동 없음. 도움말 잔류는 이번 조건에서 미재현이며 기본 F03/G01 수용을 다시 열지 않는다. |

## 날짜별 과거 계획과 수용 이력

아래의 날짜·SHA·실패·당시 다음 단계는 보존된 이력이다.
현재 작업을 선정할 때는 위 현행 목록과 최신 실제 증거를 먼저 적용한다.

## 2026-10-23 — PX11/EP02 상태 소유 규칙 확정 (동작 변경 없음)

- PaneTab별 정렬과 v4 저장·v1~v3 상속은 이미 구현·검증됐으므로
  미구현 상태로 되돌리거나 같은 GUI 시험을 반복하지 않는다. G01
  간헐적 초기 탐색/종료 원인과도 별도 관리한다.
- 현행 혼합 소유 계약 유지: WindowTab의 좌·우 패널별 보기/표시 옵션/
  열 너비, PaneTab별 정렬, 경로+탭에 묶인 임시 그룹 캐시. F14의
  명시적 폴더별 보기 기억은 현재 세션 안에서만 적용한다.
- 탭별 보기/열 영속화 및 Explorer의 탭 분리는 이 결정으로
  구현되거나 수용되지 않는다. 현재 구현의 소스 계약만 보강하며
  네이티브/GUI/시각 시험은 실행하지 않는다. 제외 G03~G05·중단 G07 유지.

## 2026-10-22 — Windows 11 기능·사용성 정합성 재점검

**결론: 전체 동일 아님.** PX01~PX18의 출처, 상태 및 우선순위는
[WIN11_PARITY_REAUDIT_20261022.md](WIN11_PARITY_REAUDIT_20261022.md)를
따른다. 메뉴의 외부 Explorer 위임, 불완전한 Home/Quick access,
내부 ZIP/7z/TAR 처리 부재, Gallery/클라우드 상태, Share/Undo,
검색/세부 정보/미리보기 범위, 탭별 보기 상태 및 G01 간헐적 안정성의
차이를 **차이/부분 지원/소스상 후보/미해결**로 구분한다.

사용자 지시: A/B/C/D/E 가운데 E를 수정하면 E와 실제 영향을 받는
의존성만 확인한다. 문서 변경은 빌드하지 않고, 소스 범위/네이티브/
GUI는 변화분에 필요한 것만, 빌드는 가능한 경우 영향받는 프로젝트의
증분 컴파일만 한다. 중앙 Release/GUI 스코프는 광범위하므로 단일
기능 검증을 위해 기본 실행하지 않는다.

본 프로젝트는 **개인 용도**이므로 공개 릴리스, 서명, 공개 소스 제공,
공개 배포를 위한 권리자 검토를 개발 차단 조건이나 일정에 넣지 않는다.
그러나 실제로 포함된 기존 소스·의존성의 라이선스/저작권 고지는 보존한다.



- `74bd0f3376d34b934f059b093c014fa469447606`의
  [중앙 Windows `scope=gui` #39739943824](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39739943824)
  에서 policy·source·Release 빌드·독립 4개 GUI 및
  **`gui-all-Release`** 모두 PASS, 종료 0. 정확한 SHA의
  `central-ci/windows-gui=success`를 확인했다.
- 핵심 Shell만 검사한 [`gui-probe` #39738145818](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39738145818)
  은 별도의 진단 PASS이며 전체 GUI 수용으로 대체하지 않는다.
- 기존 [초기 탐색 실패 #39732505243](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39732505243)
  와 [보관 UIA 증거 #39733615566](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39733615566)
  는 소급 삭제하지 않는다. 앞선 실패는 실험적 다른 SHA였으며
  인수 제거와의 인과관계도 확인되지 않았다. 재현성·근본 원인은
  여전히 미확정이며, G01 과거 종료 잔류도 별도 OPEN 상태다.
- 새 `Startup` 실패 전용 분류 수집은 재발 시에만 활성화되고,
  정상 실행에서 새로운 실패 증거를 만들지는 않는다.
  [이슈 #68](https://github.com/tngkrwlsmd/flyExplorer/issues/68)에서
  다음 근거가 생길 때 요청/응답/UIA 단계를 식별한다.
  근거 없는 전체 CI 재시도나 타임아웃 확대를 금지한다.
  G03~G05 제외, G07 중단과 공개 배포·독립 시각 수용 미완료 유지.

## 2026-10-22 — G01 초기 탐색 실패 시 분류 증거 추가 (source PASS)

- `52efcd7b637c941e8f304eb45e0d8c47e91c9563`에서 **실패한 소유 GUI에서만**
  주소 경로 분류, 활성 패널, 제한된 Shell 상태 분류, `Nested`/`Secondary`
  소유 픽스처 항목 표시 여부 및 UIA ListItem 수를 `panes.json/Startup`
  으로 저장한다. 임의 사용자 상태 문구·외부 경로 원문은 새로 수집하지 않는다.
- [중앙 Windows source #39736441759](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39736441759):
  runner-health·policy·전체 source 계약 PASS, 종료 0.
  **새 Windows GUI 실행이나 G01 실제 재현/해결 PASS는 아니다.**
- 실패 GUI [#39732505243](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39732505243)
  및 로컬 보관 증거 [#39733615566](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39733615566)
  는 그대로 유지. [G01 추적 #68](https://github.com/tngkrwlsmd/flyExplorer/issues/68)에서
  다음 안전한 소유 실행 시 추가 증거를 대조한다. 네이티브 메모리 덤프 보존
  정책은 [control-plane #34](https://github.com/tngkrwlsmd/personal-control-plane/issues/34)
  에 분리. 근거 없이 네이티브 탐색 코드를 수정하거나 timeout을 높이지 않는다.

## 2026-10-22 — G01 실제 초기 Shell 탐색 미완료 증거 및 수용 기준선 복원

- `b0ccf510cba24261f97ac2c832a920fc9810bff4`의
  [중앙 CI #39732505243](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39732505243):
  정책·소스·Release 빌드 PASS, 독립 GUI 4개 PASS였지만
  통합 GUI `gui-all-Release`에서 첫 18초 왼쪽 소유 경로의
  초기 표시가 완성되지 않아 **FAIL**. 앱 자체는 종료 0.
- 테스트 소유 로컬 보관 증거 [#39733615566](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39733615566):
  주소 입력란은 표시되지만 비어 있고, 왼쪽 목록 UIA 하위 항목
  0개, 오른쪽 UIA 하위 항목 48개(파일 행 개수와 혼동 금지).
  기존 G01 종료 잔류 재발과 구분해야 한다. GitHub 실패 증거
  업로드는 저장 공간 할당량 문제였고 원래 GUI 실패 원인이 아니다.
- [G01 실측 이슈 #68](https://github.com/tngkrwlsmd/flyExplorer/issues/68)에서
  정확한 소유 폴더의 `QueuePath` → native helper/supervisor →
  `OnNativeResult` → 활성 패널 경로 표시 단계의 근거를 요구한다.
  충분한 재현·진단 없이 timeout 상향이나 추정 수정·전체 재빌드 반복 금지.
- 경고 C4100을 제거하려던 사용하지 않는 검색 인수 변경은
  원인이라고 판정하지 않은 채 `f6cb6404782951fc0732706af747275e1ac9acf5`
  에서 되돌렸다. 마지막 GUI PASS 제품 SHA `79b03945`와
  활성 앱·기반 엔진·패키징 소스가 바이트 동일하다.
  최신 소스/문서 SHA에 새 Release/GUI 통과를 주장하지 않는다.
- 종료 실패 시 native dump가 CI 정리로 사라질 수 있는 위험은
  [중앙 제어 이슈 #34](https://github.com/tngkrwlsmd/personal-control-plane/issues/34)
  에 분리해 검토한다. 개인정보를 포함할 수 있는 덤프를
  일반 CI 아티팩트로 공개/자동 업로드하지 않는다.
  G03~G05 제외 및 G07 중단 유지.

## 2026-10-22 — G01 소유 WinUI 종료 실패 진단 경로 보강 (실제 재발 미확인)

- `c31e9e7ff1a38dc363b90458fe2b83de7abea55a`에서 통합 GUI 테스트가
  소유 WinUI 프로세스의 종료 제한 시간을 초과하면 기존
  `owned_process_dump.py`로 정확한 소유 Popen의 bounded native
  stack/context 덤프를 먼저 기록한 뒤 소유 프로세스를 정리하도록 보강.
  일반 실행·제품 C++·세션 복원 알고리즘은 변경하지 않았다.
- 새 회귀 계약은 덤프 수집이 강제 종료보다 먼저 실행되는지 확인한다.
  [Windows 중앙 소스 CI #39730903166](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39730903166)
  는 runner-health·policy·source 계약 PASS, 종료 0.
  **이번 SHA의 새 Release/GUI/시각 수용은 아님.**
- G01 근본 원인은 여전히 미확정. 실제 잔류가 재발했을 때 소유 덤프와
  심볼 스택으로 원인 경계를 분석한다. 이유 없는 재실행이나 추측한
  종료·복원 제품 수정은 보류한다. G03~G05 사용자 제외, G07 중단 유지.

## 2026-10-22 — P1 비활성 F08 자체 ZIP 소스·테스트 정리

- EP05의 실측 수용 기준은 제품 정확한 SHA `1a5aece2df3fe9a6b548a511e949a62469d107d1` 및 중앙 Windows
  #39720631293 / 증거 확인 #39721385267에서 그대로 유지한다.
- 더는 활성 앱 빌드에 포함되지 않는 `src/base/zip_*` 11개,
  `src/base/third_party/miniz_3_1_2/` 9개 및 ZIP 전용 소스
  계약 9개를 소스 트리에서 정리했다. 이전 실험·라이선스 출처는 Git 이력과
  개발 기록에 보존된다. Windows 탐색기 위임·기존 M22 파일 전송 및
  `packaging/source_bundle.py` 기반 배포 소스 ZIP은 유지한다.
- Explorer 위임의 기존 존재 의존 검사를 ZIP 코드 비노출·비컴파일·비존재
  회귀 보호로 교체하고 기본 file-operations 소스 계약 목록에 연결했다.
- **P1 소스 정리 Windows 수용 완료:** 정확한
  `79b039453de5e56677e3f57f170ffc8817e1890f`의
  [중앙 CI #39728188652](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39728188652)
  에서 정책·전체 소스 계약·Release 빌드·기능 GUI(`gui-all-Release`
  포함) 모두 PASS, 종료 0. `central-ci/windows-gui=success` 확인.
  G01의 예전 간헐 종료 원인은 이 정상 실행만으로 해결되지 않는다.
- 독립 픽셀/시각 확인과 공개 배포·서명·설치 수명주기·정확한
  패키지/출처 SHA 생성은 **별도 미완료**다. 과거 릴리스의
  메타데이터와 기존 증거를 소급 변경하지 않는다.
- 아래 이전 F08 '소스 보존/삭제 보류' 문구는 작성 시점의 역사적 기록이며
  이 절의 정리 완료 상태를 뒤집지 않는다. G01 근본 원인 미확정,
  G03~G05 사용자 제외, G07 중단은 계속 유지한다.

## 2026-10-22 — EP05 Windows 탐색기 위임 P0 수용

- 제품 정확한 SHA `1a5aece2df3fe9a6b548a511e949a62469d107d1`의
  [Windows GUI #39720631293](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39720631293)
  에서 정책·소스·Release·통합 GUI PASS.
  [아카이브 검사 #39721385267](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39721385267)
  는 **선택 파일 → native Explorer** 및 **현재 폴더 → native Explorer**
  두 실제 창의 성공·읽기 전용·앱 정상 종료·기존 설정 불변을 확인.
- P0 EP05 Windows 탐색기 위임은 이 VM/SHA 범위에서 **완료**.
  P1 ZIP 잔여 코드/테스트/라이선스/빌드 입력 정리는
  별도 영향 검토 후 진행. G01 간헐 종료 위험 미해결.
  G03-G05 사용자 제외, G07 중단을 재개하지 않는다.

## 2026-10-22 — 최신 수용 및 남은 P0/P1 (정확한 SHA)

- `e5c6cbd01f8e0f3a87679349a2956886a01f3405`의 [Windows 중앙 GUI #39699010377](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39699010377):
  정책·소스·Release 빌드·기존 통합 GUI PASS. 실제 M22
  복사·이동·충돌 Cancel/KeepBoth·휴지통 취소, 세션, 0 종료
  및 사용자 기존 설정 SHA256 불변·소유 픽스처 정리를 확인.
- P0: 앱의 선택 항목/현재 폴더를 별도의 Windows 기본 탐색기로
  보내는 신규 UI 명령은 소스 계약만 수용됐으므로 별도 실측 필요.
- P1: G01 과거 간헐 종료의 원인 미확정, 단발성 startup 주소
  미표시 이력 보존. 복구 기능 변경은 새로운 재현·스택 전까지 금지.
- P1: 구형 native ZIP 엔진/코덱/라이선스/테스트의 최종 제거는
  Windows 위임이 안전하게 수용되고 삭제의 빌드·배포 영향까지
  검토한 다음 시행. G03~G05 제외 및 G07 중단 유지.
- **인증 범위는 정확한 `e5c6cbd01f8e0f3a87679349a2956886a01f3405`의 런타임과 기록된 환경.**
  뒤따르는 문서-only 커밋에 별도 빌드 PASS를 주장하지 않는다.

## 완료·보존할 기준선

- 제품은 `app/winui`의 C++/WinRT WinUI 3 파일 관리자다. Window Tab 아래에
  좌우 독립 패널과 패널별 폴더 탭(PaneTab)을 두는 구조를 유지한다.
- V8-A~E 컨트롤러 분리와 후속 세부 컨트롤러 경계는 구현되어 있다.
- F01 표시 옵션, F02 상세 정보, F03 제한된 미리보기, F04 로컬 폴더 트리,
  F05 네 가지 그룹화, F06 주소·탭 제스처는 **각 기록된 범위에서** 구현·검증되었다.
  F04의 현재 로컬 고정 드라이브 범위와 F03의 제한된 안전한 미리보기는 의도된
  제약이며, Windows Explorer와 기능이 다르다는 이유만으로 결함으로 재분류하지 않는다.
- 2026-10-19 R1 정렬 메뉴의 8개 현재 모드 체크 표시가 `7ac35a06`의
  `main`에 반영됐다. 같은 소스 변경의 제한적 96 DPI Light/Dark 실제 GUI/픽셀
  수용 기록은 `CURRENT_STATUS.md` 및 `UI_UX_AUDIT.md`에 있다.
  중앙 `desktop-a` [39188826255](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39188826255)는
  정확한 `7ac35a06`에 대한 **source** PASS일 뿐, 새로운 full GUI/Debug/
  고배율/배포 수용을 뜻하지 않는다. R1을 미완료 기능으로 다시 열지 않는다.
- 기존 96 DPI GUI·테마, 제한된 필터 고대비, 실제 두벌식 필터 저장 PASS는 해당
  소스·조건에 한해 보존한다. 과거 FAILED/환경 차단 기록도 덮어쓰지 않는다.

## 과거 G01~G08 상태표와 수용 이력

현재 우선순위는 문서 상단의 2026-10-29 현행 목록을 따른다.
아래 표의 P0/P1/P2는 **작성 당시의 검토·진행 우선순위**다. 미검증을 확인된 제품 결함으로
간주하지 않는다. 구현은 별도 작업 지시와 정해진 시험 범위가 있을 때만 수행한다.

| ID | 우선순위 / 상태 | 목표와 확인된 근거 | 다음 작업 및 완료 조건 |
| --- | --- | --- | --- |
| G01 | 집중 범위 완료 / **최신 SHA 초기 탐색 12/12·종료 24/24 PASS, 잔여 위험 재발 모니터링** | [제품 커밋 `5c5298a3`](https://github.com/tngkrwlsmd/flyExplorer/commit/5c5298a3e126542b0118c5a670ac982cd5ed1718)에서 PaneTab별 정렬 상태와 v4 세션·v1~v3 읽기 호환 코드를 구현했다. 일치하는 7개 Blob의 소스 계약·Windows Release 빌드 [#39230031402](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39230031402) PASS. | 현재 환경의 핵심 탭·v4 복원 동작은 관찰됐다. 이전 종료 잔류는 후속 두 조건에서 미재현이며 원인 미확정이다. 재발 시 네이티브 스택을 확보한다. 2026-10-21 소유 덤프 수집기를 추가해 합성 helper 4개 스레드의 stack/context 수집과 생존·정리를 확인했다. shortcut GUI 종료 타임아웃 훅은 연결했으나 당시 실제 WinUI 재발·심볼 스택 분석은 남아 있었다. 2026-10-21 EXE 78fb331f...에서 실제 v1/v2/v3 복원→v4 저장·탭 정렬 상속·정상 종료·원본 불변을 확인했다. 전체 시각 수용은 별도 미검증으로 유지한다. 2026-10-27 수정 `2db07859`의 동일 Release 실행 파일로 [중앙 Windows #40457595096](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40457595096)에서 디버거 연결 12회와 미연결 12회 모두 종료 `0x0`, `Window.Closed`/앱 소멸자 확인, `0xC000027B` 미재현. **알려진 종료 재현 시나리오의 집중 회귀를 수용**하며 불규칙한 재발은 별도 모니터링한다. 초기 Shell 탐색은 동일 제품 SHA로 [전용 통합 시작 검사 #40458676121](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40458676121)에서 Release 및 통합 시작 GUI가 PASS였다. 역사적인 간헐 원인은 미확정이고 단일 집중 검사가 모든 상황의 해결을 증명하지는 않으므로 통합 GUI 전체 수용과 구분한다.  2026-10-27 변경 `f95dd90e`에서 과거 왼쪽 탐색 실패가 `0x8007006D` 격리 Shell 도우미 응답 파이프 종료였음을 정확한 보관 증거로 확인하고, 기존 두 번의 시도 안에서 해당 오류만 1회 재시도하도록 개선했다. [정확한 Release 초기 탐색 #40468902823](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40468902823) 12/12 PASS, [같은 소스 종료 #40469587059](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40469587059) 디버거 연결 12/12·미연결 12/12 총 24/24 PASS, 변경 소스 계약 [#40468876067](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40468876067) 5/5 PASS. [집중 이슈 #68](https://github.com/tngkrwlsmd/flyExplorer/issues/68) 완료로 닫았다. 다만 도우미 원천 종료 이유와 완전한 제품 GUI/시각 수용까지 증명한 것은 아니므로 이 범위를 넘어 PASS로 확대하지 않고 재발 시 재개한다. G03~G05 재개 금지. |
| G02 | 완료 / **현재 로컬 범위의 시작 키보드 순회·메뉴 복귀 GUI PASS** | F6 포커스 결과의 참/거짓을 구분하는 변경(`1c768b3`)과 소스 계약(`05266a4`)을 정확한 `11915f42`에서 Windows 실행 [#39239758606](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39239758606)으로 검사했다. 단축키 계약 및 Release 빌드 종료 코드 0. | 2026-10-21 main `44d770ee`, 기존 EXE `78fb331f...`의 새 소유 실행에서 시작부터 Tab 39회 순환, Shift+Tab·F6·주소/검색·메뉴 방향키·Escape 복귀·Enter 재열기, exit 0·원본 불변을 확인했다. 실제 포커스 표시 및 UIA 메뉴 이름/순서를 수용하며 전체 시각/음성 수용으로 확대하지 않는다. 상세는 CURRENT_STATUS.md 최신 G02 절. |
| G06 | 완료 / **현재 로컬 범위의 탭 이름·명령 대상 및 네 영역 포커스 회귀 GUI PASS** | 최상위 작업 공간 탭 이름(`c290ff6`), 좌우 PaneTab 항목 이름(`1a024da`), 활성 패널에 따른 새/닫기 버튼 이름(`d19c359`) 및 계약 테스트(`de2c687`, `e34b95b`, `ea2d08b`)를 반영했다. 정확한 `11915f42`의 Windows 탭 계약 및 Release 빌드 [#39239758606](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39239758606) PASS. | 2026-10-21 제품 blob `f5ae9266...`의 두 작업 공간×좌우×두 탭 방향키+Enter 왕복에서 포커스 유지·A 복귀·exit 0·원본 불변을 확인했다. Dark 전후 검토는 해당 회귀만 수용하며 전체 시각 검증으로 확대하지 않는다. 상세는 CURRENT_STATUS.md 최신 절. |
| G07 | 사용자 중단 / **자동 재개하지 않음** | 필터의 한국어 두벌식 `한글` 저장은 수용됐지만 주소, 빠른 검색, 이름 변경에서 조합 중 Enter/Esc·글자 보존은 완전히 검증되지 않았다. | 2026-10-21 사용자가 해당 시험을 중단했다. 새 지시 없이 다시 진행하거나 수용된 필터 시험을 반복하지 않는다. 새로운 G07 PASS는 없다. |
| G08 | P1 / **8,000개 native helper 계측 완료, 전체 앱 성능은 별도** | 20,000개 완전 모델과 로컬 색인 25,000개 상한, 파일 시각 정보의 개별 제한은 구현 한계다. 상한 자체는 해당 규모의 실제 성능 수용을 뜻하지 않는다. | 2026-10-21 로컬 Release helper의 200개 사전 시험과 8,000개/8페이지 계측을 완료했다(첫 페이지 169.320 ms, 전체 페이지 합계 1,458.497 ms). 항목/설정 보존과 정리 PASS. 재현 도구와 범위는 CURRENT_STATUS.md 최신 G08 절. GUI·정렬·색인·20,000/25,000개 성능 수용으로 확대하지 않으며, 추가로 요청된 성능 과제만 좁혀 평가한다. G05의 USB·SMB·UNC·매핑 드라이브 시험이나 타사 Shell 제공자 호환성 시험으로 확대하지 않는다. 안전 상한을 증거 없이 높이지 않는다. |

## 2026-10-21 G01 구형 세션 호환 범위 확인

현행 v4 저장기에 남아 있던 v3 검증 기대값을 ebe26cf9에서 수정했다. 실제 네이티브
41개와 관련 소스 15개 통과 후, 새 격리 v1/v2/v3의 기본 실행 복원·v4 명시 저장을
실제 GUI로 확인했다. 세 실행 모두 종료 0이며 저장 경로·선택·정렬 상속과 해당 표시/
Back 히스토리가 보존됐다. 이 범위는 완료 증거로 보존한다. 간헐 종료 위험은 별개로
유지하고 실제 재발 시 스택을 확보하며 G01 최종 완료로 확대하지 않는다.

## 2026-10-21 G02 남은 로컬 시작/메뉴 게이트 완료

기존 검증 바이너리로 새 격리 실행의 시작 Tab 순환·역순 이동·메뉴 복귀와 정상 종료를
확인했다. G02와 G06은 각각 기록된 로컬 범위의 완료 기준선으로 보존하고 같은 검증을
이유 없이 반복하지 않는다. G01 간헐 종료 위험은 별개로 남으며 실제 재발 시 스택을
확보한다. 새 기능·실험을 이 수용 문서 갱신에 섞지 않는다.

## 2026-10-20 G01 후속 관찰

로컬 `4bdde290` Release에서 탭 추가·전환·닫기, 좌우/WindowTab 정렬 분리,
v4 저장·재시작 후 두 탭의 정렬 복원을 실제 GUI로 확인했다. 다만 복원 실행은
창 종료 후 프로세스가 남아 강제 정리 exit -1이었다. 정상 종료 조건 때문에 최종
GUI 수용은 보류한다. 다음에는 종료의 OS/앱 생명주기 경계만 좁히고 확인된 정렬을
다시 구현하거나 전체 GUI를 반복하지 않는다. 상세 증거는 CURRENT_STATUS.md와
UI_UX_AUDIT.md의 최신 G01 절을 따른다. 구버전 세션 실측과 전체 시각 수용은 별도다.

**2026-10-20 종료 후속:** 같은 바이너리·소유 v4 세션으로 UIA 텍스트 확인 및
화면 캡처·탭 전환 조건을 구분한 두 실행은 모두 exit 0, 원본 설정 불변이었다.
앞선 종료 잔류는 미재현이며 원인은 미확정이다. 간헐적 위험과 G01 최종 수용 보류를
유지하고, 실제 재발 시 네이티브 스택을 확보한다. 동일 실행 반복이나 추측한 수정은
하지 않는다. 다음 별도 기능 과제는 G02/G06 키보드·UIA 점검이다.

**2026-10-20 G02/G06 후속:** main `db10ef42`의 동일 기존 바이너리로 소유 실행 1회,
exit 0 및 사용자 설정·파일 불변. 두 작업 공간×좌우×두 폴더 탭 이름과 추가 명령,
B의 좌우 닫기 범위, F6·목록 Tab 왕복·주소/검색·메뉴 복귀·A 왼쪽 폴더 탭
방향키+Enter를 확인했다. 남은 범위는 초기부터 연속 순회와 네 영역 전체의
키보드 포커스다. 도구 focused_element 불일치 때문에 그 값만으로 판정하지 않는다.
전체 G02/G06 및 전체 시각 수용으로 확대하지 않는다. 상세는 CURRENT_STATUS.md.

## 2026-10-21 G06 포커스 회귀 수용

기준 바이너리에서 Enter 선택 후 탭 재생성으로 이름 정렬 버튼에 포커스가 이탈하는
문제를 재현·수정했다. 수정본의 네 영역 왕복, 실제 전후 화면, 정상 종료·원본 불변을
확인했다. G02 전체 시작 순회는 이전 수정본 실행이 중단되어 정상 종료 증거가 없으므로
별도로 남긴다. G01 종료 위험과 G03~G05 사용자 제외 조건은 유지한다.

## G01 구현 후 보류 조건 (2026-10-19)

- 이전 설계·구현 차이는 `5c5298a3`에서 **코드 수준으로 수정**했다.
  `src/base/ui_session.cpp`의 v4 저장과 v1~v3 읽기, 워크스페이스의
  폴더 탭 정렬 스냅샷을 일치시켰다.
- 소스 계약 및 정확한 소스의 Windows Release 빌드는
  [39230031402](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39230031402)
  PASS. 실제 GUI/픽셀·세션 재시작은 실행 승인 차단 때문에 미수용이다.
  승인 우회를 시도하지 않는다. 검증 전 G01 최종 완료 판정 금지.

## L08 과거 검증 결과 (2026-10-19 이후 이력)

현재 좌·우 네이티브 커서와 열 드래그는 상단 PX10/L08 범위에서 수용됐다.
아래 OPEN/다음 게이트 문구는 과거 입력 경로와 실패 환경의 기록이다.
독립 포인터 픽셀 수용과 당시 실패를 보존하되 완료된 실제 커서 검사를 다시 열지 않는다.


**2026-10-27 다음 단계 — 소스 전용 이벤트/커서 판별 계약 10/10 PASS, 실제 커서 시각 수용은 OPEN:**

- `DetailColumnHandle.cpp`에 존재하는 테스트 전용 `PointerEntered/PointerExited/ProtectedCursor` UIA 상태를 이용해, 단순히 마지막 `HelpText`만 읽던 테스트를 보강했다. `tests/winui/l08_pointer_oracle.py`는 길이 제한이 있는 고정 형식만 허용하고, 포인터 이동 **전·후**의 진입 횟수를 비교한다. `test_owned_column_resize_gui.py`는 각 hover 경과 시점마다 입력 이벤트 분류를 기록하되 UIA 임의 원문을 출력하지 않는다.
- 독립적인 native `GetCursorInfo` 결과가 `arrow`라면 `새 WinUI PointerEntered 발생`과 `증가 미관찰`을 구분하고, `ProtectedCursor`가 설정되지 않았거나 UIA 상태 조회가 실패한 경우도 별도로 판정한다. 정상 드래그 구현과 기존 엄격한 `sizewe` 커서 조건은 바꾸지 않았다.
- 정확한 [소스 `99f605f7`](https://github.com/tngkrwlsmd/flyExplorer/commit/99f605f7f45f9be133333784eb501a05c6ff9264)에서 [Windows 소스 전용 #40483128720](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/40483128720) 신규 판별 계약 **4/4**, 관련 PX10 기존 소스 계약 **6/6**, 합계 **10/10 PASS**, 임시 소유 작업공간 정리 완료. **제품 빌드, GUI 마우스 입력, 화면 픽셀·커서 시각 검증은 이번 변경에서 실행하지 않았다.** 다음 승인된 좁은 WinUI 실행에서 동일 바이너리·입력 경로의 증거를 수집하기 전까지 L08 **OPEN**. G03–G05 제외 및 G07 중단 유지.


**2026-10-23 L08 다음 게이트 — 실제 WinUI 투영 소형 검사 스크립트 준비, 실행 미완료:**

- [최근 실패 #39967597593](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39967597593)에서는 SDK WinRT `base.h`와 생성된 XAML 헤더의 버전 불일치(`C2338`), `Microsoft.UI.h` 생성 누락(`C1083`)이 확인됐다. 패키지 손상이 아닌 **생성·컴파일 범위** 문제로 분류한다.
- 새 `tools/winui/l08_winui_projection_preflight.ps1`는 생성기와 NuGet SHA-256 고정, Windows 플랫폼 투영 선행 생성, `Microsoft.UI.winmd` 포함 WinUI 투영, 소형 `/Zs` 및 컴파일 오류 원문 출력, 소유 scratch 제거를 수행하도록 작성됐다. **Windows 실행·PowerShell 구문 검사·API 컴파일 모두 아직 미검증**. 실제 `ProtectedCursor` 멤버와 사용자 지정 Grid C++/WinRT 투영은 포함하지 않는다.
- 중앙 요청 슬롯의 이전 실패 작업이 남아 있고 변경 시도가 안전 검사에 차단돼 이번에는 새 Windows 작업을 만들지 않았다. 안전한 승인 경로로 슬롯을 비운 뒤 **전용 사전 검사만 한 번** 실행하고, 이 검사로 입증된 API 경계만 제품 후보 계측에 적용한다. 기존 PX10 GUI 기능 PASS, G01 OPEN, G03~G05 제외, G07 중단 유지.

**2026-10-23 사전 검사 선행 작업 완료 — WinRT 코어 컴파일 및 오류 원문 수집:**

- 새 `tools/winui/l08_cppwinrt_core_preflight.ps1`는 사용자 영역과 앱 파일을 건드리지 않고, Windows SDK 헤더 기반 MSVC `/Zs` 단일 번역 단위를 검사한다. 정확한 [소스 `88ef7641`](https://github.com/tngkrwlsmd/flyExplorer/commit/88ef76418f5d3049f13f7bdc64352c55a915604c) [중앙 Windows #39960766793](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39960766793) **파서 PASS, C++/WinRT 최소 컴파일 PASS, 의도적 `C1189` 오류 원문 확인 PASS, 자체 scratch·checkout 제거 PASS**. 이는 기존 앱 기능 또는 WinUI API 검증이 아니라 컴파일 사전 검사·로그 보존 절차의 수용이다.
- VM에서 검증한 Windows SDK `10.0.26100.0`과 MSVC는 사용 가능하지만, 확인한 캐시에는 프로젝트 고정 `Microsoft.WindowsAppSDK 2.5.1`이 없었다. **다음 작업은 WinUI 투영 및 `DetailColumnHandle`용 실제 API 구문을 소형 컴파일로 검증하는 것**이다. 소유 임시 경로에서 필요한 SDK만 준비하고 컴파일 오류 원문을 먼저 출력한 후 정리하며, 준비되지 않았다면 전체 WinUI GUI 빌드를 재시도하지 않는다.
- 커서의 실제 렌더링 문제는 미해결; PX10 기존 기능 PASS를 유지하고 G01 OPEN/G03~G05 제외/G07 중단을 유지한다.

**2026-10-23 이후 처리 기록 — 이벤트 계측 빌드 실패 후 원상복구:**

- `Loaded`/`PointerEntered`/`PointerExited`/`ProtectedCursor` 상태를 UIA에 노출하는 **테스트 전용 C++ 계측**을 시도했으나 정확한 Windows 집중 빌드가 [#39956401276](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39956401276), [#39957070274](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39957070274), [#39957644663](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39957644663)에서 모두 **Release 컴파일 단계에 FAIL**했다. **진단 GUI는 한 번도 실행되지 않았다.** 초기 두 실패는 진단 문자열 변환·C++/WinRT 구현 타입의 잘못된 투영 호출이며, 세 번째는 보관 로그/작업 공간에서 정확한 오류를 복구할 수 없었다.
- 불확실한 진단 C++ 변경과 의존 GUI/소스 계약 4개 파일을 기존 성공 스냅샷 `ae19755b`와 **동일한 blob**으로 되돌렸다(`7e086b4b`). 새 빌드 없이 파일 동일성만 검증했다. 마지막 유효 실제 커서 검증은 여전히 [#39954174882](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39954174882): 3열 정상 드래그 + 600ms까지 화살표(기능 PASS, 커서 미해결).
- 다음 진행 전에 **WinRT 사용자 정의 Grid의 컴파일 가능한 투영/진단 API**를 최소 단위로 검증하고, 빌드 실패 시 원본 컴파일 오류가 보존되는 수집 경로부터 확보한다. 재빌드/전체 GUI 반복이나 근거 없는 사용자용 커서 덮어쓰기 금지.

**2026-10-23 L08 추가 원인 분류 — 시간차에도 자동화 커서 arrow, 개선 보류:**

- 기존 GUI PASS를 재검증하는 대신, `ProtectedCursor(SizeWestEast)`가 이미 설정된 실제 `DetailColumnHandle`의 **입력 전달/커서 갱신 경계**를 대상으로 진단을 좁혔다. 기준 성공 GUI 보관 로그 [조회 #39953465234](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39953465234)에서는 세 열 모두 정확한 UIA 조절 핸들 hit와 정상 경계 이동에도 native `GetCursorInfo`가 arrow였다.
- 시간차를 추가한 정확한 `e5550518` [Windows 전용 GUI #39954174882](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39954174882) **Release 및 기능 GUI PASS**. [실제 성공 GUI 로그 조회 #39955105078](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39955105078)에서 3개 열 × 70/250/600ms = **9개 모두 조절 thumb hit + arrow**. 단순한 즉시 읽기 타이밍 문제는 배제 범위가 넓어졌으나, 실제 인간 마우스 입력과 자동화 메시지 차이 등은 아직 규명되지 않았다.
- 다음 유효 단계는 **동일 바이너리에서 WinUI `PointerEntered`와 `ProtectedCursor` 실제 적용 여부를 확인하는 좁은 진단**이다. 이미 동작하는 물리적 열 크기 조절을 바꾸거나 임의 `WM_SETCURSOR`/전역 커서 덮어쓰기를 추가하지 않는다. 독립적인 커서 렌더링·시각 수용은 **OPEN**; 앞선 사용자 직접 정상 관찰은 별도로 보존. G03~G05 제외, G07 중단 유지.

**2026-10-23 PX10/L08 최신 갱신 — 실제 열 조절 GUI 범위 PASS, 커서 시각 범위 OPEN:**

- 정확한 [`98e9b283`](https://github.com/tngkrwlsmd/flyExplorer/commit/98e9b283998aa90c134ceacb1ec19be573841934) Windows [중앙 집중 GUI #39951081963](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39951081963)에서 Release 빌드 **PASS**, 소유 GUI 열 조절 **종료 0 / 29.3초 / PASS**. 이름·유형·크기 세 경계 실제 이동, 빠른 드래그의 release-tail, 두 번째 WindowTab 생성 후 기존 탭 복귀 시 경계 좌표 보존, 정상 WinUI 종료 0, 기존 설정 불변과 소유 fixture 정리를 검사했다. 제품 C++ 기능은 다시 수정하지 않았다.
- 기존 PX10 드래그 소유자 보호의 소스 계약 [#39890706779](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39890706779) 3/3 PASS와 이번 GUI 사전 계약 [#39950085238](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39950085238) 3/3 PASS를 구분해 보존한다. GUI 성공은 **왼쪽 패널·활성 탭의 일반 드래그와 탭 왕복만** 입증한다. 드래그 도중 실제 탭/패널을 바꾸는 늦은 이벤트, 오른쪽 패널 전 열, 마우스 capture-loss는 별도 미검증이다.
- 남은 **L08 커서/hit 시각 수용**은 과거 자동화 커서 화살표 관찰과 사용자 직접 조절 커서 관찰의 차이를 재현 가능한 동일 바이너리·입력 경로에서 확인하는 일이다. 이번 GUI는 열 너비의 물리적 변화를 판정했지만 커서 종류는 진단용 출력만 남겼다. 앱 창 스크린샷의 원본 픽셀 수동 비교도 수행하지 않았으므로 **L08 전체 시각 PASS로 표기하지 않는다**. 이전 2026-10-19/20 실패·사용자 관찰은 아래 이력으로 유지한다.
- 이 범위가 닫힌 뒤에도 G01은 OPEN이며 G03~G05 제외와 G07 중단은 유지한다. 불필요한 전체 GUI/배포·과거 성공 검사 반복 금지.


**2026-10-20 사용자 실측 추가:** 직접 열 경계에 마우스를 올리면 조절 커서가
정상 표시된다는 사용자 보고가 있다. 정확한 바이너리/열/패널 범위는 미기록이므로
전체 자동 GUI PASS를 뜻하지 않는다. 아래 실패는 기록된 자동 입력 조건의 결과다.
제품 커서가 항상 실패한다고 일반화하거나 추가 제품 수정의 근거로 삼지 않는다.
커서 변경을 보류하고 입력/이벤트/환경 차이를 먼저 분류한다. 그동안 제품 작업의
다음 우선순위는 이미 구현된 G01, G02/G06의 GUI 수용 마무리다.

- **구현은 최신 main에 존재하지만 커서 수용은 미완료.** 정확한
  `099cfb71` Windows Release 빌드는 [39221721375](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39221721375)
  PASS였다. 실제 마우스 진단에서 세 열의 너비 조절은 관찰했지만, 기본
  arrow 커서가 표시되어야 할 resize 커서를 대체하고 있음을
  [39223454976](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39223454976)
  에서 확인했다.
- 최소 포인터 이벤트 수정 후보는 격리된 빌드에는 성공했으나
  [39224659050](https://github.com/tngkrwlsmd/personal-control-plane/actions/runs/39224659050)
  의 **엄격한 커서 GUI 검사에 FAIL**했다. `main`에는 반영하지 않았다.
  종전 성공처럼 보이던 실행의 worker exit-code 오판도 바로잡아야 한다.
- 후속 코드는 WinUI가 실제로 수신하는 hover 이벤트 또는 공용 Windows
  입력 메시지 경계를 먼저 좁힌 뒤 최소 변경·사전/사후 검증을 수행한다.
  검증된 드래그 로직을 무작정 다시 설계하지 않는다. 이 과제의 해결 전
  L08을 PASS로 표시하지 않는다.
- L08 관련 미검증은 사용자가 제외한 G03/G04/G05를 되살리는 근거가 아니다.

## 사용자 요청으로 제외된 항목 — 이력 보존용, 작업 대상 아님

2026-10-19 요청에 따라 다음 항목은 **활성 우선순위·개발 목표·검증 계획에서 제외**했다.
미검증은 PASS로 바꾸지 않으며, 기존 테스트 기록이나 제품의 의도적인 지원 경계를
없애는 것도 아니다. 코딩 에이전트는 이 항목들을 별도 일정이나 릴리스 승인
조건으로 다시 등록하거나, 다른 목표의 하위 작업으로 실행하지 않는다.
사용자가 해당 항목을 새로 명시해 요청한 경우에만 범위를 재검토한다.

| 기존 ID | 사용자 지정 처리 | 보존할 기존 증거의 의미 |
| --- | --- | --- |
| G03 | **제외 / DO NOT RUN:** 실제 Windows 125%·150%·200% DPI 시험 | 실제 배율 검증 미실시. 기존 96 DPI 결과를 고배율 성공으로 해석하지 않는다. |
| G04 | **제외 / DO NOT RUN:** F04/F05 실제 고대비 화면 및 Narrator 음성 시험 | 일부 기존 고대비 기록만 유효. F04/F05 전 범위·실제 Narrator 발화는 미검증이다. |
| G05 | **제외 / DO NOT RUN:** 실제 USB·이동식 저장장치, SMB·UNC·매핑 드라이브 파일 작업 시험 | 장치/네트워크 파일 작업 실환경은 미검증이다. 기존 로컬/범위 제한 동작은 그대로 보존한다. |

## 개인용 설치/제거 (공개 출시 게이트 없음)

개인 PC에서 사용할 설치/제거 기능은 유지한다. 소유 설치 경로 및 프로필의
안전한 설치·수리·롤백·완전 제거는 요청된 기능을 변경할 때만 국소 검증한다.
공개 릴리스, 서명, 공개 배포, 태그 발행, 공개 소스 제공이나 공개 배포용
권리 검토는 **현재 개발 목표/차단 조건에서 제외**한다.
기존 소스와 사용 중인 의존성의 고지는 유지한다.

## 2026-10-22 P1 — 파일 전송 중단 결과 방어 (코드 반영, 미검증)

네이티브/격리 Shell 작업이 `aborted=true`인데 오류 값은
`ERROR_SUCCESS`인 모순된 보고를 전달해도, 완료 판정이나
성공 메시지를 표시하지 않도록 `acceptTransfer`를 보강했다.
이미 처리됐을 수 있는 항목의 새로고침과 실패 안내는 유지한다.
**소스 검사를 추가했으나 실행하지 않았으며**, 실제 네이티브
취소/부분 완료 동작·Windows 빌드·GUI·시각 검증은 미수행.
G01과 사용자 제외/중단된 검증 항목은 변경하지 않는다.

## 2026-10-22 P1 — 외부 Shell 메뉴 비동기 결과 상태 보호 (코드 반영, 미검증)

기존 Windows 클래식 확장 메뉴의 분리 실행 결과가 다른
WindowTab/PaneTab의 상태를 덮을 수 있는 소스 경로를 확인했다.
원래 작업 공간, 활성 패널, 폴더 탭, route, 파일시스템 경로를
완료 메시지 표시 전 재확인하며, 종료 중이나 다른 파일 작업
진행 중에는 오래된 메시지를 표시하지 않도록 변경했다.
Shell 실제 명령과 기존 파일 전송·복구 정책은 변경하지 않았다.
**소스 계약만 갱신했고 빌드·테스트·GUI·시각은 미검증.**
G01 간헐 종료는 재현·스택 근거가 없으므로 별도 미완료다.

## 2026-10-21 EP05/F08 Windows Shell 기본 기능 위임 — 코드 반영, 미검증

Windows 탐색기가 이미 제공하는 압축·해제·기타 시스템
컨텍스트 명령은 공식 Shell API를 통한 별도 Explorer 창에서
사용하도록 일반 메뉴를 전환했다. 우클릭 선택
`Windows 탐색기에서 선택 열기`는 1~128개 동일 부모
파일시스템 항목을 `SHOpenFolderAndSelectItems`로 전달한다.
기존 F08 ZIP 메뉴는 비노출이며 엔진 소스는 이전 수용
증거가 없는 상태에서 즉시 삭제하지 않고 보존한다.
Windows 버전별 실제 압축 지원은 Windows/Explorer에 의존한다.
**빌드·테스트·GUI·시각 검증 미실행 / NOT TESTED.**
Windows 기본 메뉴를 flyExplorer에 완전히 내장했다는 주장은
아니다. 고유 듀얼 패널 명령/탭/검색/상태는 유지한다.

## 2026-10-22 EP05/F08 Windows 기본 폴더 기능 위임 — 코드 반영, 미검증

선택된 항목을 Explorer에 표시하는 기존 위임에 더해,
파일 목록 빈 배경 메뉴에서 현재 실제 폴더를
`ShellExecuteExW(explore)`로 열 수 있도록 코드를 연결했다.
새 폴더, ZIP, 공유 및 기타 기본 기능은 사용자가 열린
Windows Explorer에서 실행한다. 자체 ZIP 작업은 메뉴
비노출 유지하며 새로운 ZIP 기능을 중복 개발하지 않는다.
가상 Shell 폴더 배경은 지원하지 않고 Windows 버전별
결과·GUI 동작은 미검증이다.
**빌드·테스트·GUI·시각 검증 미실행 / NOT TESTED.**

## 2026-10-22 P0/P1 — 숨겨진 ZIP 검사 화면 정리 (코드 반영, 미검증)

Windows 기본 탐색기 위임으로 F08 메뉴를 비노출한 뒤 접근 경로가 없는
ZIP 검사 패널, 검사 전용 UI 작업자, 상태 플래그, 불필요한 다른 패널의
닫기 코드를 제거했다. 미리 작성된 검사 파서와 ZIP 엔진, 안전 제한 및
소스 검사 근거는 복구 가능하도록 보존했다. 남은 자체 ZIP 실행기는
메뉴에서 호출되지 않으며, Windows 위임이 실제 수용되기 전에는
이를 일괄 삭제하거나 배포 의존성을 정리하지 않는다.
**소스 변경 및 계약 갱신만 수행했으며 빌드·테스트·GUI·시각 검증은 미실행.**

## 2026-10-22 P1 — 자체 ZIP 생성·해제 UI 진입점 제거 (코드 반영, 미검증)

기본 메뉴에서 숨긴 자체 ZIP 생성·해제 명령 6개, 대응 비동기 작업자와
5개 상태 플래그 및 ZIP 전용 취소 토큰을 제거했다. 남아 있는
Windows Shell 파일 작업 취소 동작은 유지한다. native ZIP 엔진과 소스 안전성 계약은 보존한다.
한편 활성 앱 프로젝트에서는 사용되지 않는 Deflate/miniz 번역 단위
4개를 컴파일 대상에서 제외했다. 소스와 라이선스는 삭제하지 않는다. 더 이상의 archive
기능 추가는 하지 않으며, Explorer 위임이 Windows에서 수용되기
전까지 엔진 파일의 대량 삭제도 하지 않는다.
**코드/계약 갱신만 했고 빌드·테스트·GUI·시각 검증은 미실행.**

## EP10/F08 자체 ZIP 엔진 — 현재 비활성 코드와 보존 범위

2026-10-21 단일 파일 및 2~8개 파일, 최대 한 단계 하위 폴더를
다루는 Store/Deflate ZIP 코드·엄격한 경로 검증·스테이징·취소 기능을
여러 차례 추가했다. 전체 입력/출력·멤버 크기에는 제한이 있고 ZIP64,
암호화, 임의 경로 구조 및 일반 ZIP 호환 전체를 지원하지 않는다.
**이 구현은 빌드·네이티브 실행·GUI·시각 수용되지 않았으며 현재
기본 메뉴에서도 호출할 수 없다.** 선택 항목/현재 폴더의 OS 위임
경로가 우선한다. 남은 native 엔진과 라이선스·테스트는 위임
수용 뒤에 의존성·안전 검토와 함께 제거 여부를 결정한다.
상세 초기 구현·실패·제약 기록은 Git 이력 및
`ARCHITECTURE.md`와 `CURRENT_STATUS.md`에 보존한다.

## 2026-10-21 EP09/F14 폴더별 보기 모드 기억 — 코드 반영, 미검증

앱 View 메뉴에서 사용자가 현재 로컬 폴더에 대한 보기 모드 0~4를
명시적으로 기억/해제할 수 있다. 이 세션 메모리에 최대 64개만 보존하며,
성공한 활성 Shell 탐색에서 해당 폴더의 override를 대상 패널에 적용한다.
Refresh/Continue/복원 중 자동 변경을 차단하고 기존 PaneTab 정렬,
전역 기본 보기 및 private session v4 형식은 건드리지 않는다.
현재 모드만 범위에 포함하며, 재시작 후 위치별 자동 복원·열 설정·
숨김·그룹 등은 후속 F14이다. 빌드·테스트·GUI·시각 검증 미실행
**NOT TESTED**.

## 2026-10-21 EP09/F07 최근 활동 개별 제거 — 코드 반영, 미검증

옵트인 세션 전용 최근 파일·방문 폴더 목록 각각에 개별 '기록에서 제거'
명령을 추가했다. 실제 파일을 삭제하지 않고 해당 메모리 내 기록만
제거하며 선택 인덱스/표시 경로가 일치하는 경우에만 처리한다.
기본 OFF, 전체 지우기, 종료 시 폐기는 유지. 소스 계약은 추가했으나
Windows 빌드·실행·GUI/시각 검증은 미수행 **NOT TESTED**.
영속 기록 및 F14 폴더별 보기는 별도 단계다.

## 2026-10-21 EP09/F07 활동 목록 — 옵트인 세션 내 코드 반영, 미검증

기본 OFF인 최근 활동 체크박스를 사용자가 켠 이후에만
정상적으로 열린 일반 로컬 파일(최근 16개)과 성공한 활성 폴더 탐색
(빈도 순 최대 16개)을 인메모리로 기록한다. 끄기/지우기/종료 시
모든 경로를 폐기하며 Explorer 기록과 설정 파일은 읽고 쓰지 않는다.
사용자 요청으로 항목 재열기·이동은 기존 비동기 파일 열기/탐색 경계를
재사용한다. 실제 테스트·빌드·GUI·시각 검증 미실행 **NOT TESTED**.
영속 최근 활동, Explorer Home/고정·삭제/검색 기록 연동은 완료 아님.

## 2026-10-21 EP11/F09 연결 프로그램으로 열기 — 코드 반영, 미검증

로컬 일반 파일 한 개에 우클릭 '연결 프로그램으로 열기' 명령을 추가했다.
공식 Windows WinRT Launcher의 앱 선택 UI를 비동기로 요청하며
WindowTab·PaneTab·route·폴더 동일성 및 선택 검사를 유지한다.
기존 기본 앱 열기 동작과 상태 조회를 변경하지 않는다. 자체 등록·
레지스트리 수정은 없으나 사용자의 OS 앱 선택 행동은 Windows 소유다.
소스 계약 추가. 빌드·테스트·GUI·시각 검증 미실행, **NOT TESTED**.
F09·EP11 전체 완료로 표시하지 않는다.

## 2026-10-21 EP08/F11 검색 결과의 원본 폴더 열기 — 코드 반영, 미검증

기존 검색 결과 목록의 선택과 폴더 이동 명령을 연결하고, 마지막 성공 결과를
WindowTab·PaneTab·route·폴더·검색 조건에 묶어 오래된 결과의 이동을 방지한다.
기존 비동기 탐색 경계를 사용하며 파일 실행이나 디스크 탐색은 추가하지 않는다.
소스 계약은 추가했으나 빌드·테스트·GUI·시각 검증을 수행하지 않아
**NOT TESTED**로 유지한다. 선택 항목의 자동 하이라이트와 검색 제안은
별도 후보이며, 기존 F11 전체 완료로 표시하지 않는다.

## 2026-10-21 EP11/F13 빈 텍스트 문서 만들기 — 코드 반영, 미검증

추가 기능 후보 중 빈 텍스트 문서(.txt) 만들기를 기존 폴더·이름 변경과 동일한
비동기 파일 작업 경로에 구현했다. 현재 로컬 폴더에만 적용하며 기존 파일을
덮어쓰지 않고, 파일 이름 및 원래 탭 상태를 확인한다. M21 소유 fixture와
소스 계약을 추가했지만 실제 테스트·빌드·GUI·시각 검증은 사용자가 별도
지시하지 않아 실행하지 않았다. 따라서 **NOT TESTED**이며 F13 전체,
연결 프로그램, ZIP 등 다른 후보의 완료를 의미하지 않는다.
구체적 변경·검증 공백은 docs/HANDOFF.md 최신 절을 따른다.

## 신규 기능은 채택 전 후보일 뿐이다

`WIN11_EXPLORER_FEATURE_BENCHMARK_20261012.md`의 F07~F16(홈/최근 항목,
압축 파일, 열기·공유, 메뉴, 검색 제안, 갤러리, 새 항목, 위치별 보기,
클라우드 표시, 문서 미리보기)은 **기능 비교·제안 목록**이다.
사용자 수요·공개 API·개인정보·Shell 위험·검증 환경을 먼저 평가해야 하며,
본 목표 문서에 포함됐다는 이유만으로 무조건 구현하거나 완료 판정하지 않는다.
Insider/Release Preview 전용 Windows 기능도 일반 배포 필수 요구로 승격하지 않는다.

## 향후 작업자의 절차와 종료 조건

1. 최신 `main` HEAD, 최근 커밋, 중앙 CI **실제 scope**, 관련 코드,
   `CURRENT_STATUS.md`·`UI_UX_AUDIT.md`를 다시 읽는다. 과거 '미구현'
   문구를 최신 수용보다 우선하지 않는다.
2. 해당 목표에 대해 **현재 기능, 확인된 차이, 미검증 조건, 의도적인 제약**을
   먼저 분류한다. 화면·키보드·OS 제공자 문제는 입력→이벤트→모델→표시 경계에서
   가장 작은 테스트로 확인한다.
3. 소스/빌드/GUI/실제 픽셀/접근성/배포의 PASS는 서로 다르다.
   UI 픽셀을 변경한 경우 실제 앱의 **승인된 이용 가능 환경**에서 같은 조건의
   BEFORE/AFTER 캡처·직접 검토가 필수다. 원본 이미지를 보지 않고 시각 PASS로
   보고하지 않는다. 이 원칙을 G03·G04·G05 제외 항목의 시험 근거로 사용하지 않는다.
4. 작업 종료 시 목표 ID, 결정 및 변경 파일, 검증한 SHA/환경/범위/실제 결과,
   남은 미검증, 다음 조건을 문서에 갱신한다. 한 목표가 수용되면 완료 기준선으로
   옮기고 새 기능 작업을 자동 시작하지 않는다.
5. `AGENTS.md`와 `AGENT_EFFICIENCY.md`의 최소 변경/검증 비용/데이터 보호,
   현재 중앙 Windows 운영 경계 및 사용자별 승인 규칙을 따른다. PR은
   별도 지시 없이 만들지 않고, 사용자 소유 파일·전역 설정을 임의 변경하지 않는다.

관련 원문: `CURRENT_STATUS.md`, `UI_UX_AUDIT.md`, `ARCHITECTURE.md`,
`UI_UX_DESIGN_GUIDE.md`, `UI_VISUAL_RETEST.md`, `ERROR_HISTORY.md`,
`PRE_DISTRIBUTION_FUNCTIONAL_GATES.md`,
`DISTRIBUTION_LICENSE_REVIEW.md`.
