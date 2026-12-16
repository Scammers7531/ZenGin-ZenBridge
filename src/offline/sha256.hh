#pragma once

#include <filesystem>
#include <string>
#include <string_view>

namespace zenbridge::offline {

/// SHA-256 (FIPS 180-4) w postaci 64 znaków szesnastkowych, małymi literami.
[[nodiscard]] std::string sha256_hex(std::string_view data);

/// SHA-256 zawartości pliku (czytanie strumieniowe). Pusty łańcuch, gdy pliku nie da się odczytać.
[[nodiscard]] std::string sha256_file_hex(const std::filesystem::path& path);

} // namespace zenbridge::offline
