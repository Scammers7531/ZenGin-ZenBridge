// ZenBridge offline – wejście wiersz po wierszu (JSON Lines) lub pojedyncze żądanie w argumencie.
//   zenbridge-offline                  czyta żądania ze stdin, zwraca po jednej odpowiedzi na linię
//   zenbridge-offline '<żądanie JSON>' wykonuje jedno żądanie
//   zenbridge-offline --catalog        wypisuje wykaz poleceń
//   zenbridge-offline --fingerprint P  odcisk świata P (używany do weryfikacji zapisu w osobnym procesie)
#include "offline/command_api.hh"
#include "offline/script_catalog.hh"

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif

#include <chrono>
#include <cstring>
#include <vector>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>

int main(int argc, char** argv) {
#if defined(_WIN32)
	// Awaria procesu potomnego nie może blokować weryfikacji oknem błędu systemu.
	SetErrorMode(SEM_NOGPFAULTERRORBOX | SEM_FAILCRITICALERRORS);
	_set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
#endif
	using zenbridge::offline::CommandApi;
	CommandApi api;
	api.set_require_isolation(true);

	// Tryb weryfikatora: odczyt pliku i wypisanie odcisku. Awaria odczytu zabija tylko ten proces.
	if (argc >= 3 && std::string(argv[1]) == "--fingerprint") {
		try {
			std::cout << zenbridge::offline::WorldSession::fingerprint_file(argv[2]).dump() << '\n';
			return 0;
		} catch (std::exception const& e) {
			std::cerr << e.what() << '\n';
			return 2;
		}
	}
	// Tryb potomny: wartości pól instancji skryptu (VM ZenKit). Awaria lub zawieszenie dotyczy tylko tego procesu.
	if (argc >= 4 && std::string(argv[1]) == "--script-instance") {
		try {
			std::cout << zenbridge::offline::script_instance_fields(argv[2], argv[3]).dump() << '\n';
			return 0;
		} catch (zenbridge::offline::OfflineError const& e) {
			std::cout << nlohmann::json {{"error", {{"code", e.code()}, {"message", e.what()}, {"details", e.details()}}}}.dump() << '\n';
			return 3;
		} catch (std::exception const& e) {
			std::cerr << e.what() << '\n';
			return 2;
		}
	}
	// Hak testowy: symuluje awarię weryfikatora (używany tylko przez testy regresji).
	if (argc >= 2 && std::string(argv[1]) == "--abort-for-test") {
		// Naruszenie ochrony pamięci: sygnał SIGSEGV (POSIX) lub wyjątek 0xC0000005 (Windows).
		volatile int* null_pointer = nullptr;
		*null_pointer = 1;
		return 1;
	}
	if (argc >= 3 && std::string(argv[1]) == "--alloc-for-test") {
		// Zajmuje i dotyka N MB pamięci; przy limicie pamięci kończy się wyjątkiem lub awarią.
		std::size_t mb = std::strtoul(argv[2], nullptr, 10);
		std::vector<char*> blocks;
		for (std::size_t i = 0; i < mb; ++i) {
			char* b = new char[1 << 20];
			std::memset(b, 1, 1 << 20);
			blocks.push_back(b);
		}
		return 0;
	}
	if (argc >= 2 && std::string(argv[1]) == "--hang-for-test") {
		std::this_thread::sleep_for(std::chrono::seconds(120));
		return 0;
	}

	if (argc >= 2 && std::string(argv[1]) == "--catalog") {
		std::cout << api.catalog().dump() << '\n';
		return 0;
	}
	if (argc >= 2) {
		std::cout << api.execute_line(argv[1]).dump() << '\n';
		return 0;
	}

	std::string line;
	while (std::getline(std::cin, line)) {
		if (line.empty()) continue;
		std::cout << api.execute_line(line).dump() << '\n' << std::flush;
	}
	return 0;
}
