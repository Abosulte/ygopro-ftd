cmake_minimum_required(VERSION 3.20)
project(srvpro_ftd LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(SQLite3 REQUIRED)
if(TARGET SQLite3::SQLite3)
    set(SQLITE_TARGET SQLite3::SQLite3)
else()
    set(SQLITE_TARGET SQLite::SQLite3)
endif()
find_package(Threads REQUIRED)
find_library(EVENT event REQUIRED)
find_package(LibLZMA REQUIRED)
find_path(EVENT_INCLUDE event2/event.h REQUIRED)

# Mirror the server branch's non-ZIP target and its Lua C++ exception ABI.
set(gframe "${YGOPRO}/gframe")
file(GLOB core_src "${YGOPRO}/ocgcore/*.cpp")
file(GLOB lua_src "${LUA}/src/*.c")
list(FILTER lua_src EXCLUDE REGEX "/(lua|luac|linit|onelua)\\.c$")
set_source_files_properties(${lua_src} PROPERTIES LANGUAGE CXX)
add_library(engine STATIC ${core_src} ${lua_src}
    ${gframe}/data_manager.cpp ${gframe}/file_system.cpp)
target_include_directories(engine PUBLIC ${YGOPRO}/ocgcore ${LUA}/src ${gframe} ${EVENT_INCLUDE})
target_compile_definitions(engine PUBLIC YGOPRO_SERVER_MODE)
target_compile_options(engine PUBLIC -fno-strict-aliasing)
target_link_libraries(engine PUBLIC ${SQLITE_TARGET} Threads::Threads ${CMAKE_DL_LIBS})

add_executable(ygopro ${gframe}/gframe.cpp ${gframe}/game.cpp
    ${gframe}/deck_manager.cpp ${gframe}/replay.cpp ${gframe}/netserver.cpp
    ${gframe}/single_duel.cpp ${gframe}/tag_duel.cpp)
target_link_libraries(ygopro PRIVATE engine ${EVENT} LibLZMA::LibLZMA)
if(WIN32)
    target_compile_definitions(engine PUBLIC WIN32_LEAN_AND_MEAN NOMINMAX UNICODE _UNICODE)
    target_link_libraries(ygopro PRIVATE ws2_32 iphlpapi winmm)
    target_link_options(ygopro PRIVATE -municode)
else()
    find_library(EVENT_THREADS event_pthreads REQUIRED)
    target_compile_definitions(engine PRIVATE LUA_USE_LINUX)
    target_link_libraries(ygopro PRIVATE ${EVENT_THREADS})
endif()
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
