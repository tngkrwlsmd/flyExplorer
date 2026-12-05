"""F06: compact visible suggestion labels must not change the full target."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
SOURCE=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")


class F06AddressCandidateLabelContract(unittest.TestCase):
    def test_suggestions_ignore_space_before_opening_quote_without_mutating_draft(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        body=SOURCE.split("MainWindow::CollectAddressSuggestions(",1)[1]
        begin=body.index("auto prefix=draft;")
        end=body.index("if(prefix.size()<3",begin)
        code=r"""
#include <cassert>
#include <string>
std::wstring prefixOf(std::wstring const& draft){
""" + body[begin:end] + r"""
  return prefix;
}
int main(){
  std::wstring quoted=L" \t \"C:\\한글 폴더";
  const auto original=quoted;
  assert(prefixOf(quoted)==L"C:\\한글 폴더" && quoted==original);
  assert(prefixOf(L"\"C:\\normal")==L"C:\\normal");
  assert(prefixOf(L"C:\\with space")==L"C:\\with space");
  assert(prefixOf(L" C:\\literal")==L" C:\\literal");
  assert(prefixOf(L"  \t")==L"  \t");
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-address-prefix-") as folder:
            tmp=Path(folder)
            source=tmp/"prefix.cpp"
            source.write_text(code,encoding="utf-8")
            exe=tmp/"prefix"
            result=subprocess.run([compiler,"-std=c++17",str(source),"-o",str(exe)],
                                  capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            run=subprocess.run([str(exe)],cwd=tmp,capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_obsolete_focus_and_candidate_events_do_not_change_current_edit(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")

        def extract(start, end):
            at = SOURCE.index(start)
            return SOURCE[at:SOURCE.index(end, at)]

        functions = extract("    bool MainWindow::OpenFolder(",
                            "    void MainWindow::ActivatePane(")
        functions += extract("    bool MainWindow::AddressSuggestionsMatchEdit",
                            "    void MainWindow::HideAddressSuggestions")
        functions += extract("    void MainWindow::OnAddressSuggestionClicked",
                            "    void MainWindow::OnAddressKeyDown")
        functions += extract("    void MainWindow::OnAddressKeyDown",
                             "    void MainWindow::OnAddressGotFocus")
        focus_start = SOURCE.index("    void MainWindow::OnAddressGotFocus")
        display = SOURCE.index("    void MainWindow::OnAddressDisplayClicked", focus_start)
        focus_end = SOURCE.index("    void MainWindow::", display + 8)
        functions += SOURCE[focus_start:focus_end]
        handler = SOURCE.index("[weak,candidateIndex]")
        key_start = SOURCE.index("                const auto key=args.Key();", handler)
        key_end = SOURCE.index("            }}),true);", key_start)
        lost = SOURCE.split("button.LostFocus([weak](",1)
        lost_body = (lost[1].split("RoutedEventArgs const& args){",1)[1].split("            });",1)[0]
                     if len(lost)==2 else "")
        with tempfile.TemporaryDirectory(prefix="fly-address-events-") as folder:
            temp = Path(folder)
            (temp/"functions.inc").write_text(functions, encoding="utf-8")
            (temp/"keys.inc").write_text(SOURCE[key_start:key_end], encoding="utf-8")
            (temp/"candidate-loss.inc").write_text(lost_body,encoding="utf-8")
            probe = Path(__file__).with_name("native_f06_address_events.cpp")
            exe = temp/"probe.exe"
            cc = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra",
                                 "-Werror", "-I", str(temp), str(probe), "-o", str(exe)],
                                text=True, capture_output=True, timeout=45)
            self.assertEqual(cc.returncode, 0, cc.stderr)
            run = subprocess.run([str(exe)], text=True, capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("F06_OLD_FOCUS_AND_REMOVED_CANDIDATE_EVENTS_REJECTED=PASS",
                          run.stdout)

    def test_suggestion_owner_reuses_the_render_pane_snapshot(self):
        render = SOURCE.split("void MainWindow::UpdateAddressSuggestions()", 1)[1].split(
            "void MainWindow::OnAddressTextChanged(", 1)[0]
        self.assertEqual(render.count("const int activeSide=model.activePane;"), 1)
        self.assertIn("activePane.routeIds[activePane.active],activeSide", render)
        self.assertLess(render.index("CollectAddressSuggestions(draft)"),
                        render.index("mAddressSuggestionOwner={draft"))

    def test_candidate_tail_visible_and_full_path_preserved(self):
        source=SOURCE.split("void MainWindow::UpdateAddressSuggestions()",1)[1].split(
            "void MainWindow::OnAddressTextChanged(",1)[0]
        for token in (
            "std::filesystem::path(path)",
            "candidatePath.filename().native()",
            "candidatePath.parent_path().filename().native()",
            "candidateLabel.Text(hstring(display));",
            "candidateLabel.TextTrimming(TextTrimming::CharacterEllipsis);",
            "button.Content(candidateLabel);",
            "ToolTipService::SetToolTip(",
            "button,box_value(hstring(path))",
            "button.Tag(box_value(hstring(path)));",
            'button,L"주소 후보: "+hstring(path)',
        ):
            self.assertIn(token,source)
        cache=SOURCE.split("MainWindow::CollectAddressSuggestions(",1)[1].split(
            "void MainWindow::UpdateAddressSuggestions()",1)[0]
        self.assertIn("const auto limit=(std::min)(known.size(),static_cast<size_t>(2048));",cache)
        self.assertIn("const size_t choiceLimit=exactTarget?1:8;",cache)


    def test_px12_keyboard_up_down_never_leaves_bounded_candidates(self):
        source=SOURCE.split("void MainWindow::UpdateAddressSuggestions()",1)[1].split(
            "void MainWindow::OnAddressTextChanged(",1)[0]
        for fragment in (
            "for(std::size_t candidateIndex=0;candidateIndex<choices.size();++candidateIndex)",
            "button.AddHandler(UIElement::KeyDownEvent()",
            "key!=Windows::System::VirtualKey::Escape",
            "key!=Windows::System::VirtualKey::Up",
            "key!=Windows::System::VirtualKey::Down",
            "if(ui->mClosing)return;",
            "if(candidateIndex>=siblings.Size())return;",
            "key==Windows::System::VirtualKey::Up&&candidateIndex==0",
            "ui->AddressBox().Focus(FocusState::Keyboard);",
            "candidateIndex+1:candidateIndex-1",
            "if(target<siblings.Size())",
            "siblings.GetAt(static_cast<std::uint32_t>(target))",
            "next.Focus(FocusState::Keyboard);",
            "args.Handled(true);",
        ):
            self.assertIn(fragment,source)
        # Arrow focus must never execute navigation or introduce a new Shell,
        # network, disk enumeration, or unbounded suggestion query.
        handler=source.split("button.AddHandler(UIElement::KeyDownEvent()",1)[1].split(
            "rows.Children().Append(button);",1)[0]
        for forbidden in ("OpenFolder(", "QueuePidl(", "FindFirstFile",
                          "SHParseDisplayName(", "std::filesystem::exists("):
            self.assertNotIn(forbidden,handler)
        self.assertLess(handler.index("if(candidateIndex>=siblings.Size())return;"),
                        handler.index("siblings.GetAt(static_cast<std::uint32_t>(target))"))
        self.assertIn("button.Click({this,&MainWindow::OnAddressSuggestionClicked});",
                      source)
        self.assertIn("button.LostFocus([weak](",source)
        lost=SOURCE.split("void MainWindow::OnAddressLostFocus(",1)[1]
        self.assertIn("candidate.FocusState()!=FocusState::Unfocused",lost)
        self.assertLess(source.index("++mAddressFocusEpoch"),source.index("rows.Children().Clear()"))



    def test_px12_handled_textbox_arrows_are_scoped_and_do_not_disturb_ime(self):
        main=SOURCE
        xaml=(ROOT/"app/winui/MainWindow.xaml").read_text(encoding="utf-8")
        constructor=main.split("MainWindow::MainWindow()",1)[1].split(
            "// Closed set of Ctrl-only non-mutating focus shortcuts.",1)[0]
        for token in (
            "AddressBox().AddHandler(",
            "UIElement::KeyDownEvent()",
            "winrt::box_value(Microsoft::UI::Xaml::Input::KeyEventHandler{",
            "key==Windows::System::VirtualKey::Down",
            "ui->AddressSuggestionPanel().Visibility()!=Visibility::Visible",
            "ui->OnAddressKeyDown(nullptr,args);",
            "else if(!args.Handled()",
            "key==Windows::System::VirtualKey::Enter",
            "key==Windows::System::VirtualKey::Escape",
            "}}),true);",
        ):
            self.assertIn(token,constructor)
        self.assertLess(constructor.index("AddressBox().AddHandler("),
                        constructor.index("RootShell().PreviewKeyDown("))
        address=xaml.split('x:Name="AddressBox"',1)[1].split("/>",1)[0]
        self.assertNotIn('KeyDown="OnAddressKeyDown"',address)
        self.assertIn('TextChanged="OnAddressTextChanged"',address)
        candidate=main.split("button.AddHandler(UIElement::KeyDownEvent()",1)[1].split(
            "rows.Children().Append(button);",1)[0]
        self.assertIn("winrt::box_value(Input::KeyEventHandler{[weak,candidateIndex]",candidate)
        self.assertIn("}}),true);",candidate)
        for forbidden in ("OpenFolder(", "QueuePidl(", "FindFirstFile"):
            self.assertNotIn(forbidden,constructor)


class F06AddressDraftOwnershipContract(unittest.TestCase):
    def test_candidate_events_require_current_draft_and_context(self):
        window=(Path(__file__).resolve().parents[2]/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        owns=window.split("bool MainWindow::AddressSuggestionsMatchEdit()",1)[1].split(
            "void MainWindow::HideAddressSuggestions()",1)[0]
        for token in ("owner.side!=side", "owner.windowIdentity!=active.identity",
                      "AddressBox().Text()!=hstring(owner.draft)",
                      "pane.routeIds[pane.active]==owner.route"):
            self.assertIn(token,owns)
        build=window.split("void MainWindow::UpdateAddressSuggestions()",1)[1].split(
            "void MainWindow::OnAddressTextChanged(",1)[0]
        self.assertIn("mAddressSuggestionOwner={draft,ActiveWindowTab().identity",build)
        self.assertIn("!ui->AddressSuggestionsMatchEdit()",build)
        click=window.split("void MainWindow::OnAddressSuggestionClicked(",1)[1].split(
            "void MainWindow::OnAddressKeyDown(",1)[0]
        self.assertLess(click.index("!AddressSuggestionsMatchEdit()"),click.index("OpenFolder(path)"))


if __name__=="__main__":
    unittest.main()
