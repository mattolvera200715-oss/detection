#define SAMPLE_DLL_EXPORTS
#include "sample.h"
#include <cwchar>

int Add(int a, int b) {
    return a + b;
}

void GetMessage(wchar_t* buffer, int buffer_len) {
    if (!buffer || buffer_len <= 0) return;
    const wchar_t* msg = L"Hello from sample_dll!";
    wcsncpy_s(buffer, buffer_len, msg, _TRUNCATE);
}
