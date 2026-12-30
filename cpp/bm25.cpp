#include "bm25.hpp"

#include <cmath>
#include <stdexcept>

#include "text.hpp"

namespace keyword {

Bm25::Bm25(const std::vector<std::string>& texts, double k1, double b, bool stem)
    : size_(texts.size()), stem_(stem) {
    if (!(k1 >= 0.0) || !std::isfinite(k1)) throw std::invalid_argument("k1 must be 0 or more");
    if (!(b >= 0.0 && b <= 1.0)) throw std::invalid_argument("b must be from 0 to 1");

    std::vector<double> lengths;
    double total = 0.0;
    for (std::size_t i = 0; i < texts.size(); ++i) {
        const auto words = tokenise(texts[i], stem_);
        lengths.push_back(static_cast<double>(words.size()));
        total += lengths.back();
        for (const auto& word : words) {
            auto& list = postings_[word];
            if (list.empty() || list.back().text != i) list.push_back({i, 0.0});
            list.back().weight += 1.0;  // a count until the loop below
        }
    }
    const double count = static_cast<double>(size_);
    for (auto& [word, list] : postings_) {
        const double n = static_cast<double>(list.size());
        const double rarity = std::log(1.0 + (count - n + 0.5) / (n + 0.5));
        for (auto& posting : list) {
            const double f = posting.weight;
            const double relative = lengths[posting.text] * count / total;
            posting.weight = rarity * f * (k1 + 1.0) / (f + k1 * (1.0 - b + b * relative));
        }
    }
}

std::vector<double> Bm25::scores(std::string_view question) const {
    std::vector<double> result(size_, 0.0);
    for (const auto& word : tokenise(question, stem_)) {
        const auto found = postings_.find(word);
        if (found == postings_.end()) continue;
        for (const auto& posting : found->second) result[posting.text] += posting.weight;
    }
    return result;
}

}  // namespace keyword
