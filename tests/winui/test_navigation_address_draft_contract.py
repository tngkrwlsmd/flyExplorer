"""Exercise accepted navigation's real address-edit decision in a host process."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class NavigationAddressDraft(unittest.TestCase):
    def test_async_commit_displays_new_folder_without_erasing_new_draft(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler not available")
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        result = main.split("void MainWindow::OnNativeResult(", 1)[1].split(
            "void MainWindow::OnNativeChange(", 1)[0]
        call = next(line.strip() for line in result.splitlines()
                    if line.strip().startswith("Refresh(activeStatus,"))
        refresh = main[main.index("const bool keepDraft=preserveAddressDraft"):
                       main.index("UpdateNavigationChrome();", main.index(
                           "const bool keepDraft=preserveAddressDraft"))]
        host = r"""
#include <iostream>
#include <string>
enum class Action { Navigate, Refresh };
enum class FocusState { Unfocused, Keyboard };
enum class Visibility { Visible, Collapsed };
struct Panel {
 bool shown=false;
 auto Visibility() const -> ::Visibility {
  return shown?::Visibility::Visible : ::Visibility::Collapsed;
 }
};
struct Editor {
 std::wstring text;
 bool open=false, focused=false;
 double Opacity() const {return open?1.0:0.0;}
 auto FocusState() const -> ::FocusState {
  return focused?::FocusState::Keyboard : ::FocusState::Unfocused;
 }
 void Text(std::wstring const& value){text=value;}
};
Editor editor;
Panel panel;
std::wstring breadcrumb;
bool matches;
Panel AddressSuggestionPanel(){return panel;}
bool AddressSuggestionsMatchEdit(){return matches;}
using hstring=std::wstring;
std::wstring FriendlyAddress(std::wstring const& address){return address;}
void UpdateBreadcrumb(std::wstring const& address){breadcrumb=address;}
void present(int,bool preserveAddressDraft){
 const std::wstring address=L"C:/Accepted";
""" + refresh + r"""
}
int main(){
 int failed=0;
 auto expect=[&](bool ownsAddress,Action kind,bool open,bool focused,
                 bool candidates,std::wstring draft,std::wstring expected){
  int activeStatus=0;
  struct Completed { Action action; } completed{kind};
  editor={draft,open,focused};panel.shown=candidates;matches=candidates;
  #define Refresh(status,preserve) present(status,preserve)
""" + call + r"""
  #undef Refresh
  if(editor.text!=expected||breadcrumb!=L"C:/Accepted"){
   std::wcerr<<L"Unexpected editor text ["<<editor.text<<L"] expected ["<<expected<<L"]\n";
   ++failed;
  }
 };
 expect(true,Action::Navigate,true,true,false,L"",L"");
 expect(true,Action::Navigate,true,true,false,L"new input",L"new input");
 expect(true,Action::Navigate,true,false,true,L"candidate input",L"candidate input");
 expect(true,Action::Navigate,false,true,false,L"old",L"C:/Accepted");
 expect(true,Action::Navigate,true,false,false,L"old",L"C:/Accepted");
 expect(false,Action::Navigate,true,true,false,L"other pane",L"other pane");
 expect(true,Action::Refresh,true,true,false,L"refresh",L"refresh");
 return failed?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            cpp.write_text(host, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", str(cpp), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
