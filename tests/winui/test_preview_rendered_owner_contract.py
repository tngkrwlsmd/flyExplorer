"""Compile real preview start and delivery row ownership gates."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PreviewRenderedOwner(unittest.TestCase):
    def test_preview_refuses_a_rendered_row_from_an_old_folder_or_item(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        s = (ROOT / "app/winui/m24_preview.cpp").read_text(encoding="utf-8")
        a = s.index("    auto const& files=state.fileLists[side];")
        b = s.index("    auto view=side==0?", a)
        start = s[a:b]
        a = s.index("            if(slot>=files.renderedPaths.size()")
        b = s.index("            if(!result.result.ok()", a)
        finish = s[a:b]
        code = r"""
#include <array>
#include <cstddef>
#include <string>
#include <vector>
#include <iostream>
struct Item {
 std::wstring parsingName=L"file";
 bool folder=false,physical=true;
 bool isFolder()const{return folder;}
 bool isFileSystem()const{return physical;}
};
struct Snapshot {
 std::wstring parsingName=L"folder";
 std::vector<Item> children{{}};
 bool residentIndex(std::size_t logical,std::size_t& ix)const{ix=logical;return ix<children.size();}
};
struct Session {
 Snapshot model;
 std::vector<Item> index;
 auto const& snapshot()const{return model;}
 const Item* indexedItem(std::size_t slot)const{return slot<index.size()?&index[slot]:nullptr;}
};
struct Pane{std::size_t active=0;std::array<Session,1> tabs;};
struct Files{unsigned visibleRoute=1;std::size_t visibleTab=0;std::wstring renderedFolder=L"folder";std::vector<std::wstring> renderedPaths{L"file"};};
struct State{Files fileLists[1];};
void startAllowed(bool& yes,State& state,Pane const& pane){
 int side=0;std::size_t tab=pane.active;unsigned route=1;
 (void)pane;
""" + start + r"""
 yes=true;
}
void finishAllowed(bool& yes,Files const& files,Pane const& pane,std::size_t logical=0){
 struct Key{std::wstring selectedIdentity=L"file";}key;
 std::size_t slot=0;
 (void)pane;(void)logical;
""" + finish + r"""
 yes=true;
}
int main(){
 int fails=0;
 auto check=[&](bool v,const char* s){if(!v)std::cout<<"FAIL "<<s<<'\n';fails+=!v;};
 State state;Pane pane;
 bool start=false,finish=false;
 startAllowed(start,state,pane);finishAllowed(finish,state.fileLists[0],pane);
 check(start&&finish,"normal current row");
 start=finish=false;state.fileLists[0].renderedFolder=L"old folder";
 startAllowed(start,state,pane);finishAllowed(finish,state.fileLists[0],pane);
 check(!start&&!finish,"old folder");
 state.fileLists[0].renderedFolder=L"folder";
 finish=false;pane.tabs[0].model.children[0].parsingName=L"replacement";
 finishAllowed(finish,state.fileLists[0],pane);
 check(!finish,"logical slot reused for replacement");
 finish=false;pane.tabs[0].model.children.clear();
 finishAllowed(finish,state.fileLists[0],pane);
 check(!finish,"file removed from live model");
 finish=false;pane.tabs[0].index={{L"file"}};
 finishAllowed(finish,state.fileLists[0],pane);
 check(finish,"valid file outside resident page, in full index");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            unit.write_text(code, encoding="utf-8")
            build = subprocess.run([cc, "-std=c++17", str(unit), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
