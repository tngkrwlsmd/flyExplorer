"""Exercise the actual selection-complement capture without real file rows."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


class InvertProjection(unittest.TestCase):
    def test_validates_order_and_paths_before_publishing(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        b=src.split("void MainWindow::ChangeFileSelection(bool invert){",1)[1]
        a=b.index(" std::vector<IInspectable> next;")
        stop=b.index(" {\n  // One selection publication",a)
        host=r'''
#include <iostream>
#include <vector>
#include <string>
#include <cstdint>
template<class T>T unbox_value(std::uint64_t value){return static_cast<T>(value);}
struct ListViewItem {
 std::uint64_t tag;
 bool selected;
 explicit operator bool() const{return true;}
 auto Tag()const{return tag;}
 bool IsSelected()const{return selected;}
 template<class T>T try_as()const{return *this;}
};
using IInspectable=ListViewItem;
struct Rows:std::vector<ListViewItem>{
 using std::vector<ListViewItem>::vector;
 auto Size()const{return size();}
};
struct View{
 Rows rows{{0,false},{1,true},{2,false}};
 auto const& Items()const{return rows;}
};
struct Item{std::wstring parsingName;};
struct Tab{
 std::vector<Item> items{{L"test"},{L"one"},{L"two"}};
 Item const* indexedItem(std::size_t i)const{return i<items.size()?&items[i]:nullptr;}
};
struct Pane{std::vector<Tab> tabs{1};};
struct Projection{std::vector<std::uint64_t> renderedLogical{1,2};
 std::vector<std::wstring> renderedPaths{L"one",L"two"};};
void apply(bool invert,View const& view,Pane const& pane,
           [[maybe_unused]] Projection const& shown,bool& applied,unsigned& count){
 const auto tab=0;
 CODE
 applied=true;count=next.size();
}
int main(){
 Pane valid;View view;Projection shown;
 for(int k=0;k<6;++k){
  auto pane=valid;auto v=view;auto s=shown;
  if(k==1)pane.tabs[0].items[2].parsingName=L"reused";
  if(k==2)std::swap(v.rows[1].tag,v.rows[2].tag);
  if(k==3)s.renderedPaths.pop_back();
  if(k==4)s.renderedLogical.push_back(3);
  if(k==5)pane.tabs[0].items[2].parsingName=L"reused";
  bool applied=false;unsigned count=99;
  apply(k!=5,v,pane,s,applied,count);
  if(applied!=(k==0||k==5)||(applied&&count!=(k==0?1:0)))return k+1;
 }
}
'''.replace(" CODE",b[a:stop])
        with tempfile.TemporaryDirectory() as d:
            cpp, exe=Path(d)/"host.cpp",Path(d)/"host"
            cpp.write_text(host,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,"projection case %s" % result.returncode)


if __name__=="__main__":
    unittest.main()
