// Windows x64, compile with /std:c++17 /EHsc /MT. Keep the port in Studio's child.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commdlg.h>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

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
