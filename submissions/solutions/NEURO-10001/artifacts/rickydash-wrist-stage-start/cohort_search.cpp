// Exact meet-in-the-middle search for complete subject groups with given margins.
// A 64-bit additive fingerprint indexes candidates. Every hit is tested in integers.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <unordered_map>
#include <vector>

using Key = std::uint64_t;
using Mask = std::uint32_t;
using Totals = std::array<int, 5>; // recordings, wake, light, deep, REM

struct Person {
    Totals totals{};
    int changed_nights{}, exposed_epochs{};
    Key key{};
};

Key fingerprint(const Totals& totals) {
    const std::array<Key, 5> coef{1000000007ULL, 7046029254386353131ULL, 32416190071ULL,
                                  11400714819323198485ULL, 67280421310721ULL};
    Key value = 0;
    for (size_t i = 0; i < totals.size(); ++i)
        value += coef[i] * static_cast<Key>(totals[i]);
    return value;
}

std::uint64_t choose(int n, int k) {
    if (k < 0 || k > n) return 0;
    std::uint64_t answer = 1;
    for (int i = 1; i <= k; ++i)
        answer = answer * (n - i + 1) / i;
    return answer;
}

template <typename Emit>
void enumerate(const std::vector<Person>& group, int start, int remaining, Key key,
               Mask mask, const Emit& emit) {
    if (remaining == 0) {
        emit(key, mask);
        return;
    }
    for (int i = start; i + remaining <= static_cast<int>(group.size()); ++i)
        enumerate(group, i + 1, remaining - 1, key + group[i].key, mask | (Mask(1) << i), emit);
}

struct Results {
    int matches{}, min_nights{10000}, max_nights{}, min_epochs{1000000}, max_epochs{};
    void record(const std::vector<Person>& a, Mask a_mask, const std::vector<Person>& b,
                Mask b_mask, const Totals& target) {
        Totals sum{};
        int nights = 0, epochs = 0;
        auto add = [&](const std::vector<Person>& group, Mask mask) {
            for (size_t i = 0; i < group.size(); ++i) {
                if (!(mask & (Mask(1) << i))) continue;
                for (size_t t = 0; t < sum.size(); ++t) sum[t] += group[i].totals[t];
                nights += group[i].changed_nights;
                epochs += group[i].exposed_epochs;
            }
        };
        add(a, a_mask);
        add(b, b_mask);
        if (sum != target) return;
        ++matches;
        min_nights = std::min(min_nights, nights);
        max_nights = std::max(max_nights, nights);
        min_epochs = std::min(min_epochs, epochs);
        max_epochs = std::max(max_epochs, epochs);
    }
};

int main() {
    int n, group_size;
    Totals target{};
    if (!(std::cin >> n >> group_size) || n < 1 || n > 60 || group_size < 1 || group_size > n) return 1;
    for (int& x : target) if (!(std::cin >> x)) return 1;
    std::vector<Person> people(n);
    for (Person& p : people) {
        for (int& x : p.totals) if (!(std::cin >> x)) return 1;
        if (!(std::cin >> p.changed_nights >> p.exposed_epochs)) return 1;
        p.key = fingerprint(p.totals);
    }
    const auto mid = people.begin() + n / 2;
    const std::vector<Person> left(people.begin(), mid), right(mid, people.end());
    const Key goal = fingerprint(target);
    Results results;
    for (int k = 0; k <= group_size; ++k) {
        if (k > static_cast<int>(left.size()) || group_size - k > static_cast<int>(right.size())) continue;
        bool left_smaller = choose(left.size(), k) <= choose(right.size(), group_size - k);
        const auto& small = left_smaller ? left : right;
        const auto& large = left_smaller ? right : left;
        int n_small = left_smaller ? k : group_size - k;
        std::unordered_multimap<Key, Mask> saved;
        saved.reserve(choose(small.size(), n_small));
        enumerate(small, 0, n_small, 0, 0, [&](Key key, Mask mask) { saved.emplace(key, mask); });
        enumerate(large, 0, group_size - n_small, 0, 0, [&](Key key, Mask mask) {
            const auto range = saved.equal_range(goal - key);
            for (auto hit = range.first; hit != range.second; ++hit)
                results.record(small, hit->second, large, mask, target);
        });
    }
    std::cout << results.matches;
    if (results.matches) std::cout << ' ' << results.min_nights << ' ' << results.max_nights
                                   << ' ' << results.min_epochs << ' ' << results.max_epochs;
    std::cout << '\n';
}
