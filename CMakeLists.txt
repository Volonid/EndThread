cmake_minimum_required(VERSION 3.15)

project(endthread CXX)

include(FetchContent)
FetchContent_Declare(
    endstone
    GIT_REPOSITORY https://github.com/EndstoneMC/endstone.git
    GIT_TAG v0.11.18
    GIT_SHALLOW TRUE
)
FetchContent_MakeAvailable(endstone)

endstone_add_plugin(endthread src/endthread.cpp)
target_link_options(endthread PRIVATE -Wl,-z,nodelete)

enable_testing()
add_executable(test_endthread src/test_endthread.cpp)
target_link_libraries(test_endthread PRIVATE endstone::endstone)
add_test(NAME endthread COMMAND test_endthread)

add_executable(test_crossing src/test_crossing.cpp)
target_link_libraries(test_crossing PRIVATE endstone::endstone)
add_test(NAME crossing COMMAND test_crossing)
