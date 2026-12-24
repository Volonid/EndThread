#pragma once

#include <endstone/endstone.hpp>

#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <istream>
#include <map>
#include <optional>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

struct Message {
    endstone::UUID player;
    float x;
    float y;
    float z;
    float pitch;
    float yaw;
    bool received;
};

struct Neighbor {
    std::string host;
    int port;
    sockaddr_in link;
    int from;
    int to;
};

struct Arrival {
    Message place;
    int until;
    int waited;
};

struct Traveler {
    std::optional<endstone::Location> home;
    int waited;
    const Neighbor *server;
};

struct Step {
    const Neighbor *server = nullptr;
    std::optional<endstone::Location> place;
    bool offline = false;
};

class Land {
public:
    explicit Land(std::istream &file) : link(readAddress(file))
    {
        for (Neighbor neighbor; file >> neighbor.host >> neighbor.port;) {
            neighbor.link = readAddress(file);
            if (!(file >> neighbor.from >> neighbor.to) || neighbor.from >= neighbor.to) {
                throw std::runtime_error("land.txt has wrong land for " + neighbor.host);
            }
            neighbors_.push_back(neighbor);
        }
        if (!file.eof()) {
            throw std::runtime_error("land.txt has a wrong line");
        }
    }

    const Neighbor *owner(float x) const
    {
        return find([x](const auto &neighbor) { return x >= neighbor.from && x < neighbor.to; });
    }

    const Neighbor *at(const sockaddr_in &address) const
    {
        return find([&](const auto &neighbor) {
            return neighbor.link.sin_addr.s_addr == address.sin_addr.s_addr &&
                   neighbor.link.sin_port == address.sin_port;
        });
    }

    sockaddr_in link;

private:
    template <typename Test>
    const Neighbor *find(Test test) const
    {
        auto found = std::find_if(neighbors_.begin(), neighbors_.end(), test);
        return found == neighbors_.end() ? nullptr : &*found;
    }

    static sockaddr_in readAddress(std::istream &file)
    {
        std::string ip;
        int port = 0;
        file >> ip >> port;
        sockaddr_in address{};
        address.sin_family = AF_INET;
        address.sin_port = htons(port);
        if (port < 1 || port > 65535 || inet_pton(AF_INET, ip.c_str(), &address.sin_addr) != 1) {
            throw std::runtime_error("land.txt has a wrong address: " + ip);
        }
        return address;
    }

    std::vector<Neighbor> neighbors_;
};

class Link {
public:
    explicit Link(const sockaddr_in &address) : socket_(socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0))
    {
        if (bind(socket_, reinterpret_cast<const sockaddr *>(&address), sizeof(address))) {
            auto error = errno;
            close(socket_);
            throw std::system_error(error, std::generic_category(), "land.txt link");
        }
    }

    Link(const Link &) = delete;

    ~Link() { close(socket_); }

    void send(const Message &message, const sockaddr_in &to) const
    {
        sendto(socket_, &message, sizeof(message), 0, reinterpret_cast<const sockaddr *>(&to), sizeof(to));
    }

    std::optional<std::pair<Message, sockaddr_in>> receive() const
    {
        std::pair<Message, sockaddr_in> result{};
        auto &[message, sender] = result;
        ssize_t size;
        do {
            socklen_t length = sizeof(sender);
            size = recvfrom(socket_, &message, sizeof(message), 0, reinterpret_cast<sockaddr *>(&sender), &length);
            if (size == sizeof(message)) {
                return result;
            }
        } while (size >= 0);
        return std::nullopt;
    }

private:
    int socket_;
};

class Crossing {
public:
    Crossing(endstone::Dimension &overworld, std::istream &file) : overworld_(overworld), land_(file), link_(land_.link)
    {
    }

    const Neighbor *owner(const endstone::Dimension &dimension, float x) const
    {
        return &dimension == &overworld_ ? land_.owner(x) : nullptr;
    }

    void tick()
    {
        ++clock_;
        while (auto mail = link_.receive()) {
            read(mail->first, mail->second);
        }
        std::erase_if(arrivals_, [this](const auto &arrival) { return clock_ > arrival.second.until; });
    }

    Step step(const endstone::UUID &player, const endstone::Location &at, bool dead)
    {
        auto arrival = arrivals_.find(player);
        return arrival == arrivals_.end() ? follow(player, at, dead) : arrive(arrival, at);
    }

    void forget(const endstone::UUID &player) { travelers_.erase(player); }

private:
    void read(Message message, const sockaddr_in &sender)
    {
        if (!land_.at(sender)) {
            return;
        }
        if (!message.received) {
            arrivals_[message.player] = {message, clock_ + 600};
            message.received = true;
            link_.send(message, sender);
        }
        else if (auto traveler = travelers_.find(message.player);
                 traveler != travelers_.end() && traveler->second.waited && !traveler->second.server) {
            traveler->second = {.server = land_.at(sender)};
        }
    }

    Step arrive(std::map<endstone::UUID, Arrival>::iterator arrival, const endstone::Location &at)
    {
        auto &[place, until, waited] = arrival->second;
        if (waited && &at.getDimension() == &overworld_ && std::abs(at.getX() - place.x) < 2 &&
            std::abs(at.getZ() - place.z) < 2) {
            arrivals_.erase(arrival);
            return {};
        }
        if (waited++ % 20) {
            return {};
        }
        return {.place = endstone::Location(overworld_, place.x, place.y, place.z, place.pitch, place.yaw)};
    }

    Step follow(const endstone::UUID &player, const endstone::Location &at, bool dead)
    {
        auto &traveler = travelers_[player];
        if (const auto *server = traveler.server) {
            if (traveler.waited++ == 0) {
                return {.server = server};
            }
            if (traveler.waited > 200) {
                traveler = {};
            }
            return {};
        }
        const auto *neighbor = owner(at.getDimension(), at.getX());
        if (!neighbor || land_.owner(at.getX() - 1) != neighbor || land_.owner(at.getX() + 1) != neighbor || dead) {
            traveler = {at};
            return {};
        }
        if (++traveler.waited < 40) {
            link_.send({player, at.getX(), at.getY(), at.getZ(), at.getPitch(), at.getYaw()}, neighbor->link);
            return {};
        }
        traveler.waited = 0;
        return {.place = traveler.home, .offline = true};
    }

    endstone::Dimension &overworld_;
    Land land_;
    Link link_;
    std::map<endstone::UUID, Traveler> travelers_;
    std::map<endstone::UUID, Arrival> arrivals_;
    int clock_ = 0;
};
