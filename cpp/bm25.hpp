// Keyword ranking with BM25.
#pragma once

#include <cstddef>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

namespace keyword {

// score = sum over question words of
//   ln(1 + (N - n + 0.5) / (n + 0.5)) * f * (k1 + 1) / (f + k1 * (1 - b + b * length / average))
// N: texts, n: texts with the word, f: times the word is in this text.
class Bm25 {
public:
    Bm25(const std::vector<std::string>& texts, double k1, double b, bool stem);

    // One score for each text, in the order given to the constructor.
    [[nodiscard]] std::vector<double> scores(std::string_view question) const;

private:
    struct Posting {
        std::size_t text;
        double weight;
    };
    std::size_t size_;
    bool stem_;
    std::unordered_map<std::string, std::vector<Posting>> postings_;
};

}  // namespace keyword
