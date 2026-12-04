"""SA01/SA02: focused, test-owned WinUI search guidance and result viewport GUI.

Runs only through test_shell_gui's exact owned process/profile/fixture.  No OS
indexing, user Search history, global theme, personal files or clipboard writes.
"""
from pathlib import Path


def _owned(control, expected_pid):
    assert expected_pid > 0 and control.element_info.process_id == expected_pid, (
        "SA UIA control not owned by the test process")
    return control


def _select_combo_item(combo, expected_pid, name, eventually):
    # pywinauto's ComboBoxWrapper.select may fall back to physical input.
    # Use explicit UIA interfaces instead, scoped to this exact combo and PID.
    pattern = _owned(combo, expected_pid).iface_expand_collapse
    pattern.Expand()

    def candidate():
        options = [c for c in combo.descendants(control_type="ListItem")
                   if c.element_info.name == name]
        if not options:
            return None
        assert len(options) == 1, "SA UIA combo item is not unique"
        return _owned(options[0], expected_pid)

    try:
        item = eventually(candidate, "SA UIA combo item did not appear", 8)
        item.iface_selection_item.Select()
    finally:
        # UIA ExpandCollapseState_Collapsed is 0; selection may close it already.
        if pattern.CurrentExpandCollapseState != 0:
            pattern.Collapse()


def _scroll_to_owned(name, element, scroll, expected_pid, eventually, *,
                     vertical_viewport=None):
    # Only scroll this test-owned flyExplorer SearchPanel. Do not resize
    # another window, change global settings or bypass real GUI controls.
    positions=iter(range(100,-1,-10))
    settle=0

    def probe():
        nonlocal settle
        candidate=element(name)
        if candidate.exists(timeout=.15) and candidate.is_visible():
            control=_owned(candidate.wrapper_object(), expected_pid)
            if vertical_viewport is None:
                return control
            box=control.rectangle()
            viewport=vertical_viewport()
            # A clipped UIA rectangle can be visible but too short to
            # measure the actual list height. Require both vertical edges.
            if viewport.top < box.top < box.bottom < viewport.bottom:
                return control
        if settle:
            settle-=1
            return None
        percent=next(positions,None)
        if percent is not None:
            scroll.SetScrollPercent(-1, percent)
            # ScrollPattern returns before the layout and UIA tree are ready.
            # Re-resolve this control across bounded polls before moving away.
            settle=1
        return None

    return eventually(probe,"SA control is unreachable after owned panel scroll: "+name,8)


def run(*, win, element, expected_pid, eventually, left, right, owned):
    left, right = Path(left), Path(right)
    assert left.is_relative_to(owned) and right.is_relative_to(owned)
    assert (left / "readme.txt").is_file()

    # This focused test uses only process-bound UIA. The full shell test
    # still requires ownership of the foreground for any physical input.
    _owned(win.wrapper_object(), expected_pid)

    def owned_element(name):
        return _owned(element(name).wrapper_object(), expected_pid)

    owned_element("SearchPanelButton").iface_invoke.Invoke()
    eventually(lambda: element("SearchTermBox").is_visible(),
               "SA search panel did not open", 9)
    guidance = element("SearchModeGuidanceText")
    eventually(lambda: "직접 탐색" in guidance.window_text(),
               "SA01 default search guidance missing", 8)
    print("SA01_GUI_DIRECT_GUIDANCE=PASS", flush=True)

    owned_element("SearchScopeBox").iface_value.SetValue(str(left))
    owned_element("SearchTermBox").iface_value.SetValue("readme")
    owned_element("SearchRunButton").iface_invoke.Invoke()
    # Search completion is reported in the always-visible status footer.
    # The existing 960x519 owned GUI intentionally clips the independent
    # SearchPanel: below-fold controls are absent from UI Automation until
    # its own ScrollViewer is moved, not evidence of missing search results.
    eventually(lambda: "검색 완료" in element("StatusText").window_text(),
               "SA02 owned search did not finish", 18)
    scroll = owned_element("SearchPanel").iface_scroll
    assert scroll.CurrentVerticallyScrollable, "SA search panel has no vertical scrollbar"

    def scroll_to(name):
        return _scroll_to_owned(name, element, scroll, expected_pid, eventually)

    def result_height():
        matches=_scroll_to_owned(
            "SearchMatches",element,scroll,expected_pid,eventually,
            vertical_viewport=lambda: owned_element("SearchPanel").rectangle())
        return matches.rectangle().height()

    def results():
        return [row for row in scroll_to("SearchMatches").descendants(
            control_type="ListItem") if "readme.txt" in row.window_text()]

    count_text = scroll_to("SearchCountText").window_text()
    assert "검색 결과 1개" in count_text, ("SA02 result summary incorrect", count_text)
    eventually(lambda: len(results()) == 1,
               "SA02 owned result not visible after panel scroll", 8)
    _owned(results()[0], expected_pid).iface_selection_item.Select()
    eventually(lambda: scroll_to("SearchLocateButton").is_enabled(),
               "SA02 selected result is not actionable", 7)
    baseline = result_height()
    label = scroll_to("SearchResultsSizeButton")
    assert "결과 펼치기" in scroll_to("SearchResultsSizeButton").window_text(), scroll_to("SearchResultsSizeButton").window_text()
    assert baseline > 0 and baseline <= 155, baseline

    label.iface_invoke.Invoke()
    expanded = eventually(
        lambda: (height if (height := result_height())
                 >= baseline + 55 else False),
        "SA02 result viewport did not expand", 8)
    assert expanded <= 270, (baseline, expanded)
    assert "결과 접기" in scroll_to("SearchResultsSizeButton").window_text()
    assert len(results()) == 1
    assert scroll_to("SearchLocateButton").is_enabled()
    assert scroll_to("SearchCountText").window_text() == count_text
    print("SA02_GUI_EXPANDED_PRESERVED_RESULT=PASS", flush=True)

    label = scroll_to("SearchResultsSizeButton")
    label.iface_invoke.Invoke()
    eventually(lambda: result_height()
               <= baseline + 15 and "결과 펼치기" in scroll_to("SearchResultsSizeButton").window_text(),
               "SA02 viewport did not collapse", 8)
    assert len(results()) == 1
    assert scroll_to("SearchLocateButton").is_enabled()
    assert scroll_to("SearchCountText").window_text() == count_text
    print("SA02_GUI_COLLAPSED_PRESERVED_SELECTION=PASS", flush=True)

    def select_mode(name):
        _select_combo_item(scroll_to("SearchModeBox"), expected_pid, name, eventually)

    select_mode("Windows 검색 인덱스")
    eventually(lambda: "Windows 인덱스:" in scroll_to("SearchModeGuidanceText").window_text() and
               "정규식·내용·대소문자 구분·폴더 대상 미지원" in
               scroll_to("SearchModeGuidanceText").window_text(),
               "SA01 indexed limits not shown before running search", 8)
    assert "현재 설정의 미지원 조건:" not in scroll_to("SearchModeGuidanceText").window_text()
    print("SA01_GUI_INDEXED_LIMITS_BEFORE_SUBMIT=PASS", flush=True)

    scroll_to("SearchRegexBox").iface_toggle.Toggle()
    eventually(lambda: "현재 설정의 미지원 조건:" in scroll_to("SearchModeGuidanceText").window_text()
               and "이름 정규식" in scroll_to("SearchModeGuidanceText").window_text(),
               "SA01 index regex conflict not identified", 8)
    scroll_to("SearchCaseBox").iface_toggle.Toggle()
    eventually(lambda: "대소문자 구분" in
               scroll_to("SearchModeGuidanceText").window_text().split("현재 설정의 미지원 조건:", 1)[1],
               "SA01 case sensitivity conflict not identified", 8)
    scroll_to("SearchContentBox").iface_value.SetValue("owned-only")
    eventually(lambda: "파일 내용/내용 정규식" in
               scroll_to("SearchModeGuidanceText").window_text().split("현재 설정의 미지원 조건:", 1)[1],
               "SA01 content conflict not identified", 8)
    _select_combo_item(scroll_to("SearchTargetBox"), expected_pid, "폴더", eventually)
    eventually(lambda: "폴더 대상" in
               scroll_to("SearchModeGuidanceText").window_text().split("현재 설정의 미지원 조건:", 1)[1],
               "SA01 folder target conflict not identified", 8)
    assert scroll_to("SearchRunButton").is_enabled()
    assert scroll_to("SearchCountText").window_text() == count_text
    assert len(results()) == 1
    print("SA01_GUI_UNSUPPORTED_OPTIONS_LIVE=PASS", flush=True)

    select_mode("직접 탐색 (기존)")
    eventually(lambda: "직접 탐색:" in scroll_to("SearchModeGuidanceText").window_text() and
               "현재 설정의 미지원 조건:" not in scroll_to("SearchModeGuidanceText").window_text(),
               "SA01 direct mode guidance did not return", 8)
    assert scroll_to("SearchCountText").window_text() == count_text
    assert len(results()) == 1
    print("SA01_GUI_MODE_RESTORE_WITHOUT_SEARCH=PASS", flush=True)
