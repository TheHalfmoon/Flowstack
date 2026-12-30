// Native Windows launcher. The installed Python runtime is addressed by absolute path.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>
#include <vector>

static std::wstring quote(const std::wstring& value) {
    std::wstring encoded = L"\"";
    size_t slashes = 0;
    for (wchar_t c : value) {
        if (c == L'\\') { ++slashes; continue; }
        if (c == L'"') encoded.append(slashes + 1, L'\\');
        encoded.append(slashes, L'\\');
        encoded += c;
        slashes = 0;
    }
    return encoded + std::wstring(slashes * 2, L'\\') + L"\"";
}

int wmain(int argc, wchar_t** argv) {
    wchar_t path[32768];
    DWORD n = GetModuleFileNameW(nullptr, path, 32768);
    if (!n || n >= 32768) return 2;
    std::wstring self(path, n);
    auto split = self.rfind(L'\\') + 1;
    auto folder = self.substr(0, split);
    auto name = self.substr(split);
#ifdef WINDOW
    std::wstring python = folder + L"runtime\\pythonw.exe";
    std::wstring cmd = quote(python) + L" -B -I -X utf8 " + quote(folder + L"desktop.py");
#else
    std::wstring python = folder + L"runtime\\python.exe";
    bool cli = _wcsicmp(name.c_str(), L"Flowstack-CLI.exe")==0;
    bool stdio = _wcsicmp(name.c_str(), L"Flowstack-MCP.exe")==0;
    std::wstring cmd = quote(python) + L" -B -I -X utf8 " + quote(folder + (cli ? L"cli.py" : L"app.py"));
    if (stdio) cmd += L" --stdio";
#endif
    for (int i = 1; i < argc; ++i) cmd += L" " + quote(argv[i]);
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(python.c_str(), cmd.data(), nullptr, nullptr, TRUE, 0,
                        nullptr, nullptr, &startup, &process)) {
#ifdef WINDOW
        MessageBoxW(nullptr,L"The bundled Python runtime could not start. Extract the complete archive.",
                    L"Flowstack",MB_ICONERROR | MB_OK);
#endif
        return 3;
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD status = 4;
    GetExitCodeProcess(process.hProcess, &status);
    CloseHandle(process.hProcess);
    return int(status);
}
