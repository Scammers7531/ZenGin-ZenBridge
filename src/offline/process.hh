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

/// Limit czasu odczytu pliku w procesie potomnym: `base_ms` i dodatkowo 4 s na każdy MB powyżej 10 MB. Duży świat na wolnym, zajętym
/// dysku nie może zostać uznany za uszkodzony tylko dlatego, że czyta się dłużej niż mały.
[[nodiscard]] unsigned scaled_timeout_ms(unsigned base_ms, const std::filesystem::path& file);

/// Proces potomny z potokami stdin/stdout (linia po linii) — podstawa nadzorcy: świat jest trzymany i edytowany w procesie
/// roboczym, więc awaria parsera nie zabija procesu, z którym rozmawia agent.
class WorkerProcess {
public:
	enum class ReadStatus { Line, Timeout, Closed };

	WorkerProcess() = default;
	WorkerProcess(const WorkerProcess&) = delete;
	WorkerProcess& operator=(const WorkerProcess&) = delete;
	~WorkerProcess();

	/// Uruchamia proces; stderr jest odrzucany. memory_limit_bytes: jak w run_process (0 = bez limitu).
	[[nodiscard]] bool start(const std::filesystem::path& exe, const std::vector<std::string>& args, std::uint64_t memory_limit_bytes = 0);
	/// Zapisuje linię (dodaje '\n'); false, gdy potok jest zamknięty.
	[[nodiscard]] bool write_line(const std::string& line);
	/// Czeka na pełną linię do timeout_ms.
	[[nodiscard]] ReadStatus read_line(std::string& out, unsigned timeout_ms);
	/// Czy proces nadal działa (nie zakończył się).
	[[nodiscard]] bool alive();
	/// Zabija proces i zwalnia uchwyty; można wywołać start ponownie.
	void kill_and_reset();
	/// Opis zakończenia (po Closed): "crashed signal N", "exit code N".
	[[nodiscard]] const std::string& exit_description() const { return exit_description_; }

private:
	struct Impl;
	Impl* impl_ = nullptr;
	std::string buffer_;
	std::string exit_description_;
};

/// Ścieżka bieżącego pliku wykonywalnego (pusta, gdy nie da się ustalić).
[[nodiscard]] std::filesystem::path current_executable_path();

} // namespace zenbridge::offline
