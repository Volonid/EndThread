#include "endthread.cpp"

#include <cstdlib>
#include <stdexcept>
#include <thread>

alignas(std::shared_mutex) char village[0x60 + sizeof(std::shared_mutex)];
auto &list = *new (village + 0x60) std::shared_mutex;
alignas(int) char piece[0x34];
auto &size = *reinterpret_cast<int *>(piece + 0x30);

void check(bool passed)
{
    if (!passed) {
        std::abort();
    }
}

void checkLoad(bool skips)
{
    size = 5;
    check(loadPiece(nullptr, piece) == skips);
    check(size == (skips ? 5 : 7));
}

int main()
{
    int result;
    list.lock();
    load_piece = [](void *, char *) {
        size = 7;
        return false;
    };

    build_village = [](void *out, char *, void *, void *, void *, void *, void *) {
        check(list.try_lock_shared());
        list.unlock_shared();
        checkLoad(true);
        std::thread(checkLoad, false).join();
        size = 0;
        check(!loadPiece(nullptr, piece));
        check(size == 0);
        return out;
    };
    check(buildVillage(&result, village, nullptr, nullptr, nullptr, nullptr, nullptr) == &result);
    check(!list.try_lock_shared());
    checkLoad(false);

    build_village = [](void *, char *, void *, void *, void *, void *, void *) -> void * {
        throw std::runtime_error("failed");
    };
    try {
        buildVillage(&result, village, nullptr, nullptr, nullptr, nullptr, nullptr);
        check(false);
    }
    catch (const std::runtime_error &) {
        check(!list.try_lock_shared());
        checkLoad(false);
    }
}
