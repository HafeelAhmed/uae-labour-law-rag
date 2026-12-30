#include "text.hpp"

#include <array>
#include <cstddef>
#include <utility>

namespace keyword {
namespace {

constexpr char32_t kInvalid = 0xFFFD;

bool between(char32_t c, char32_t first, char32_t last) { return c >= first && c <= last; }

// Reads one character and moves `at` past it. A malformed byte is one kInvalid.
char32_t next(std::string_view text, std::size_t& at) {
    const auto lead = static_cast<unsigned char>(text[at++]);
    if (lead < 0x80) return lead;
    const int extra = between(lead, 0xC2, 0xDF)   ? 1
                      : between(lead, 0xE0, 0xEF) ? 2
                      : between(lead, 0xF0, 0xF4) ? 3
                                                  : 0;
    if (extra == 0 || text.size() - at < static_cast<std::size_t>(extra)) return kInvalid;
    char32_t c = lead & (0x3Fu >> extra);
    for (int i = 0; i < extra; ++i) {
        const auto byte = static_cast<unsigned char>(text[at + static_cast<std::size_t>(i)]);
        if ((byte & 0xC0u) != 0x80u) return kInvalid;
        c = (c << 6) | (byte & 0x3Fu);
    }
    const char32_t smallest = extra == 1 ? 0x80 : extra == 2 ? 0x800 : 0x10000;
    if (c < smallest || c > 0x10FFFF || between(c, 0xD800, 0xDFFF)) return kInvalid;
    at += static_cast<std::size_t>(extra);
    return c;
}

void append(std::string& out, char32_t c) {
    const auto put = [&out](char32_t byte) { out.push_back(static_cast<char>(byte)); };
    if (c < 0x80) {
        put(c);
    } else if (c < 0x800) {
        put(0xC0 | (c >> 6));
        put(0x80 | (c & 0x3F));
    } else if (c < 0x10000) {
        put(0xE0 | (c >> 12));
        put(0x80 | ((c >> 6) & 0x3F));
        put(0x80 | (c & 0x3F));
    } else {
        put(0xF0 | (c >> 18));
        put(0x80 | ((c >> 12) & 0x3F));
        put(0x80 | ((c >> 6) & 0x3F));
        put(0x80 | (c & 0x3F));
    }
}

// Vowel marks, the stretch mark, and invisible direction and joining marks.
bool is_dropped(char32_t c) {
    return between(c, 0x0610, 0x061A) || c == 0x061C || c == 0x0640 || between(c, 0x064B, 0x065F) ||
           c == 0x0670 || between(c, 0x06D6, 0x06DC) || between(c, 0x06DF, 0x06E8) ||
           between(c, 0x06EA, 0x06ED) || between(c, 0x200B, 0x200F) ||
           between(c, 0x202A, 0x202E) || between(c, 0x2060, 0x2069) || c == 0xFEFF;
}

char32_t fold(char32_t c) {
    if (between(c, 'A', 'Z')) return c + ('a' - 'A');
    if (between(c, 0x0660, 0x0669)) return c - 0x0660 + '0';
    if (between(c, 0x06F0, 0x06F9)) return c - 0x06F0 + '0';
    switch (c) {
        case 0x0622:  // alef with madda
        case 0x0623:  // alef with hamza above
        case 0x0625:  // alef with hamza below
        case 0x0671:  // alef wasla
            return 0x0627;
        case 0x0624:  // waw with hamza
            return 0x0648;
        case 0x0626:  // ya with hamza
        case 0x0649:  // alef maksura
        case 0x06CC:  // Persian ya
            return 0x064A;
        case 0x0629:  // ta marbuta
            return 0x0647;
        case 0x06A9:  // Persian kaf
            return 0x0643;
        default:
            return c;
    }
}

bool is_digit(char32_t c) { return between(c, '0', '9'); }

bool is_word(char32_t c) {
    if (c < 0x80) return is_digit(c) || between(c, 'a', 'z');
    if (c < 0xC0 || c == 0xD7 || c == 0xF7 || c == kInvalid) return false;
    if (between(c, 0x0600, 0x061F) || between(c, 0x066A, 0x066D) || c == 0x06D4) return false;
    return !between(c, 0x2000, 0x2BFF) && !between(c, 0x3000, 0x3004);
}

// "50,000" and "٥٠٬٠٠٠" are one number: a comma, then exactly three digits.
bool joins_thousands(const std::u32string& text, std::size_t at) {
    const char32_t c = text[at];
    if (c != ',' && c != 0x060C && c != 0x066C) return false;
    if (at == 0 || !is_digit(text[at - 1]) || at + 3 >= text.size()) return false;
    for (std::size_t i = 1; i <= 3; ++i)
        if (!is_digit(text[at + i])) return false;
    return at + 4 >= text.size() || !is_digit(text[at + 4]);
}

bool starts_with(const std::string& word, std::string_view prefix) {
    return word.compare(0, prefix.size(), prefix) == 0;
}

bool ends_with(const std::string& word, std::string_view ending) {
    return word.size() >= ending.size() &&
           word.compare(word.size() - ending.size(), ending.size(), ending) == 0;
}

std::string cut(std::string word) {
    // Longest first. Each Arabic letter is two bytes, and three letters must remain.
    static constexpr std::array<std::string_view, 7> kArticles = {
        "\u0648\u0627\u0644", "\u0641\u0627\u0644", "\u0628\u0627\u0644", "\u0643\u0627\u0644",
        "\u0648\u0644\u0644", "\u0627\u0644",       "\u0644\u0644"};
    for (const auto article : kArticles)
        if (word.size() >= article.size() + 6 && starts_with(word, article))
            return word.substr(article.size());
    if (word.size() > 4 && ends_with(word, "ies")) return word.substr(0, word.size() - 3) + "y";
    if (word.size() > 3 && ends_with(word, "s") && !ends_with(word, "ss") && !ends_with(word, "us"))
        word.pop_back();
    return word;
}

}  // namespace

std::string normalise(std::string_view text) {
    std::u32string kept;
    kept.reserve(text.size());
    for (std::size_t at = 0; at < text.size();) {
        const char32_t c = next(text, at);
        if (!is_dropped(c)) kept.push_back(fold(c));
    }
    std::string out;
    out.reserve(text.size());
    for (std::size_t i = 0; i < kept.size(); ++i) {
        if (is_word(kept[i]))
            append(out, kept[i]);
        else if (!joins_thousands(kept, i) && !out.empty() && out.back() != ' ')
            out.push_back(' ');
    }
    if (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

std::vector<std::string> tokenise(std::string_view text, bool stem) {
    const std::string clean = normalise(text);
    std::vector<std::string> words;
    for (std::size_t start = 0; start < clean.size();) {
        std::size_t end = clean.find(' ', start);
        if (end == std::string::npos) end = clean.size();
        std::string word = clean.substr(start, end - start);
        start = end + 1;
        std::size_t at = 0;
        const char32_t first = next(word, at);
        if (at == word.size() && !is_digit(first)) continue;  // "a.", "s" from "worker's"
        words.push_back(stem ? cut(std::move(word)) : std::move(word));
    }
    return words;
}

}  // namespace keyword
