cmake_minimum_required(VERSION 3.15)
project(sample_dll VERSION 1.0.0 LANGUAGES CXX)

add_library(sample_dll SHARED
    src/dllmain.cpp
    src/sample.cpp
)

target_include_directories(sample_dll PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_features(sample_dll PRIVATE cxx_std_17)
target_compile_definitions(sample_dll PRIVATE SAMPLE_DLL_EXPORTS)

set_target_properties(sample_dll PROPERTIES OUTPUT_NAME "sample_dll")
