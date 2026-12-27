// Windows x64, compile with /std:c++17 /EHsc /MT. Keep the port in Studio's child.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commdlg.h>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

// @span84 begin
#include <cstddef>
#include <emmintrin.h>

#if defined(_WIN32)
#define OG84_EXPORT __declspec(dllexport)
#else
#define OG84_EXPORT
#endif

// Only immutable bytes owned by this invocation. No Python objects, no
// allocation and no overread at either end. Signed compare excludes 128..255.
extern "C" OG84_EXPORT int OwnGufoAscii84(const unsigned char* text, std::size_t size,
                                          std::size_t begin, std::size_t end) noexcept {
    if (!text || begin >= end || end > size || size > (128u << 20)) return 0;
    const auto minimum = _mm_set1_epi8(32);
    const auto escape = _mm_set1_epi8(92);
    const auto quote = _mm_set1_epi8(34);
    const auto bad = [&](const unsigned char* p) {
        const auto v = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p));
        return _mm_or_si128(_mm_cmplt_epi8(v, minimum),
                            _mm_or_si128(_mm_cmpeq_epi8(v, escape), _mm_cmpeq_epi8(v, quote)));
    };
    for (; end - begin >= 64; begin += 64) {
        const auto* p = text + begin;
        const auto lo = _mm_or_si128(bad(p),bad(p+16));
        const auto hi = _mm_or_si128(bad(p+32),bad(p+48));
        if (_mm_movemask_epi8(_mm_or_si128(lo,hi))) return 0;
    }
    for (; end - begin >= 16; begin += 16)
        if (_mm_movemask_epi8(bad(text+begin))) return 0;
    for (; begin < end; ++begin) {
        const unsigned char v = text[begin];
        if (v < 32 || v >= 128 || v == 92 || v == 34) return 0;
    }
    return 1;
}
#undef OG84_EXPORT
// @span84 end

int wmain(int argc, wchar_t **argv) {
    namespace fs = std::filesystem;
    wchar_t image[32768] = {};
    auto n = GetModuleFileNameW(nullptr, image, 32768);
    if (!n || n >= 32768) return 2;
    fs::path home = fs::path(image).parent_path();
    const bool direct = !_wcsicmp(fs::path(image).filename().c_str(), L"Gufo-Direct.exe");
#ifdef TEST_CHILD
    home = home.parent_path();
    const wchar_t *script = L"fake_backend.py";
#else
    const wchar_t *script = L"bridge.py";
#endif
    const auto runtime = home / "runtime";
    std::vector<std::wstring> values{image, L"-I", L"-B", L"-u", L"-X", L"utf8", (runtime / script).wstring()};
    if (direct) {
        values.emplace_back(L"--direct");
        if (argc == 1) {
            wchar_t name[32768] = {};
            OPENFILENAMEW dialog = {};
            dialog.lStructSize = sizeof(dialog);
            dialog.lpstrFile = name;
            dialog.nMaxFile = 32768;
            dialog.lpstrFilter = L"Gufo GGUF (first part)\0*-00001-of-*.gguf\0\0";
            dialog.lpstrTitle = L"Gufo Direct - Nano / Flash-Next / Qwen4";
            dialog.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR | OFN_EXPLORER;
            if (!GetOpenFileNameW(&dialog)) return CommDlgExtendedError() ? 2 : 0;
            values.emplace_back(L"-m");
            values.emplace_back(name);
        }
    }
    for (int i=1; i<argc; ++i) values.emplace_back(argv[i]);
    std::vector<wchar_t*> av;
    for (auto &value : values) av.push_back(value.data());
    av.push_back(nullptr);
    if (!SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_USER_DIRS)
        || !AddDllDirectory(runtime.c_str())) return 3;
    auto dll = LoadLibraryExW((runtime / "python314.dll").c_str(), nullptr,
                               LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!dll) { std::cerr << "OwnGufo missing Python runtime\n"; return 4; }
    auto run = reinterpret_cast<int (*)(int,wchar_t**)>(GetProcAddress(dll, "Py_Main"));
    if (!run) return 5;
    int rc = run(static_cast<int>(values.size()), av.data());
    if (rc && argc == 1 && direct) {
        std::wcerr << L"Gufo stopped. Press Enter to close.\n";
        std::wcin.get();
    }
    return rc;
}
