// ZenBridge offline – uruchamianie procesu potomnego z limitem czasu i przekierowaniem stdout do pliku.
// Służy do izolowania ryzykownych odczytów (awaria procesu potomnego nie zabija ZenBridge).
#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace zenbridge::offline {

struct ProcessResult {
	bool started = false;   ///< false: nie udało się uruchomić (brak pliku, brak uprawnień)
	bool timed_out = false; ///< przekroczono limit czasu, proces zabito
	bool crashed = false;   ///< zakończony sygnałem (POSIX) lub wyjątkiem systemowym (Windows)
	int exit_code = -1;     ///< kod wyjścia, gdy zakończył się normalnie
	int signal = 0;         ///< numer sygnału, gdy crashed (POSIX)
	std::string error;      ///< opis błędu uruchomienia
};

/// Uruchamia `exe` z argumentami, stdout zapisuje do `stdout_file`, stderr odrzuca. Czeka do `timeout_ms`.
[[nodiscard]] ProcessResult run_process(const std::filesystem::path& exe,
                                        const std::vector<std::string>& args,
                                        const std::filesystem::path& stdout_file,
                                        unsigned timeout_ms);

/// Ścieżka bieżącego pliku wykonywalnego (pusta, gdy nie da się ustalić).
[[nodiscard]] std::filesystem::path current_executable_path();

} // namespace zenbridge::offline
