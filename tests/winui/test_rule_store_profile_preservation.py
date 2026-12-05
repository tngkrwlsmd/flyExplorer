"""File ownership and read-failure policy for local bookmark/filter profiles."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

PROBE = r'''
#include "store.h"
#include <cassert>
#include <iostream>
#include <string>

using DWORD=unsigned;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0u;
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16, FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD ERROR_FILE_NOT_FOUND=2, ERROR_PATH_NOT_FOUND=3, ERROR_ALREADY_EXISTS=183;
constexpr DWORD GENERIC_READ=1, GENERIC_WRITE=2, OPEN_ALWAYS=4, FILE_FLAG_OPEN_REPARSE_POINT=8;
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
static DWORD prefs=0,last=0,attributeError=ERROR_FILE_NOT_FOUND;
static bool canRead=true;
static int writes=0;
DWORD GetFileAttributesW(const wchar_t* p) {
    if(std::wstring(p)==L"owned-dir")return FILE_ATTRIBUTE_DIRECTORY;
    if(prefs==INVALID_FILE_ATTRIBUTES)last=attributeError;
    return prefs;
}
DWORD GetLastError(){return last;}
bool CreateDirectoryW(const wchar_t*,void*){last=ERROR_ALREADY_EXISTS;return false;}
HANDLE CreateFileW(const wchar_t* path,DWORD,DWORD,void*,DWORD,DWORD,void*) {
    assert(std::wstring(path)==L"owned-profile.lock");
    return 1;
}
bool CloseHandle(HANDLE handle){return handle==1;}
bool GetFileInformationByHandle(HANDLE handle,BY_HANDLE_FILE_INFORMATION* info){
    info->dwFileAttributes=0;
    return handle==1;
}

namespace fxfile::TEST_NAMESPACE {
std::wstring directory(){return L"owned-dir";}
std::wstring Store::privatePath(){return L"owned-profile";}
bool Store::loadFrom(std::wstring const&) noexcept {
    if(!canRead)return false;
    mItems.resize(1);
    mItems.front().name=L"loaded";
    return true;
}
SAVE_STUB
#include "production.inc"
}
int main(){
    fxfile::TEST_NAMESPACE::Store s;
    assert(s.load());
    assert(s.items().front().name==L"loaded");
    canRead=false;
    assert(!s.save()&&writes==0);
    assert(!s.load());
    const bool preserves=s.items().size()==1&&s.items().front().name==L"loaded";
    const bool wrote=s.save()||writes;
    if(!preserves)std::cerr<<"read failure erased existing choices\n";
    if(wrote)std::cerr<<"save overwrote an unreadable profile\n";
    if(!preserves||wrote)return 1;
    canRead=true;
    assert(!s.save()&&writes==0);
    assert(s.load()&&s.save()&&writes==1);
    prefs=INVALID_FILE_ATTRIBUTES;
    assert(s.load()&&s.items().empty());
    assert(s.save()&&writes==2);
    attributeError=5;
    assert(!s.save()&&writes==2);
    prefs=FILE_ATTRIBUTE_DIRECTORY;
    assert(!s.save()&&writes==2);
    prefs=FILE_ATTRIBUTE_REPARSE_POINT;
    assert(!s.save()&&writes==2);
    std::cout<<"PROFILE_PRESERVATION_PASS\n";
}
'''

def save_stub(method, item):
    return f'''
bool Store::{method}(std::wstring const& path,bool*,std::vector<{item}> const*) const noexcept {{
    assert(path==L"owned-profile");
    ++writes;
    return true;
}}
'''


def persistence_code(source, end_marker):
    check = source[source.index("bool profileMatches("):source.index("bool writeAtomic(")]
    start = source.index("bool Store::load() noexcept")
    return check + source[start:source.index(end_marker, start)]


class ProfilePreservationContracts(unittest.TestCase):
    def test_filter_profile_requires_terminated_rows_before_replacing_model_or_file(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        base=ROOT/"src/base/filter_rule_store"
        source=base.with_suffix(".cpp").read_text(encoding="utf-8")
        parser=source[source.index("bool Store::loadFrom("):source.index("bool Store::saveTo(")]
        persistence=persistence_code(source,"} // namespace fxfile::filterrules")
        prefix=PROBE[:PROBE.index("bool Store::loadFrom(")].replace(
            "#include <string>","#include <string>\n#include <sstream>\n#include <utility>")
        prefix=prefix.replace("TEST_NAMESPACE","filterrules").replace("static bool canRead=true;","")
        fixture=prefix+r"""
static std::string bytes;
bool readBytes(std::wstring const&,std::vector<unsigned char>& data){
    data.assign(bytes.begin(),bytes.end());
    return true;
}
bool utf8ToWide(std::string const& input,std::wstring& output){
    // Owned fixtures below are ASCII; isolate file I/O, not the record parser.
    output.assign(input.begin(),input.end());
    return true;
}
MutationResult Store::add(std::wstring name,std::wstring masks,int color,int icon) noexcept{
    mItems.push_back({std::move(name),std::move(masks),color,icon});
    return MutationResult::Applied;
}
""" + save_stub("writeTo","Rule") + parser + persistence + r"""
}
int main(){
    using namespace fxfile::filterrules;
    Store rules;
    const auto load=[&](const char* data){bytes=data;return rules.load();};
    assert(load("schema=1\r\nA\t*.txt\r\n"));
    assert(rules.items().size()==1 && rules.items().front().masks==L"*.txt");
    assert(!load("schema=1\r\nA\t*.txt\r\nB\t*.do"));
    assert(rules.items().size()==1 && rules.items().front().masks==L"*.txt");
    assert(!rules.save() && writes==0);
    assert(!load("schema=1"));
    assert(!load("schema=2\r\nA\t*.cpp\t2\t3"));
    assert(!load("schema=2\r\nA\t*.cpp\t2\t3\r"));
    assert(rules.items().front().masks==L"*.txt");
    assert(load("schema=2\nStyle\t*.cpp\t2\t3\n"));
    assert(rules.items().size()==1 && rules.items().front().color==2 && rules.items().front().icon==3);
    assert(rules.save() && writes==1);
    assert(load("schema=1\n") && rules.items().empty());
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-filter-terminated-") as directory:
            folder=Path(directory)
            shutil.copyfile(base.with_suffix(".h"),folder/"store.h")
            unit,exe=folder/"probe.cpp",folder/"probe.exe"
            unit.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  str(unit),"-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=folder,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_both_stores_preserve_unreadable_profiles(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        for stem, namespace, next_function, method, item in (
            ("filter_rule_store", "filterrules", "} // namespace fxfile::filterrules", "writeTo", "Rule"),
            ("bookmark_store", "bookmarks", "ImportResult Store::importLegacy", "saveToImpl", "Item"),
        ):
            with self.subTest(store=stem), tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp)
                base = ROOT / "src" / "base" / stem
                source = base.with_suffix(".cpp").read_text(encoding="utf-8-sig")
                (fixture / "production.inc").write_text(persistence_code(source, next_function),
                                                       encoding="utf-8")
                shutil.copyfile(base.with_suffix(".h"), fixture / "store.h")
                (fixture / "probe.cpp").write_text(
                    PROBE.replace("TEST_NAMESPACE", namespace).replace("SAVE_STUB", save_stub(method, item)),
                    encoding="utf-8")
                exe = fixture / "probe.exe"
                cc = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                     str(fixture / "probe.cpp"), "-o", str(exe)],
                                    text=True, capture_output=True, timeout=45)
                self.assertEqual(cc.returncode, 0, cc.stderr)
                run = subprocess.run([str(exe)], text=True, capture_output=True, timeout=15)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn("PROFILE_PRESERVATION_PASS", run.stdout)

if __name__ == "__main__":
    unittest.main()
