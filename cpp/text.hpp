// Text normalisation and word splitting for Arabic and English. All text is UTF-8.
#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace keyword {

// Lower-case English, one form for Arabic letters that people write in several ways, ASCII digits,
// no vowel marks, and one space between words. Bytes that are not valid UTF-8 count as spaces.
std::string normalise(std::string_view text);

// Normalised words, without single letters. With `stem`, joined Arabic articles ("ال", "بال", "لل")
// and English plural endings are cut off.
std::vector<std::string> tokenise(std::string_view text, bool stem);

}  // namespace keyword
