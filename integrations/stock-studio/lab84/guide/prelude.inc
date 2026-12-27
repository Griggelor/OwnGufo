#include <memory>
#include <random>
#include <ranges>
#include <cstdio>
#include <array>
#include <cassert>
#include <span>
#include <cstdint>
#include <limits>
#include "chain83.hpp"
#ifdef NDEBUG
#error Run with assertions
#endif
using hipStream_t = int;
struct Config { static constexpr size_t kVocab = 60000; };
