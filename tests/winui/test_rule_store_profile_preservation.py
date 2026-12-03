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
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0u;
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16, FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD ERROR_FILE_NOT_FOUND=2, ERROR_PATH_NOT_FOUND=3, ERROR_ALREADY_EXISTS=183;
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

namespace fxfile::TEST_NAMESPACE {
std::wstring directory(){return L"owned-dir";}
std::wstring Store::privatePath(){return L"owned-profile";}
bool Store::loadFrom(std::wstring const&) noexcept {
    if(!canRead)return false;
    mItems.resize(1);
    mItems.front().name=L"loaded";
    return true;
}
bool Store::saveTo(std::wstring const& p) const noexcept {
    assert(p==L"owned-profile");
    ++writes;
    return true;
}
#include "production.inc"
}
int main(){
    fxfile::TEST_NAMESPACE::Store s;
    assert(s.load());
    assert(s.items().front().name==L"loaded");
    canRead=false;
    assert(!s.load());
    const bool preserves=s.items().size()==1&&s.items().front().name==L"loaded";
    const bool wrote=s.save()||writes;
    if(!preserves)std::cerr<<"read failure erased existing choices\n";
    if(wrote)std::cerr<<"save overwrote an unreadable profile\n";
    if(!preserves||wrote)return 1;
    canRead=true;
    assert(s.save()&&writes==1);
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

class ProfilePreservationContracts(unittest.TestCase):
    def test_both_stores_preserve_unreadable_profiles(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        for stem, namespace, next_function in (
            ("filter_rule_store", "filterrules", "} // namespace fxfile::filterrules"),
            ("bookmark_store", "bookmarks", "ImportResult Store::importLegacy"),
        ):
            with self.subTest(store=stem), tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp)
                base = ROOT / "src" / "base" / stem
                source = base.with_suffix(".cpp").read_text(encoding="utf-8-sig")
                start = source.index("bool Store::load() noexcept")
                end = source.index(next_function, start)
                (fixture / "production.inc").write_text(source[start:end], encoding="utf-8")
                shutil.copyfile(base.with_suffix(".h"), fixture / "store.h")
                (fixture / "probe.cpp").write_text(
                    PROBE.replace("TEST_NAMESPACE", namespace), encoding="utf-8")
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
