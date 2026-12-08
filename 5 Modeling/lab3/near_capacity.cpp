// Independent, single-threaded replications for the common-rate near-capacity comparison.
#include <array>
#include <cmath>
#include <cstdint>
#include <deque>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <string_view>

namespace {
constexpr double infinity = std::numeric_limits<double>::infinity();
constexpr double arrival_rate = 0.019898303;
constexpr int warmup = 200000;
constexpr int measured = 800000;
constexpr int repetitions = 16;
constexpr std::array<int, 5> server_node{0, 1, 1, 2, 3};
constexpr std::array<int, 4> first_server{0, 1, 3, 4};
constexpr std::array<int, 4> server_count{1, 2, 1, 1};
constexpr std::array<double, 4> service_mean{10, 12, 15.5, 25};

enum class Law { exponential, erlang, hyperexponential };

class Stream {
public:
    explicit Stream(std::uint64_t seed) : engine_(seed) {}

    double uniform() {
        return (static_cast<double>(engine_() >> 12) + 0.5) / 4503599627370496.0;
    }

    double exponential(double average) {
        return -average * std::log(uniform());
    }

private:
    std::mt19937_64 engine_;
};

struct Service {
    double end = infinity;
    double entry = 0;
};

struct Result {
    double mean_time;
    double throughput;
};

Result simulate(Law law, std::uint64_t seed) {
    Stream input(seed + 1), routing(seed + 2);
    std::array<Stream, 4> service{Stream(seed+3), Stream(seed+4), Stream(seed+5), Stream(seed+6)};
    std::array<std::deque<double>, 4> queues;
    std::array<Service, 5> servers;
    double next_arrival = input.exponential(1 / arrival_rate);
    double start_time = 0;
    double sum_time = 0;
    int outputs = 0;

    auto draw = [&](int node) {
        Stream& source = service[node];
        const double mean = service_mean[node];
        if (node != 2 || law == Law::exponential) return source.exponential(mean);
        if (law == Law::erlang) {
            const double first = source.exponential(mean / 2);
            return first + source.exponential(mean / 2);
        }
        const double probability = (1 + std::sqrt(3.0 / 5.0)) / 2;
        const double weight = source.uniform() < probability ? probability : 1 - probability;
        return source.exponential(mean / (2 * weight));
    };

    auto start = [&](int server, double time, double entry) {
        servers[server] = {time + draw(server_node[server]), entry};
    };

    auto admit = [&](int node, double time, double entry) {
        const int last = first_server[node] + server_count[node];
        for (int server = first_server[node]; server < last; ++server) {
            if (servers[server].end == infinity) {
                start(server, time, entry);
                return;
            }
        }
        queues[node].push_back(entry);
    };

    while (true) {
        double time = next_arrival;
        int finished = -1;
        for (int server = 0; server < static_cast<int>(servers.size()); ++server) {
            if (servers[server].end <= time && servers[server].end < infinity) {
                time = servers[server].end;
                finished = server;
            }
        }
        if (finished < 0) {
            admit(0, time, time);
            next_arrival += input.exponential(1 / arrival_rate);
            continue;
        }
        const int node = server_node[finished];
        const double entry = servers[finished].entry;
        if (queues[node].empty()) {
            servers[finished].end = infinity;
        } else {
            start(finished, time, queues[node].front());
            queues[node].pop_front();
        }
        if (node != 0) {
            admit(0, time, entry);
            continue;
        }
        const double route = routing.uniform();
        if (route >= 0.2) {
            admit(route < 0.7 ? 1 : route < 0.8 ? 2 : 3, time, entry);
            continue;
        }
        ++outputs;
        if (outputs == warmup) start_time = time;
        if (outputs > warmup) sum_time += time - entry;
        if (outputs == warmup + measured) return {sum_time / measured, measured / (time - start_time)};
    }
}
} // namespace

int main() {
    const std::array cases{Law::exponential, Law::erlang, Law::hyperexponential};
    const std::array<std::string_view, 3> labels{"exp", "erlang", "h2"};
    std::cout << "law,replicate,rate,warmup,count,mean_sojourn,throughput\n" << std::setprecision(12);
    for (std::size_t index = 0; index < cases.size(); ++index) {
        for (int repetition = 0; repetition < repetitions; ++repetition) {
            const Result result = simulate(cases[index], 20481205ULL + (index * repetitions + repetition) * 3671);
            std::cout << labels[index] << ',' << repetition + 1 << ',' << arrival_rate << ','
                      << warmup << ',' << measured << ',' << result.mean_time << ',' << result.throughput << std::endl;
        }
    }
}
