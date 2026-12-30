"""Parse LoadOnce on the real gfx1151 Clang target, without a ROCm SDK."""
import ctypes as c
from ctypes.util import find_library
from pathlib import Path
import runpy
import tempfile

PATCH = Path(__file__).resolve().parents[2] / "native83" / "memory.py"
PRELUDE = """#define __device__
#define __forceinline__ inline
namespace std {
using uint32_t = unsigned;
template<class T> constexpr bool is_trivially_copyable_v = __is_trivially_copyable(T);
}
#if !__has_builtin(__builtin_nontemporal_load) || !defined(__gfx1151__)
#error incorrect target or builtin
#endif
"""
CALLS = """
using namespace gufo::models::nemochonk::hipk;
struct alignas(16) Q { int x,y,z,w; };
struct alignas(8) B { int x,y; };
Q q(Q* p) { return LoadOnce(p); }
B b(B* p) { return LoadOnce(p); }
unsigned u(unsigned* p) { return LoadOnce(p); }
"""


class String(c.Structure):
    _fields_ = [("data", c.c_void_p), ("flags", c.c_uint)]


def check():
    library = find_library("clang-19")
    if not library:
        raise SystemExit("libclang-19 required for this frontend check")
    lib = c.CDLL(library)
    ptr, chars, integer = c.c_void_p, c.c_char_p, c.c_int

    def api(name, result, *args):
        method = getattr(lib, "clang_" + name)
        method.restype, method.argtypes = result, list(args)
        return method

    args = [b"-std=c++20", b"--target=amdgcn-amd-amdhsa", b"-mcpu=gfx1151",
            b"-nogpulib", b"-D__HIP_DEVICE_COMPILE__", b"-Werror"]
    load = runpy.run_path(str(PATCH))["LOAD"]
    body = "\n".join(line for line in load.splitlines() if not line.startswith(("#include", "#pragma")))
    index = api("createIndex", ptr, integer, integer)(0, 0)
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "probe.cpp"
        source.write_text(PRELUDE + body + CALLS)
        parse = api("parseTranslationUnit", ptr, ptr, chars, c.POINTER(chars), integer, ptr, integer, integer)
        unit = parse(index, str(source).encode(), (chars * len(args))(*args), len(args), None, 0, 0)
        if not unit:
            raise SystemExit("Clang failed to create a translation unit")
        count = api("getNumDiagnostics", integer, ptr)(unit)
        for i in range(count):
            diag = api("getDiagnostic", ptr, ptr, integer)(unit, i)
            message = api("formatDiagnostic", String, ptr, integer)(diag, 3)
            print(api("getCString", chars, String)(message).decode())
            api("disposeString", None, String)(message)
            api("disposeDiagnostic", None, ptr)(diag)
        api("disposeTranslationUnit", None, ptr)(unit)
        api("disposeIndex", None, ptr)(index)
    if count:
        raise SystemExit("unexpected clang diagnostics")
    print("G83 LoadOnce: libclang-19 gfx1151 frontend passed (4, 8, 16 bytes)")


if __name__ == "__main__":
    check()
