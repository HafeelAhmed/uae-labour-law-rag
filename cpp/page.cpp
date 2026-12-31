// The word splitter for the visitor page, as WebAssembly. Built by src/uae_rag/demo.py.
// The page holds the finished weight of each word, so splitting the question is all that is left.
#include <cstddef>
#include <string>
#include <string_view>

#include "text.hpp"

namespace {
constexpr std::size_t kSize = 2048;  // a question of 500 characters is at most 1500 bytes
char bytes[kSize];
}  // namespace

extern "C" {
// The caller writes UTF-8 text here and reads the words from the same place.
char* buffer() { return bytes; }

// Replaces the text by its words with a space between them. Returns their length, or -1.
int split(int length) {
    if (length < 0 || static_cast<std::size_t>(length) > kSize) return -1;
    std::string joined;
    for (const auto& word :
         keyword::tokenise(std::string_view(bytes, static_cast<std::size_t>(length)), true)) {
        if (!joined.empty()) joined += ' ';
        joined += word;
    }
    if (joined.size() > kSize) return -1;
    joined.copy(bytes, joined.size());
    return static_cast<int>(joined.size());
}
}
