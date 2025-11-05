#pragma once

#ifdef __cplusplus
extern "C" {
#endif

#ifdef SAMPLE_DLL_EXPORTS
#define SAMPLE_API __declspec(dllexport)
#else
#define SAMPLE_API __declspec(dllimport)
#endif

SAMPLE_API int Add(int a, int b);
SAMPLE_API void GetMessage(wchar_t* buffer, int buffer_len);

#ifdef __cplusplus
}
#endif
