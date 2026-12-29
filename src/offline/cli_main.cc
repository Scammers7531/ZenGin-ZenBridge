// ZenBridge offline – wejście wiersz po wierszu (JSON Lines) lub pojedyncze żądanie w argumencie.
//   zenbridge-offline                  czyta żądania ze stdin, zwraca po jednej odpowiedzi na linię
//   zenbridge-offline '<żądanie JSON>' wykonuje jedno żądanie
//   zenbridge-offline --catalog        wypisuje wykaz poleceń
//   zenbridge-offline --fingerprint P  odcisk świata P (używany do weryfikacji zapisu w osobnym procesie)
#include "offline/command_api.hh"
#include "offline/process.hh"
#include "offline/script_catalog.hh"
#include "offline/source_audit.hh"

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif

#include <chrono>
#include <cstring>
#include <vector>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <set>
#include <thread>

// ZB-14: nazwy z plików mogą być w CP1250; każde wyjście zapisujemy jako poprawny UTF-8.
static std::string dump_utf8(nlohmann::json j) {
	zenbridge::offline::sanitize_json_text(j);
	return j.dump();
}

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
			const auto text = dump_utf8(zenbridge::offline::WorldSession::fingerprint_file(argv[2]));
			// ZenKit nie sprawdza nazw pól w BIN_SAFE, więc plik musi przejść także niezależny odczyt, ten sam co przy otwieraniu.
			std::ifstream in(argv[2], std::ios::binary);
			zenbridge::offline::require_readable_archive(std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()));
			std::cout << text << '\n';
			return 0;
		} catch (std::exception const& e) {
			std::cerr << e.what() << '\n';
			return 2;
		}
	}
	// Tryb potomny otwierania świata: tylko odczyt pliku (awaria lub zawieszenie parsera dotyczy tego procesu).
	if (argc >= 3 && std::string(argv[1]) == "--check-load") {
		try {
			// Wynik: niezależna kontrola, czy plik odczytano bez strat (A-02).
			std::cout << dump_utf8(zenbridge::offline::WorldSession::check_file_loads(argv[2])) << '\n';
			return 0;
		} catch (zenbridge::offline::OfflineError const& e) {
			// Przyczyna trafia na stdout (plik wyjściowy procesu), żeby rodzic mógł ją podać zamiast zgadywania.
			std::cout << dump_utf8(nlohmann::json {{"error", {{"code", e.code()}, {"message", e.what()}, {"details", e.details()}}}}) << '\n';
			return 2;
		} catch (std::exception const& e) {
			std::cout << dump_utf8(nlohmann::json {{"error", {{"code", "world_parse_failed"}, {"message", e.what()}, {"details", nlohmann::json::object()}}}}) << '\n';
			return 2;
		}
	}
	// Tryb potomny: wartości pól instancji skryptu (VM ZenKit). Awaria lub zawieszenie dotyczy tylko tego procesu.
	if (argc >= 4 && std::string(argv[1]) == "--script-instance") {
		try {
			std::cout << dump_utf8(zenbridge::offline::script_instance_fields(argv[2], argv[3])) << '\n';
			return 0;
		} catch (zenbridge::offline::OfflineError const& e) {
			std::cout << dump_utf8(nlohmann::json {{"error", {{"code", e.code()}, {"message", e.what()}, {"details", e.details()}}}}) << '\n';
			return 3;
		} catch (std::exception const& e) {
			std::cerr << e.what() << '\n';
			return 2;
		}
	}
	// Tryb potomny (I04): funkcje startowe skryptu w VM z przechwytywaniem Wld_InsertNpc/Wld_InsertItem.
	if (argc >= 4 && std::string(argv[1]) == "--script-spawns") {
		try {
			std::vector<std::string> funcs;
			std::string list = argv[3], item;
			for (char ch : list) {
				if (ch == ',') { if (!item.empty()) funcs.push_back(item); item.clear(); } else item += ch;
			}
			if (!item.empty()) funcs.push_back(item);
			std::cout << dump_utf8(zenbridge::offline::script_collect_spawns(argv[2], funcs)) << '\n';
			return 0;
		} catch (zenbridge::offline::OfflineError const& e) {
			std::cout << dump_utf8(nlohmann::json {{"error", {{"code", e.code()}, {"message", e.what()}, {"details", e.details()}}}}) << '\n';
			return 3;
		} catch (std::exception const& e) {
			std::cerr << e.what() << '\n';
			return 2;
		}
	}
	// Hak testowy: odcisk z celowo zmienioną pozycją pierwszego VObu (test raportu różnic przy niezgodnej weryfikacji).
	if (argc >= 3 && std::string(argv[1]) == "--fingerprint-corrupt-for-test") {
		auto fp = zenbridge::offline::WorldSession::fingerprint_file(argv[2]);
		if (fp.contains("vobs") && !fp["vobs"].empty() && fp["vobs"][0].size() > 9) fp["vobs"][0][8] = fp["vobs"][0][8].get<double>() + 1.0;
		std::cout << dump_utf8(fp) << '\n';
		return 0;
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
	if (argc >= 2 && std::string(argv[1]) != "--worker") {
		std::cout << dump_utf8(api.execute_line(argv[1])) << '\n';
		return 0;
	}

	const bool worker_mode = argc >= 2 && std::string(argv[1]) == "--worker";
	const bool test_hooks = std::getenv("ZENBRIDGE_TEST_HOOKS") != nullptr;
	std::string line;

	// Proces roboczy (albo tryb bez nadzorcy): przetwarza żądania w tym procesie.
	if (worker_mode || std::getenv("ZENBRIDGE_NO_SUPERVISOR") != nullptr) {
		while (std::getline(std::cin, line)) {
			if (line.empty()) continue;
			if (test_hooks && line.find("__crash_for_test__") != std::string::npos) {
				volatile int* null_pointer = nullptr;
				*null_pointer = 1;
			}
			if (test_hooks && line.find("__hang_for_test__") != std::string::npos) std::this_thread::sleep_for(std::chrono::seconds(120));
			std::cout << dump_utf8(api.execute_line(line)) << '\n' << std::flush;
		}
		return 0;
	}

	// Nadzorca (domyślnie): świat jest trzymany i edytowany w osobnym procesie roboczym. Awaria lub zawieszenie parsera
	// zabija tylko proces roboczy; nadzorca zwraca błąd strukturalny i uruchamia nowy proces przy następnym żądaniu.
	using zenbridge::offline::WorkerProcess;
	unsigned timeout_ms = 900000;
	if (const char* t = std::getenv("ZENBRIDGE_WORKER_TIMEOUT_MS")) timeout_ms = static_cast<unsigned>(std::strtoul(t, nullptr, 10));
	auto self = zenbridge::offline::current_executable_path();
	WorkerProcess worker;
	std::set<std::string> sessions;
	while (std::getline(std::cin, line)) {
		if (line.empty()) continue;
		auto parsed = nlohmann::json::parse(line, nullptr, false);
		nlohmann::json id = nullptr;
		std::string command;
		if (parsed.is_object()) {
			if (parsed.contains("id")) id = parsed["id"];
			if (parsed.contains("command") && parsed["command"].is_string()) command = parsed["command"];
		}
		auto fail = [&](const char* code, const std::string& message, const std::string& detail) {
			nlohmann::json lost = nlohmann::json::array();
			for (auto const& sid : sessions) lost.push_back(sid);
			sessions.clear();
			nlohmann::json resp {{"ok", false}, {"command", command},
			                     {"error", {{"code", code}, {"message", message}, {"details", {{"lost_sessions", lost}, {"worker", detail}}}}}};
			if (!id.is_null()) resp["id"] = id;
			std::cout << resp.dump() << '\n' << std::flush;
		};
		if (!worker.alive() && !worker.start(self, {"--worker"})) {
			fail("worker_unavailable", "nie udało się uruchomić procesu roboczego", "");
			continue;
		}
		std::string reply;
		if (!worker.write_line(line)) {
			worker.kill_and_reset();
			fail("worker_crashed", "proces roboczy nie przyjmuje żądań (zakończył się); sesje zostały utracone, uruchomiono nowy proces przy następnym żądaniu", "");
			continue;
		}
		auto status = worker.read_line(reply, timeout_ms);
		if (status == WorkerProcess::ReadStatus::Line) {
			auto resp = nlohmann::json::parse(reply, nullptr, false);
			if (resp.is_object() && resp.value("ok", false) && resp.contains("result") && resp["result"].is_object()) {
				if (command == "open_world" && resp["result"].contains("session")) sessions.insert(resp["result"]["session"].get<std::string>());
				if (command == "close_world" && resp["result"].contains("closed")) sessions.erase(resp["result"]["closed"].get<std::string>());
			}
			std::cout << reply << '\n' << std::flush;
		} else if (status == WorkerProcess::ReadStatus::Timeout) {
			worker.kill_and_reset();
			fail("worker_timeout", "proces roboczy nie odpowiedział w limicie czasu i został zabity; sesje zostały utracone", "timeout");
		} else {
			std::string why = worker.exit_description();
			worker.kill_and_reset();
			fail("worker_crashed", "proces roboczy zakończył się awarią; sesje zostały utracone, następne żądanie uruchomi nowy proces", why);
		}
	}
	return 0;
}
