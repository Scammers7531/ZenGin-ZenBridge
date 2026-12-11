// ZenBridge offline – wejście wiersz po wierszu (JSON Lines) lub pojedyncze żądanie w argumencie.
//   zenbridge-offline                  czyta żądania ze stdin, zwraca po jednej odpowiedzi na linię
//   zenbridge-offline '<żądanie JSON>' wykonuje jedno żądanie
//   zenbridge-offline --catalog        wypisuje wykaz poleceń
#include "offline/command_api.hh"

#include <iostream>
#include <string>

int main(int argc, char** argv) {
	using zenbridge::offline::CommandApi;
	CommandApi api;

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
