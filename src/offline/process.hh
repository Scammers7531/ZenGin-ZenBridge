// ZenBridge offline – uruchamianie procesu potomnego z limitem czasu i przekierowaniem stdout do pliku.
// Służy do izolowania ryzykownych odczytów (awaria procesu potomnego nie zabija ZenBridge).
#pragma once

#include <cstdint>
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
	bool memory_limit_applied = false; ///< czy zażądany limit pamięci udało się nałożyć
};

/// Uruchamia `exe` z argumentami, stdout zapisuje do `stdout_file`, stderr odrzuca. Czeka do `timeout_ms`.
/// `memory_limit_bytes` > 0: limit pamięci procesu potomnego. Windows: obiekt zadania (JOB_OBJECT_LIMIT_PROCESS_MEMORY,
/// pamięć zatwierdzona). Linux: `prlimit(RLIMIT_AS)` (przestrzeń adresowa) zakładany tuż po starcie potomka; na innych POSIX
/// brak limitu (wynik `memory_limit_applied` = false). Przekroczenie limitu kończy potomka awarią lub kodem != 0.
/// Uwaga: programy z sanitizerami rezerwują ogromną przestrzeń adresową i nie działają z limitem przestrzeni adresowej.
[[nodiscard]] ProcessResult run_process(const std::filesystem::path& exe,
                                        const std::vector<std::string>& args,
                                        const std::filesystem::path& stdout_file,
                                        unsigned timeout_ms,
                                        std::uint64_t memory_limit_bytes = 0);

/// Ścieżka bieżącego pliku wykonywalnego (pusta, gdy nie da się ustalić).
[[nodiscard]] std::filesystem::path current_executable_path();

} // namespace zenbridge::offline
