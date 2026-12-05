"""Execute the real override owner under a synthetic allocation failure."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FolderViewAllocation(unittest.TestCase):
    def test_allocation_failure_preserves_existing_preference(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "app/winui/folder_view_controller.h").read_text(encoding="utf-8")
        start = source.index("    static bool validFolder(")
        end = source.index("private:", start)
        # Windows path syntax is not available on this host; inputs are synthetic.
        source = source[:start] + "    static bool validFolder(std::wstring const&) {return true;}\n" + source[end:]
        unit = source.replace("#pragma once\n", "", 1) + r"""
#include <cstdlib>
#include <iostream>
#include <new>
std::size_t deniedSize=0;
void* operator new(std::size_t size){
 if(size==deniedSize&&deniedSize){deniedSize=0;throw std::bad_alloc{};}
 if(auto p=std::malloc(size?size:1))return p;
 throw std::bad_alloc{};
}
void operator delete(void* p)noexcept{std::free(p);}
void operator delete(void* p,std::size_t)noexcept{std::free(p);}
int main(){
 using C=fxfile::previewfolderview::FolderViewController;
 C store;
 const std::wstring oldest(48,L'A'), latest(49,L'B'), incoming(50,L'C');
 if(!store.remember(oldest,1))return 1;
 for(std::size_t i=1;i+1<C::kMaxOverrides;++i)
  if(!store.remember(std::to_wstring(i),3))return 1;
 if(!store.remember(latest,4))return 1;
 int fails=0;
 auto check=[&](bool pass,const char* label){
  if(!pass)std::cout<<"FAIL "<<label<<'\n';fails+=!pass;
 };
 auto failed=[&](std::wstring const& key){
  deniedSize=(key.size()+1)*sizeof(wchar_t);
  try {const auto ok=store.remember(key,7);deniedSize=0;return !ok;}
  catch(...){deniedSize=0;return false;}
 };
 int mode=-1;
 check(failed(latest)&&store.size()==C::kMaxOverrides&&
       store.lookup(latest,mode)&&mode==4,"replacing override retains prior entry on failure");
 const bool refused=failed(incoming);
 check(refused&&store.size()==C::kMaxOverrides&&store.lookup(oldest,mode)&&mode==1,
       "capacity failure does not evict prior entry");
 check(store.remember(incoming,6)&&store.size()==C::kMaxOverrides&&
       store.lookup(incoming,mode)&&mode==6&&!store.lookup(oldest,mode),"normal retry evicts oldest");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            src.write_text(unit, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", str(src), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
