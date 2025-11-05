# sample_dll

A minimal, safe C++ Windows DLL with two exports: `Add(int,int)` and `GetMessage(wchar_t*,int)`.

## Build (Visual Studio + CMake)
1. Open the "x64 Native Tools Command Prompt for VS".
2. Run:
   ```
   mkdir build && cd build
   cmake -G "Visual Studio 17 2022" -A x64 ..
   cmake --build . --config Release
   ```
3. The DLL will be at `build/Release/sample_dll.dll`.

## Use
- Include `include/sample.h` in your consumer project.
- Link with the import library produced alongside the DLL, or use `LoadLibrary`/`GetProcAddress` to call `Add` and `GetMessage`.
