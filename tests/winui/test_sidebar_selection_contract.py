"""Run the actual quick-link click and committed-location decisions without XAML."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "app/winui"


class SidebarSelection(unittest.TestCase):
    def test_async_click_does_not_own_selection(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("C++ host compiler unavailable")
        sidebar = (ROOT / "NavigationSidebar.xaml.cpp").read_text(encoding="utf-8-sig")
        main = (ROOT / "MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        callbacks = []
        for name in ("Home", "Documents", "Downloads", "ThisPC", "Desktop",
                     "Pictures", "Music", "Videos"):
            body = re.search(r"void NavigationSidebar::On" + name +
                             r"Clicked\(.*?\)\{([^}]+)\}", sidebar, re.S)[1]
            callbacks.append("void " + name + "(){" + body + "}")
        helper = main[main.index("    std::wstring SidebarQuickLinkPath("):
                      main.index("    std::wstring FriendlyAddress(")]
        src = r'''
#include <cwctype>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>
constexpr int TRUE=1,CSTR_EQUAL=2;
int CompareStringOrdinal(wchar_t const* left,int,wchar_t const* right,int,int){
    while(*left&&*right)
        if(std::towlower(*left++)!=std::towlower(*right++))return 0;
    return *left==*right?CSTR_EQUAL:0;
}
int selected=4, requested=-1;
bool mClosing=false;
std::function<void(int)> mHandler=[](int target){requested=target;};
void SetSelected(int target){selected=target;}
''' + "\n".join(callbacks) + helper + r'''
int main(){
    auto set=[](bool home,std::wstring const& p,std::wstring const& parsing){
        selected=SidebarQuickLinkSelection(home,L"/profile",p,parsing);
    };
    Documents(); bool rejectedDoesNotSelect=selected==4&&requested==1;
    Downloads(); bool parkedDoesNotSelect=selected==4&&requested==2;
    set(false,L"/PROFILE/Downloads",L"");
    bool successful=selected==2;
    set(false,L"/profile/Downloads/child",L"");
    bool descendant=selected==-1;
    set(false,L"",L"shell:::{20D04FE0-3AEA-1069-A2D8-08002B30309D}");
    bool virtualRoot=selected==3;
    set(false,L"",L"shell:::{20D04FE0-3AEA-1069-A2D8-08002B30309D}/child");
    bool virtualChild=selected==-1;
    set(true,L"/profile/Desktop",L"");
    bool home=selected==0;
    set(false,L"/profile/Documents",L"");
    bool newPane=selected==1;
    const bool cases[]={rejectedDoesNotSelect,parkedDoesNotSelect,successful,
      descendant,virtualRoot,virtualChild,home,newPane};
    for (auto b:cases) std::cout<<(b?"PASS":"FAIL")<<"\n";
    for (auto b:cases) if(!b)return 1;
}
'''
        with tempfile.TemporaryDirectory() as d:
            cpp, exe = Path(d) / "host.cpp", Path(d) / "host"
            cpp.write_text(src, encoding="utf-8")
            subprocess.run([compiler, "-std=c++20", str(cpp), "-o", str(exe)],
                           check=True, capture_output=True, text=True)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
        sync = sidebar.split("void NavigationSidebar::SyncTreeContext()", 1)[1]
        self.assertLess(sync.index("SyncQuickLinkSelection();"),
                        sync.index("if(!mTreeVisible"))
        self.assertIn("UIElement::VisibilityProperty()", main)


if __name__ == "__main__":
    unittest.main()
