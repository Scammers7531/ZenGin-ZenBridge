// ZenBridge offline – klasy obiektów silnika, których nie zna ZenKit: definicje do tworzenia obiektów (A-01).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace zenbridge::offline {

/// Pole archiwum: nazwa, typ i wartość początkowa tak, jak zapisuje je silnik w formacie ASCII. Typ "object" to pusty obiekt zagnieżdżony.
struct EngineField {
	const char* name;
	const char* type;
	const char* value;
};

/// Klasa z polami własnymi (po wspólnych polach zCVob). `chain` to łańcuch klas z archiwum, np. "zCZoneReverb:zCVob".
struct EngineClass {
	const char* chain;
	std::uint32_t version;
	bool show_visual;
	bool cd_dynamic;
	std::vector<EngineField> fields;

	[[nodiscard]] std::string name() const {
		const std::string s = chain;
		return s.substr(0, s.find(':'));
	}
};

const std::vector<EngineClass>& engine_classes();
const EngineClass* find_engine_class(const std::string& name);

} // namespace zenbridge::offline
