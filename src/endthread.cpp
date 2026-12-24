#include <endstone/endstone.hpp>

#include <link.h>
#include <sys/mman.h>

#include <shared_mutex>
#include <system_error>

using Build = void *(*)(void *, char *, void *, void *, void *, void *, void *);
using Load = bool (*)(void *, char *);

Build build_village;
Load load_piece;
thread_local bool building;

void *buildVillage(void *result, char *village, void *dimension, void *biomes, void *random, void *chunk, void *heights)
{
    struct Relock {
        std::shared_mutex &list;
        ~Relock()
        {
            building = false;
            list.lock();
        }
    } relock{*reinterpret_cast<std::shared_mutex *>(village + 0x60)};
    relock.list.unlock();
    building = true;
    return build_village(result, village, dimension, biomes, random, chunk, heights);
}

bool loadPiece(void *manager, char *piece)
{
    auto &size = *reinterpret_cast<int *>(piece + 0x30);
    if (building && size) {
        return true;
    }
    auto loaded = load_piece(manager, piece);
    if (building && !loaded) {
        size = 0;
    }
    return loaded;
}

template <typename Function>
void swapEntry(Function *entry, Function function)
{
    auto *page = reinterpret_cast<void *>(reinterpret_cast<uintptr_t>(entry) & -4096);
    if (mprotect(page, 4096, PROT_READ | PROT_WRITE)) {
        throw std::system_error(errno, std::generic_category(), "mprotect");
    }
    *entry = function;
    mprotect(page, 4096, PROT_READ);
}

class EndThread : public endstone::Plugin {
public:
    void onEnable() override
    {
        if (build_village) {
            return;
        }
        auto server = _r_debug.r_map->l_addr;
        auto build = reinterpret_cast<Build>(server + 0x42ff790);
        auto load = reinterpret_cast<Load>(server + 0xd603bb0);
        auto *build_entry = reinterpret_cast<Build *>(server + 0xf909228);
        auto *load_entry = reinterpret_cast<Load *>(server + 0xfd2c338);
        if (getServer().getMinecraftVersion() != "26.71" || *build_entry != build || *load_entry != load) {
            getLogger().error("Requires Minecraft 1.26.71.1");
            return;
        }
        load_piece = load;
        swapEntry(load_entry, loadPiece);
        build_village = build;
        swapEntry(build_entry, buildVillage);
    }
};

ENDSTONE_PLUGIN("endthread", "0.1.0", EndThread) {}
