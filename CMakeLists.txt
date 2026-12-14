cmake_minimum_required(VERSION 3.20)
project(srvpro_ftd LANGUAGES CXX)
include(native/engine.cmake)
option(BUILD_TESTING "Build the headless replay and card audit tool" ON)
if(BUILD_TESTING)
    include(CheckCXXSourceCompiles)
    include(CMakePushCheckState)
    cmake_push_check_state(RESET)
    set(CMAKE_REQUIRED_LIBRARIES LibLZMA::LibLZMA Threads::Threads)
    check_cxx_source_compiles([=[
        #include <lzma.h>
        int main() {
            lzma_options_lzma opts{};
            lzma_set_ext_size(opts, 1);
            opts.ext_flags = LZMA_LZMA1EXT_ALLOW_EOPM;
            return lzma_filter_encoder_is_supported(LZMA_FILTER_LZMA1EXT) ? 0 : 1;
        }
    ]=] HAVE_LZMA1EXT)
    cmake_pop_check_state()
    if(HAVE_LZMA1EXT)
        add_executable(check-core tests/check-core.cpp)
        target_link_libraries(check-core PRIVATE engine LibLZMA::LibLZMA)
    else()
        message(WARNING "liblzma lacks LZMA1EXT. Building ygopro without check-core; use native/build.sh for full replay verification.")
    endif()
endif()
