#include "crossing.h"

#include <cstdlib>
#include <sstream>

const std::string WEST =
    "127.0.0.1 47101\n10.0.0.2 19142 127.0.0.1 47102 0 1000\n10.0.0.3 19152 127.0.0.1 47103 1000 2000";
const std::string EAST = "127.0.0.1 47102\n10.0.0.1 19132 127.0.0.1 47101 -1000 0";
const endstone::UUID ANN{{7}};

alignas(endstone::Dimension) char worlds[2][sizeof(endstone::Dimension)];
auto &overworld = reinterpret_cast<endstone::Dimension &>(worlds[0]);
auto &nether = reinterpret_cast<endstone::Dimension &>(worlds[1]);

void check(bool passed, int line = __builtin_LINE())
{
    if (!passed) {
        std::fprintf(stderr, "failed in line %d\n", line);
        std::exit(1);
    }
}

Land read(const std::string &text)
{
    std::istringstream file(text);
    return Land(file);
}

struct Server {
    explicit Server(const std::string &land) : file(land), crossing(overworld, file) {}

    Step walk(float x, bool dead = false, endstone::Dimension &world = overworld)
    {
        crossing.tick();
        return crossing.step(ANN, {world, x, -60.0F, 9.0F, 10, 20}, dead);
    }

    bool rests(float x, int ticks = 1, bool dead = false, endstone::Dimension &world = overworld)
    {
        while (ticks--) {
            auto step = walk(x, dead, world);
            if (step.server || step.place || step.offline) {
                return false;
            }
        }
        return true;
    }

    std::istringstream file;
    Crossing crossing;
};

template <typename Error>
void refuse(const std::string &text)
{
    try {
        Link link(read(text).link);
        check(false);
    }
    catch (const Error &) {
    }
}

void testFile()
{
    auto west = read(WEST);
    check(!west.owner(-0.5F) && !west.owner(2000));
    check(west.owner(0)->port == 19142 && west.owner(999.9F)->port == 19142 && west.owner(1000)->port == 19152);
    Link busy(west.link);
    refuse<std::system_error>(WEST);
    refuse<std::runtime_error>("");
    refuse<std::runtime_error>("nowhere 47104");
    refuse<std::runtime_error>("127.0.0.1 99999");
    refuse<std::runtime_error>("127.0.0.1 47104\n10.0.0.2 19142 127.0.0.1 47102 5 5");
    refuse<std::runtime_error>("127.0.0.1 47104\n10.0.0.2 19142 127.0.0.1 47102 5");
    refuse<std::runtime_error>("127.0.0.1 47104\n10.0.0.2 door 127.0.0.1 47102 5 6");
}

void testLink()
{
    auto to = read(EAST).link;
    Link link(to);
    check(!link.receive());
    auto junk = socket(AF_INET, SOCK_DGRAM, 0);
    sendto(junk, "junk", 4, 0, reinterpret_cast<const sockaddr *>(&to), sizeof(to));
    close(junk);
    link.send({ANN, 1.5F}, to);
    auto [message, sender] = link.receive().value();
    check(message.player == ANN && message.x == 1.5F && sender.sin_port == to.sin_port && !link.receive());
}

void testCrossing()
{
    Server west(WEST);
    Server east(EAST);
    check(west.rests(-5) && west.rests(0.5F, 50) && west.rests(1.5F));
    east.crossing.tick();
    auto step = west.walk(2);
    check(step.server->host == "10.0.0.2" && step.server->port == 19142 && !step.place && !step.offline);
    check(west.rests(2, 200));

    auto place = east.walk(700).place.value();
    check(&place.getDimension() == &overworld && place.getX() == 1.5F && place.getY() == -60 && place.getZ() == 9);
    check(place.getPitch() == 10 && place.getYaw() == 20);
    check(east.rests(700, 19) && east.walk(700).place);
    check(east.rests(1.5F, 19, false, nether) && east.walk(1.5F, false, nether).place);
    check(east.rests(1.5F) && east.rests(700, 50));
}

void testArrivalNearOldPlace()
{
    Server west(WEST);
    Server east(EAST);
    west.walk(1.5F);
    east.crossing.tick();
    check(east.walk(1.5F).place && !east.crossing.step(ANN, {overworld, 1.5F, -60.0F, 300.0F}, false).place);
    check(east.rests(700, 18) && east.walk(700).place && east.rests(1.5F, 50));
}

void testNobodyComes()
{
    Server west(WEST);
    Server east(EAST);
    west.walk(1.5F);
    east.crossing.tick();
    for (int tick = 0; tick < 601; ++tick) {
        east.crossing.tick();
    }
    check(east.rests(700));
}

void testOffline()
{
    Server west(WEST);
    check(west.rests(5, 39));
    auto step = west.walk(5);
    check(step.offline && !step.place && !step.server);
    check(west.rests(-3) && west.rests(5, 39));
    step = west.walk(5);
    check(step.offline && step.place->getX() == -3);
    Server east(EAST);
    check(west.rests(5));
    east.crossing.tick();
    check(west.walk(5).server);
}

void testChangedMind()
{
    Server west(WEST);
    Server east(EAST);
    west.walk(1.5F);
    check(west.rests(-3));
    east.crossing.tick();
    check(west.rests(-3) && west.rests(1.5F));

    west.crossing.forget(ANN);
    east.crossing.tick();
    check(west.rests(-3));
}

void testAnswerTwice()
{
    Server west(WEST);
    Link east(read(EAST).link);
    west.walk(5);
    east.send({.player = ANN, .received = true}, read(WEST).link);
    check(west.walk(5).server);
    east.send({.player = ANN, .received = true}, read(WEST).link);
    check(west.rests(5));
}

void testStays()
{
    Server west(WEST);
    Server east(EAST);
    west.walk(5);
    east.crossing.tick();
    check(west.walk(5).server && west.rests(5, 200) && west.rests(5));
    east.crossing.tick();
    check(west.walk(5).server);
}

void testWhoMayCross()
{
    Server west(WEST);
    Server east(EAST);
    check(west.rests(5, 50, true) && west.rests(5, 50, false, nether) && west.rests(999.5F, 50));
    east.crossing.tick();
    check(west.rests(5));
    Server third("127.0.0.1 47103\n10.0.0.1 19132 127.0.0.1 47101 -1000 0");
    west.walk(1001.5F);
    third.crossing.tick();
    check(west.walk(1001.5F).server->port == 19152);

    check(west.crossing.owner(overworld, 5)->port == 19142);
    check(!west.crossing.owner(overworld, -5) && !west.crossing.owner(nether, 5));
}

void testStrangers()
{
    Server west(WEST);
    Server east(EAST);
    Link stranger(read("127.0.0.1 47109").link);
    stranger.send({ANN, 1.5F}, read(EAST).link);
    check(east.rests(700));
    west.walk(1.5F);
    stranger.send({.player = ANN, .received = true}, read(WEST).link);
    check(west.rests(1.5F));
}

int main()
{
    testFile();
    testLink();
    testCrossing();
    testArrivalNearOldPlace();
    testNobodyComes();
    testOffline();
    testChangedMind();
    testAnswerTwice();
    testStays();
    testWhoMayCross();
    testStrangers();
}
