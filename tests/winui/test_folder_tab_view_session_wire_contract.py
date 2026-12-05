"""Run the actual private session codec on synthetic Windows path names."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FolderTabViewSessionWire(unittest.TestCase):
    def test_v5_roundtrip_and_fail_closed_v1_through_v4_compatibility(self):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "src/base/ui_session.cpp").read_text(encoding="utf-8")
        # Keep codec/validation byte-for-byte. Only replace Win32 path lookup
        # with this bounded synthetic directory set; never read a profile.
        prologue = source.split("namespace fs=std::filesystem;", 1)[1].split(
            "std::wstring folder()", 1
        )[0]
        codec = "void u32(" + source.split("void u32(", 1)[1].split(
            "\n}\nstd::wstring privatePath", 1
        )[0]
        versions = "  if(version==1)" + source.split(
            "  if(version==1)", 1
        )[1].split("\n  return false;", 1)[0]
        program = r'''
#include "ui_session.h"
#include <cassert>
#include <cstring>
#include <iterator>
#include <utility>
using namespace fxfile::uisession;
''' + prologue + r'''
constexpr auto A=LR"(C:\Owned\A)";
constexpr auto B=LR"(C:\Owned\B)";
bool allowed(std::wstring const& value){return value==A||value==B;}
''' + codec + r'''
bool loadWire(std::vector<unsigned char> const& bytes,Session& out) {
 if(bytes.size()<28||bytes.size()>MaxSize||
    std::memcmp(bytes.data(),Magic,sizeof(Magic)))return false;
 size_t pos=sizeof(Magic);std::uint32_t version=0;
 if(!read32(bytes,pos,version))return false;
''' + versions + r'''
 return false;
}

std::vector<unsigned char> older(std::uint32_t version) {
 std::vector<unsigned char> bytes(std::begin(Magic),std::end(Magic));
 for(auto item:{version,1160u,760u,0u,1u,1u,500u,0u})u32(bytes,item);
 for(auto side:{0u,1u}){
  for(auto item:{0u,3u,side?2u:4u,168u})u32(bytes,item);
  if(version>=3)u32(bytes,side?4u:9u);
  u32(bytes,2);
  for(auto tab:{0u,1u}){
   putString(bytes,tab?B:A);
   if(version>=4)u32(bytes,tab?7u:3u);
   u32(bytes,0);u32(bytes,0);
  }
 }
 u32(bytes,checksum(bytes,bytes.size()));
 return bytes;
}

int main() {
 Session inp{},out{};
 auto& pane=inp.windowTabs.emplace_back().panes;
 pane[0].view=4;pane[0].selected=1;
 pane[0].showHiddenItems=true;pane[0].nameColumnWidth=244;
 pane[0].tabs={{A,{B},{},3,1},{A,{}, {B},7,4}};
 pane[1].tabs={{B,{}, {},6,0},{A,{}, {},2,7}};
 std::vector<unsigned char> bytes;
 assert(encodeV5(inp,bytes)&&bytes[8]==5&&loadWire(bytes,out));
 assert(out.windowTabs.size()==1);
 auto const& got=out.windowTabs[0].panes;
 assert(got[0].selected==1&&got[0].view==4&&got[0].tabs[0].view==1&&got[0].tabs[1].view==4);
 assert(got[0].tabs[0].path==got[0].tabs[1].path&&got[0].tabs[1].sort==7);
 assert(got[0].tabs[0].back[0]==B&&got[0].tabs[1].forward[0]==B);
 assert(got[0].showHiddenItems&&got[0].nameColumnWidth==244&&got[1].tabs[1].view==7);

 auto rejects=[&](std::vector<unsigned char> copy,std::size_t at,unsigned char value){
  copy[at]=value;
  copy.resize(copy.size()-4);u32(copy,checksum(copy,copy.size()));
  Session unchanged{};
  unchanged.activeWindow=88;
  assert(!loadWire(copy,unchanged)&&unchanged.activeWindow==88&&unchanged.windowTabs.empty());
 };
 rejects(bytes,8,6);      // unsupported wire version, valid checksum
 rejects(bytes,56,0x80);  // unknown display flag
 rejects(bytes,48,2);     // pane mirror disagrees with selected tab
 rejects(bytes,64+4+wcslen(A)*sizeof(wchar_t)+4,8); // first tab mode out of range
 auto broken=bytes;broken.pop_back();assert(!loadWire(broken,out));
 auto conflicting=inp;conflicting.windowTabs[0].panes[0].tabs[1].view=5;
 auto untouched=bytes;
 assert(!encodeV5(conflicting,untouched)&&untouched==bytes);
 conflicting=inp;conflicting.windowTabs[0].panes[1].tabs[1].view=8;
 assert(!encodeV5(conflicting,untouched)&&untouched==bytes);

 for(auto version:{2u,3u,4u}) {
  assert(loadWire(older(version),out));
  auto const& old=out.windowTabs[0].panes;
  assert(old[0].tabs[0].view==4&&old[0].tabs[1].view==4&&old[1].tabs[0].view==2);
  assert(old[0].tabs[1].sort==(version==4?7u:3u));
  assert(old[0].showHiddenItems==(version>=3));
 }
 rejects(older(4),56,0x10); // legacy v4 also rejects unknown flags
 Session oldV1{};
 oldV1.paths[0]={A};oldV1.paths[1]={B};oldV1.sort={{4,2}};
 assert(encodeLegacy(oldV1,bytes)&&bytes[8]==1&&loadWire(bytes,out));
 assert(out.windowTabs.empty()&&out.paths==oldV1.paths&&out.sort==oldV1.sort);
}
'''
        with tempfile.TemporaryDirectory(prefix="b22-wire-") as tmp:
            cpp = Path(tmp) / "test.cpp"
            binary = Path(tmp) / "test"
            cpp.write_text(program, encoding="utf-8")
            build = subprocess.run(
                [cc, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                 "-I", str(ROOT / "src/base"), str(cpp), "-o", str(binary)],
                capture_output=True, text=True, timeout=50,
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
