#include <cctype>
#include <ctime>
#include <map>
#include <future>
#include <iterator>
#include <limits>
#include "offline/world_session.hh"

#include "offline/binsafe_raw.hh"
#include "offline/source_audit.hh"
#include "offline/class_properties.hh"
#include "offline/fingerprint.hh"
#include "offline/process.hh"
#include "offline/sha256.hh"
#include "offline/vob_types.hh"
#include "offline/waynet_analysis.hh"

#include <zenkit/Archive.hh>
#include <zenkit/Logger.hh>
#include <zenkit/Material.hh>
#include <zenkit/Stream.hh>
#include <zenkit/vobs/Zone.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Camera.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/world/WayNet.hh>

#include "zenkit/vobs/Camera.hh"
#include "zenkit/vobs/Trigger.hh"
#include "zenkit/vobs/Light.hh"
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstring>
#include <fstream>
#include <set>
#include <numeric>
#include <random>
#include <regex>
#include <sstream>
#include <system_error>

namespace zenbridge::offline {

using json = nlohmann::json;
using zenkit::VirtualObject;

namespace {
// Punkt wstrzyknięcia awarii rename dla testów zatwierdzania (domyślnie pusty = zwykły rename).
testing::CommitRenameHook g_commit_rename_hook;

// Zatwierdzenie pliku: rename w obrębie katalogu. Gdy hook zwróci false, rename jest symulowany jako nieudany.
void commit_rename(const std::filesystem::path& from, const std::filesystem::path& to, std::error_code& ec) {
	if (g_commit_rename_hook && !g_commit_rename_hook(from, to)) {
		ec = std::make_error_code(std::errc::io_error);
		return;
	}
	std::filesystem::rename(from, to, ec);
}
} // namespace

namespace testing {
void set_commit_rename_hook(CommitRenameHook hook) { g_commit_rename_hook = std::move(hook); }
} // namespace testing

namespace {

constexpr float kMaxCoordinate = 1.0e7f;
constexpr float kOrthoTolerance = 1.0e-3f;

const char* game_name(zenkit::GameVersion v) {
	switch (v) {
	case zenkit::GameVersion::GOTHIC_1: return "gothic1";
	case zenkit::GameVersion::GOTHIC_2: return "gothic2";
	default: return "unknown";
	}
}

json vec_json(const zenkit::Vec3& v) {
	return json::array({v.x, v.y, v.z});
}

// Macierz w porządku wierszowym: element (i, j) = columns[j][i].
json rotation_json(const zenkit::Mat3& m) {
	json out = json::array();
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			out.push_back(m.columns[j][static_cast<unsigned>(i)]);
		}
	}
	return out;
}

std::string format_key(const zenkit::VirtualObject& obj) {
	std::ostringstream os;
	os.precision(9); // ZB-08: pełna precyzja float, nie 3 miejsca po przecinku
	os << vob_type_name(vob_type_of(obj)) << '|' << obj.vob_name << '|' << obj.position.x << ','
	   << obj.position.y << ',' << obj.position.z;
	return os.str();
}

size_t count_vobs(const std::vector<std::shared_ptr<VirtualObject>>& roots) {
	size_t n = 0;
	std::function<void(const VirtualObject&)> rec = [&](const VirtualObject& o) {
		++n;
		for (auto const& c : o.children) {
			if (c) rec(*c);
		}
	};
	for (auto const& r : roots) {
		if (r) rec(*r);
	}
	return n;
}

json creatable_types() {
	json out = json::array();
	for (int i = 0; i <= 43; ++i) {
		auto t = static_cast<zenkit::VirtualObjectType>(i);
		if (vob_type_is_creatable(t)) out.push_back(std::string(vob_type_name(t)));
	}
	return out;
}

} // namespace

// ZB-14: tekst w grze to zwykle Windows-1250 (np. Ł = 0xA3), a API i JSON używają UTF-8.
namespace {
// Windows-1250 -> Unicode dla bajtów 0x80..0xFF (0 = bajt niezdefiniowany w CP1250).
constexpr std::array<uint32_t, 128> kCp1250High = {
    0x20AC, 0, 0x201A, 0, 0x201E, 0x2026, 0x2020, 0x2021, 0, 0x2030, 0x0160, 0x2039, 0x015A, 0x0164, 0x017D, 0x0179,
    0, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014, 0, 0x2122, 0x0161, 0x203A, 0x015B, 0x0165, 0x017E, 0x017A,
    0x00A0, 0x02C7, 0x02D8, 0x0141, 0x00A4, 0x0104, 0x00A6, 0x00A7, 0x00A8, 0x00A9, 0x015E, 0x00AB, 0x00AC, 0x00AD, 0x00AE, 0x017B,
    0x00B0, 0x00B1, 0x02DB, 0x0142, 0x00B4, 0x00B5, 0x00B6, 0x00B7, 0x00B8, 0x0105, 0x015F, 0x00BB, 0x013D, 0x02DD, 0x013E, 0x017C,
    0x0154, 0x00C1, 0x00C2, 0x0102, 0x00C4, 0x0139, 0x0106, 0x00C7, 0x010C, 0x00C9, 0x0118, 0x00CB, 0x011A, 0x00CD, 0x00CE, 0x010E,
    0x0110, 0x0143, 0x0147, 0x00D3, 0x00D4, 0x0150, 0x00D6, 0x00D7, 0x0158, 0x016E, 0x00DA, 0x0170, 0x00DC, 0x00DD, 0x0162, 0x00DF,
    0x0155, 0x00E1, 0x00E2, 0x0103, 0x00E4, 0x013A, 0x0107, 0x00E7, 0x010D, 0x00E9, 0x0119, 0x00EB, 0x011B, 0x00ED, 0x00EE, 0x010F,
    0x0111, 0x0144, 0x0148, 0x00F3, 0x00F4, 0x0151, 0x00F6, 0x00F7, 0x0159, 0x016F, 0x00FA, 0x0171, 0x00FC, 0x00FD, 0x0163, 0x02D9};

void append_utf8(std::string& out, uint32_t cp) {
	if (cp < 0x80) {
		out += static_cast<char>(cp);
	} else if (cp < 0x800) {
		out += static_cast<char>(0xC0 | (cp >> 6));
		out += static_cast<char>(0x80 | (cp & 0x3F));
	} else if (cp < 0x10000) {
		out += static_cast<char>(0xE0 | (cp >> 12));
		out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
		out += static_cast<char>(0x80 | (cp & 0x3F));
	} else {
		out += static_cast<char>(0xF0 | (cp >> 18));
		out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
		out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
		out += static_cast<char>(0x80 | (cp & 0x3F));
	}
}

// Dekoduje jeden znak UTF-8 zaczynający się na s[i]; false przy błędnej sekwencji (także surogaty i nadmiarowe kodowania).
bool decode_utf8_at(std::string_view s, size_t& i, uint32_t& cp) {
	auto c = static_cast<unsigned char>(s[i]);
	if (c < 0x80) {
		cp = c;
		++i;
		return true;
	}
	size_t len = 0;
	uint32_t min = 0;
	if ((c & 0xE0) == 0xC0) {
		len = 2;
		cp = c & 0x1F;
		min = 0x80;
	} else if ((c & 0xF0) == 0xE0) {
		len = 3;
		cp = c & 0x0F;
		min = 0x800;
	} else if ((c & 0xF8) == 0xF0) {
		len = 4;
		cp = c & 0x07;
		min = 0x10000;
	} else {
		return false;
	}
	if (i + len > s.size()) return false;
	for (size_t k = 1; k < len; ++k) {
		auto cc = static_cast<unsigned char>(s[i + k]);
		if ((cc & 0xC0) != 0x80) return false;
		cp = (cp << 6) | (cc & 0x3F);
	}
	if (cp < min || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) return false;
	i += len;
	return true;
}

bool is_valid_utf8(std::string_view s) {
	size_t i = 0;
	uint32_t cp = 0;
	while (i < s.size()) {
		if (!decode_utf8_at(s, i, cp)) return false;
	}
	return true;
}

std::string cp1250_bytes_to_utf8(std::string_view s) {
	std::string out;
	for (char ch : s) {
		auto c = static_cast<unsigned char>(ch);
		if (c < 0x80) {
			out += ch;
		} else {
			uint32_t cp = kCp1250High[c - 0x80];
			append_utf8(out, cp == 0 ? 0xFFFD : cp);
		}
	}
	return out;
}

const std::map<uint32_t, unsigned char>& cp1250_reverse() {
	static const std::map<uint32_t, unsigned char> table = [] {
		std::map<uint32_t, unsigned char> m;
		for (size_t k = 0; k < kCp1250High.size(); ++k) {
			if (kCp1250High[k] != 0) m[kCp1250High[k]] = static_cast<unsigned char>(0x80 + k);
		}
		return m;
	}();
	return table;
}
} // namespace

// Tekst z pliku -> UTF-8 na granicy API: poprawny UTF-8 zostaje, inne bajty są traktowane jak Windows-1250.
std::string text_from_engine(std::string_view raw) {
	return is_valid_utf8(raw) ? std::string(raw) : cp1250_bytes_to_utf8(raw);
}

// UTF-8 z API -> bajty zapisywane w świecie (CP1250). false, gdy któregoś znaku nie da się zapisać.
bool text_to_engine(std::string_view utf8, std::string& out) {
	out.clear();
	size_t i = 0;
	uint32_t cp = 0;
	while (i < utf8.size()) {
		if (!decode_utf8_at(utf8, i, cp)) return false;
		if (cp < 0x80) {
			out += static_cast<char>(cp);
			continue;
		}
		auto it = cp1250_reverse().find(cp);
		if (it == cp1250_reverse().end()) return false;
		out += static_cast<char>(it->second);
	}
	return true;
}

json text_in_engine_bytes(json value, bool strict) {
	if (value.is_string()) {
		auto& s = value.get_ref<std::string&>();
		std::string engine;
		if (!is_valid_utf8(s)) return value;
		if (text_to_engine(s, engine)) s = engine;
		else if (strict) throw OfflineError("invalid_params", "tekst zawiera znaki spoza Windows-1250 (gra zapisuje tekst w CP1250)", {{"text", s}});
	} else if (value.is_array() || value.is_object()) {
		for (auto& e : value) e = text_in_engine_bytes(std::move(e), strict);
	}
	return value;
}

void sanitize_json_text(json& j) {
	if (j.is_string()) {
		auto& s = j.get_ref<std::string&>();
		if (!is_valid_utf8(s)) s = text_from_engine(s);
	} else if (j.is_array()) {
		for (auto& e : j) sanitize_json_text(e);
	} else if (j.is_object()) {
		json fixed = json::object();
		for (auto& [k, v] : j.items()) {
			sanitize_json_text(v);
			fixed[text_from_engine(k)] = std::move(v);
		}
		j = std::move(fixed);
	}
}

namespace {

// ZB-16: losowy znacznik dla plików tymczasowych jednego zapisu (równoległe zapisy nie kasują swoich plików).
std::string unique_token() {
	static unsigned long long seq = 0;
	std::random_device rd;
	return std::to_string(rd()) + "-" + std::to_string(++seq);
}

std::string checked_name(const json& value, const char* field) {
	if (!value.is_string()) {
		throw OfflineError("invalid_params", std::string(field) + " musi być tekstem");
	}
	auto name = value.get<std::string>();
	if (name.size() > 255) {
		throw OfflineError("invalid_params", std::string(field) + " jest zbyt długi (maks. 255 bajtów)");
	}
	for (unsigned char c : name) {
		if (c < 0x20 || c == 0x7f) {
			throw OfflineError("invalid_params", std::string(field) + " zawiera znaki sterujące");
		}
	}
	// ZB-14: nazwa trafia do świata w CP1250; znak spoza tej strony kodowej to jawny błąd, a nie cicha zamiana.
	std::string engine;
	if (!is_valid_utf8(name)) return name; // bajty świata: nazwa przeniesiona z innego pola albo z tabeli zmian
	if (!text_to_engine(name, engine)) {
		throw OfflineError("invalid_params", std::string(field) + " zawiera znaki spoza Windows-1250 (gra zapisuje nazwy w CP1250)", {{"field", field}});
	}
	return engine;
}

void require_finite(const zenkit::Vec3& v, const char* what) {
	for (float f : {v.x, v.y, v.z}) {
		if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
			throw OfflineError("invalid_params", std::string(what) + ": współrzędna poza zakresem lub nieskończona");
		}
	}
}

zenkit::Vec3 to_vec3(const std::array<float, 3>& a) {
	return zenkit::Vec3(a[0], a[1], a[2]);
}

zenkit::Mat3 to_mat3(const std::array<float, 9>& a) {
	zenkit::Mat3 m {};
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			m.columns[j][static_cast<unsigned>(i)] = a[static_cast<size_t>(i * 3 + j)];
		}
	}
	return m;
}

void validate_rotation(const zenkit::Mat3& m) {
	// Sprawdza R^T R = I oraz det(R) = +1 (obrót właściwy, bez odbicia).
	for (int a = 0; a < 3; ++a) {
		for (int b = 0; b < 3; ++b) {
			float dot = 0;
			for (unsigned k = 0; k < 3; ++k) {
				dot += m.columns[a][k] * m.columns[b][k];
			}
			float expected = a == b ? 1.0f : 0.0f;
			if (!std::isfinite(dot) || std::fabs(dot - expected) > kOrthoTolerance) {
				throw OfflineError("invalid_rotation", "macierz obrotu nie jest ortonormalna");
			}
		}
	}
	const auto& c0 = m.columns[0];
	const auto& c1 = m.columns[1];
	const auto& c2 = m.columns[2];
	float det = c0.x * (c1.y * c2.z - c1.z * c2.y) - c1.x * (c0.y * c2.z - c0.z * c2.y) +
	            c2.x * (c0.y * c1.z - c0.z * c1.y);
	if (std::fabs(det - 1.0f) > kOrthoTolerance) {
		throw OfflineError("invalid_rotation", "macierz obrotu musi mieć wyznacznik +1");
	}
}

// Odchylenie macierzy od obrotu właściwego: max(|R^T R - I|, |det - 1|); nieskończoność dla NaN/inf.
float rotation_deviation(const zenkit::Mat3& m) {
	float dev = 0;
	for (int a = 0; a < 3; ++a) {
		for (int b = 0; b < 3; ++b) {
			float dot = 0;
			for (unsigned k = 0; k < 3; ++k) dot += m.columns[a][k] * m.columns[b][k];
			if (!std::isfinite(dot)) return std::numeric_limits<float>::infinity();
			dev = std::max(dev, std::fabs(dot - (a == b ? 1.0f : 0.0f)));
		}
	}
	const auto& c0 = m.columns[0];
	const auto& c1 = m.columns[1];
	const auto& c2 = m.columns[2];
	float det = c0.x * (c1.y * c2.z - c1.z * c2.y) - c1.x * (c0.y * c2.z - c0.z * c2.y) + c2.x * (c0.y * c1.z - c0.z * c1.y);
	if (!std::isfinite(det)) return std::numeric_limits<float>::infinity();
	return std::max(dev, std::fabs(det - 1.0f));
}

// Zastane dane (odczytane z pliku): macierze VOb w oryginalnych światach Gothica odchylają się od ortonormalności (potwierdzone
// na OLDWORLD/ADDONWORLD/NEWWORLD, ok. 2,5e-3; przyczyna nieustalona — hipoteza: skala/zaokrąglenia edytora; macierz ZenGin może
// też nieść skalę). To NIE jest błąd. Uszkodzona jest dopiero macierz z NaN/inf, zdegenerowana (kolumna o długości ~0 albo
// wyznacznik ~0) albo absurdalna (kolumna dłuższa niż 100). Progi to hipotezy do skorygowania po zebraniu rozkładu z prawdziwych światów.
bool rotation_corrupt(const zenkit::Mat3& m) {
	float dev = rotation_deviation(m);
	if (!std::isfinite(dev)) return true;
	for (int a = 0; a < 3; ++a) {
		float len2 = 0;
		for (unsigned k = 0; k < 3; ++k) len2 += m.columns[a][k] * m.columns[a][k];
		if (!(len2 > 1e-4f) || len2 > 1e4f) return true;
	}
	const auto& c0 = m.columns[0];
	const auto& c1 = m.columns[1];
	const auto& c2 = m.columns[2];
	float det = c0.x * (c1.y * c2.z - c1.z * c2.y) - c1.x * (c0.y * c2.z - c0.z * c2.y) + c2.x * (c0.y * c1.z - c0.z * c1.y);
	return std::fabs(det) < 1e-6f;
}

// Edycja obiektu o zastanym odchyleniu: wynik nie może być gorszy niż dane wejściowe (obrót nie pogarsza ortonormalności),
// a macierz bez odchylenia musi spełniać ścisłą tolerancję. Macierzy oryginalnych obiektów nie normalizujemy.
// Dopuszczalny wzrost odchylenia ponad wartość zastaną (błąd zaokrągleń kolejnych mnożeń float); stały próg bezwzględny,
// więc wiele edycji nie może pogarszać macierzy stopniowo ponad `baseline + kRotationDriftSlack`.
constexpr float kRotationDriftSlack = 1.0e-4f;

// Edycja obiektu o zastanym odchyleniu: wynik nie może przekroczyć odchylenia bazowego (z pierwszej edycji obiektu) o więcej niż
// kRotationDriftSlack; macierz bez odchylenia musi spełniać ścisłą tolerancję. Macierzy oryginalnych obiektów nie normalizujemy.
// `baseline` jest zapamiętywane w sesji dla obiektu (0 = jeszcze brak).
void validate_rotation_edit(const zenkit::Mat3& next, const zenkit::Mat3& prev, float& baseline) {
	float dn = rotation_deviation(next);
	float dp = rotation_deviation(prev);
	if (!std::isfinite(dn)) throw OfflineError("invalid_rotation", "macierz obrotu zawiera NaN/inf");
	if (baseline <= 0 && std::isfinite(dp)) baseline = std::max(dp, kOrthoTolerance);
	if (dn <= kOrthoTolerance) return;
	if (std::isfinite(dp) && dp > kOrthoTolerance && !rotation_corrupt(prev) && !rotation_corrupt(next) && dn <= baseline + kRotationDriftSlack) return;
	throw OfflineError("invalid_rotation", "macierz obrotu nie jest ortonormalna", {{"deviation", dn}, {"previous_deviation", dp}, {"baseline_deviation", baseline}});
}

std::array<float, 3> array3(const json& j) {
	return {j[0].get<float>(), j[1].get<float>(), j[2].get<float>()};
}

} // namespace

json ChangeRecord::to_json() const {
	return json {{"operation", operation}, {"target", target}, {"field", field}, {"before", before}, {"after", after}};
}

// ---------------------------------------------------------------------------
// Otwieranie i indeksowanie
// ---------------------------------------------------------------------------

std::unique_ptr<zenkit::World> WorldSession::load_world(const std::filesystem::path& path,
                                                      zenkit::GameVersion& version,
                                                      std::vector<std::string>* unknown_classes,
                                                      std::vector<std::string>* partial_classes,
                                                      std::vector<std::string>* reader_errors) {
	std::error_code ec;
	if (!std::filesystem::is_regular_file(path, ec)) {
		throw OfflineError("file_not_found", "brak pliku świata", {{"path", path.string()}});
	}
	// ZenKit pomija obiekty nieznanych klas i tylko to loguje; przechwytujemy te komunikaty, aby ostrzec o utracie danych.
	std::set<std::string> unknown;
	// ZB-11: ZenKit zapisuje w logu, gdy obiekt nie zostal odczytany w calosci ("Object not fully loaded: <klasa>").
	std::set<std::string> partial;
	struct LogGuard {
		bool unknown_pending = false; // nieznana klasa zgłoszona po ostatnim nieodczytanym korzeniu
		explicit LogGuard(std::set<std::string>* sink, std::set<std::string>* partial_sink, std::vector<std::string>* errors) {
			zenkit::Logger::set(zenkit::LogLevel::WARNING, [this, sink, partial_sink, errors](zenkit::LogLevel lvl, char const*, char const* msg) {
				static const std::string key = "Unknown object type: ";
				static const std::string partial_key = "Object not fully loaded: ";
				std::string m = msg ? msg : "";
				auto pos = m.find(key);
				if (pos != std::string::npos) {
					sink->insert(m.substr(pos + key.size()));
					unknown_pending = true;
				}
				// Korzeń nieznanej klasy ZenKit zgłasza dwa razy: „Unknown object type”, a po jego poddrzewie „Failed to parse root VOb”. Bez
				// poprzedzającej nieznanej klasy ten drugi komunikat jest prawdziwym błędem odczytu i zostaje na liście.
				if (m.find("Failed to parse root VOb") != std::string::npos && std::exchange(unknown_pending, false)) return;
				auto ppos = m.find(partial_key);
				if (ppos != std::string::npos) partial_sink->insert(m.substr(ppos + partial_key.size()));
				// ZB-11, A-02: błędy parsera nie mogą zniknąć po cichu. ZenKit część strat zgłasza tylko jako ostrzeżenia
				// (pominięta sekcja świata, nierozwiązana referencja, nadmiarowe bajty), więc zbieramy oba poziomy.
				if (!errors || (lvl != zenkit::LogLevel::ERROR && lvl != zenkit::LogLevel::WARNING) || ppos != std::string::npos) return;
				if (m.find("No MeshAndBsp section; assuming Gothic 2") != std::string::npos) return; // świat nieskompilowany: żadnej straty
				if (std::find(errors->begin(), errors->end(), m) == errors->end()) errors->push_back(m);
			});
		}
		~LogGuard() { zenkit::Logger::set_default(zenkit::LogLevel::ERROR); }
	} guard(&unknown, &partial, reader_errors);
	std::error_code ec_exists;
	if (!std::filesystem::is_regular_file(path, ec_exists)) {
		throw OfflineError("file_not_found", "brak pliku świata", {{"path", path.string()}});
	}
	try {
		auto reader = zenkit::Read::from(path);
		auto world = std::make_unique<zenkit::World>();
		version = world->load(reader.get());
		if (unknown_classes) unknown_classes->assign(unknown.begin(), unknown.end());
		if (partial_classes) partial_classes->assign(partial.begin(), partial.end());
		// Mover bez kluczy nie ma w pliku prędkości ani sposobu ruchu. Silnik zostawia wtedy wartości z konstruktora, a ZenKit zera, z którymi mover po dodaniu kluczy by nie ruszył.
	std::function<void(const std::shared_ptr<zenkit::VirtualObject>&)> visit = [&](const std::shared_ptr<zenkit::VirtualObject>& o) {
		if (auto* m = dynamic_cast<zenkit::VMover*>(o.get()); m && m->keyframes.empty()) {
			m->speed = 0.3f;
			m->lerp_mode = static_cast<zenkit::MoverLerpType>(1);
			m->speed_mode = static_cast<zenkit::MoverSpeedType>(1);
		}
		for (auto const& c : o->children) visit(c);
	};
	for (auto const& o : world->world_vobs) visit(o);
	return world;
	} catch (OfflineError&) {
		throw;
	} catch (std::exception const& e) {
		throw OfflineError("world_parse_failed", std::string("nie udało się odczytać świata: ") + e.what(),
		                   {{"path", path.string()}});
	}
}

json WorldSession::check_file_loads(const std::filesystem::path& path) {
	return audit_source(path);
}

json WorldSession::audit_source(const std::filesystem::path& path) {
	zenkit::GameVersion version {};
	std::vector<std::string> unknown;
	auto world = load_world(path, version, &unknown);
	std::string source;
	{
		std::ifstream in(path, std::ios::binary);
		source.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
		if (!in && !in.eof()) throw OfflineError("source_audit_failed", "nie można odczytać pliku źródłowego", {{"path", path.string()}});
	}
	const auto head = std::string_view(source).substr(0, 256);
	const bool ascii = head.find("\nASCII") != std::string_view::npos;
	const bool binsafe = head.find("\nBIN_SAFE") != std::string_view::npos;
	if (!ascii && !binsafe) return compare_archives(source, {}, {});
	// Siatki nie porównujemy (zapis zachowuje jej bajty), więc nie zajmuje pamięci w zapisie kontrolnym.
	world->world_mesh = {};
	world->world_bsp_tree = {};
	world->raw_mesh_and_bsp.clear();
	world->raw_mesh_and_bsp.shrink_to_fit();
	auto write = [&](bool packed) {
		struct Restore { ~Restore() { zenkit::VirtualObject::enable_packed_save(true); } } restore;
		zenkit::VirtualObject::enable_packed_save(packed);
		std::vector<std::byte> bytes;
		{
			auto out = zenkit::Write::to(&bytes);
			auto ar = zenkit::WriteArchive::to(out.get(), ascii ? zenkit::ArchiveFormat::ASCII : zenkit::ArchiveFormat::BINSAFE);
			std::shared_ptr<zenkit::Object> root(world.get(), [](zenkit::Object*) {});
			ar->write_object(root, version);
			if (binsafe) ar->write_header();
		}
		return std::string(reinterpret_cast<const char*>(bytes.data()), bytes.size());
	};
	const std::set<std::string> classes(unknown.begin(), unknown.end());
	// Oryginalne światy BIN_SAFE mają VOby spakowane, a ASCII ze Spacera niespakowane. Drugi wariant liczymy tylko, gdy pierwszy się nie zgadza.
	std::vector<std::string> variants;
	variants.push_back(write(!ascii));
	auto result = compare_archives(source, variants, classes);
	if (!result["ok"].get<bool>()) {
		variants.push_back(write(ascii));
		result = compare_archives(source, variants, classes);
	}
	return result;
}

std::unique_ptr<WorldSession> WorldSession::open(std::string session_id, const std::filesystem::path& path) {
	std::unique_ptr<WorldSession> s(new WorldSession());
	s->id_ = std::move(session_id);
	s->source_ = path;
	s->world_ = load_world(path, s->version_, &s->unknown_classes_, &s->partial_classes_, &s->reader_errors_);
	s->assign_ids_from_scratch();
	const auto table = id_table_path(path);
	std::error_code tec;
	if (std::filesystem::exists(table, tec)) {
		try {
			std::ifstream in(table);
			json t = json::parse(in);
			// ZB-14: nazwy w tabeli są w UTF-8; porównanie z obiektami świata idzie w bajtach CP1250.
				if (t.contains("entries") && t["entries"].is_array()) {
					for (auto& e : t["entries"]) {
						for (const char* f : {"name", "preset_name"}) {
							if (!e.is_object() || !e.contains(f) || !e[f].is_string()) continue;
							std::string engine;
							if (text_to_engine(e[f].get<std::string>(), engine)) e[f] = engine;
						}
					}
				}
				s->id_report_ = s->apply_id_table(t, sha256_file_hex(path));
		} catch (std::exception const& e) {
			s->id_report_ = json {{"error", "unreadable"}, {"detail", e.what()}};
		}
	}
	// Identyfikatory znanych VOb-ów w kolejności pliku liczymy po zastosowaniu tabeli, bo to one są teraz w sesji (G-07).
	s->source_vob_ids_ = s->vob_ids_preorder();
	return s;
}

std::unique_ptr<WorldSession> WorldSession::from_world(std::string session_id, std::unique_ptr<zenkit::World> world,
                                                       zenkit::GameVersion version) {
	std::unique_ptr<WorldSession> s(new WorldSession());
	s->id_ = std::move(session_id);
	s->world_ = std::move(world);
	s->version_ = version;
	s->assign_ids_from_scratch();
	return s;
}

void WorldSession::visit(
    const std::function<void(const VirtualObject&, const VirtualObject*, int)>& fn) const {
	std::function<void(const VirtualObject&, const VirtualObject*, int)> rec =
	    [&](const VirtualObject& o, const VirtualObject* parent, int depth) {
		    fn(o, parent, depth);
		    for (auto const& c : o.children) {
			    if (c) rec(*c, &o, depth + 1);
		    }
	    };
	for (auto const& r : world_->world_vobs) {
		if (r) rec(*r, nullptr, 0);
	}
}

// ---------------------------------------------------------------------------
// Trwałe identyfikatory VObów: tabela pomocnicza obok świata (<świat>.zbids.json).
// Plik ZEN nie jest zmieniany. Po wczytaniu każdy wpis tabeli jest dopasowywany do obiektu:
//  - dokładnie: ta sama nazwa, typ i pozycja (tolerancja 0,01) i jeden taki obiekt;
//  - po nazwie i typie: tylko gdy nie ma dokładnego trafienia i dokładnie jeden nieprzypisany kandydat;
//  - w pozostałych przypadkach (wielu kandydatów, brak) identyfikator NIE jest przypisywany.
// Obiekty bez dopasowania dostają nowe identyfikatory powyżej największego z tabeli.
// ---------------------------------------------------------------------------

std::filesystem::path WorldSession::id_table_path(const std::filesystem::path& world) {
	return std::filesystem::path(world.string() + ".zbids.json");
}

json WorldSession::id_table() const {
	// ZB-15: sciezka strukturalna kazdego obiektu (pozycje dzieci od korzenia): tozsamosc dla tej samej rewizji pliku.
	std::unordered_map<const VirtualObject*, std::string> path_of;
	std::function<void(const VirtualObject&, const std::string&)> rec = [&](const VirtualObject& o, const std::string& path) {
		path_of[&o] = path;
		size_t k = 0;
		for (auto const& c : o.children) {
			if (c) rec(*c, path + "." + std::to_string(k));
			++k;
		}
	};
	size_t r = 0;
	for (auto const& root : world_->world_vobs) {
		if (root) rec(*root, std::to_string(r));
		++r;
	}
	json entries = json::array();
	for (auto const& [id, sp] : by_id_) {
		(void)id;
		json e = vob_json(*sp, false);
		auto it = path_of.find(sp.get());
		e["path"] = it == path_of.end() ? json(nullptr) : json(it->second);
		entries.push_back(std::move(e));
	}
	return json {{"format", "zenbridge-ids"}, {"version", 2}, {"entries", entries}};
}

json WorldSession::apply_id_table(const json& table, const std::string& world_sha256) {
	json report = {{"file_entries", 0}, {"mode", "multi_criteria"}, {"matched", 0}, {"matched_by_path", 0},
	               {"matched_by_name_only", json::array()}, {"ambiguous", json::array()}, {"unmatched", json::array()},
	               {"duplicate_ids", json::array()}, {"cycles", json::array()}, {"structure_mismatch", json::array()}};
	if (!table.is_object() || !table.contains("entries") || !table["entries"].is_array()) {
		report["error"] = "bad_format";
		return report;
	}
	const json& entries = table["entries"];
	report["file_entries"] = entries.size();

	struct Live {
		std::shared_ptr<VirtualObject> sp;
		std::string name;
		std::string type;
		json pos;
		std::string path;  // ZB-15: sciezka strukturalna (indeksy pozycji dzieci od korzenia), np. "0.2.1"
	};
	std::vector<Live> live;
	live.reserve(by_id_.size());
	for (auto const& [oldid, sp] : by_id_) {
		(void)oldid;
		live.push_back({sp, std::string(sp->vob_name), std::string(vob_type_name(vob_type_of(*sp))), vec_json(sp->position), {}});
	}
	std::unordered_map<const VirtualObject*, size_t> index_of;
	for (size_t i = 0; i < live.size(); ++i) index_of[live[i].sp.get()] = i;
	{
		std::function<void(const VirtualObject&, const std::string&)> rec =
		    [&](const VirtualObject& o, const std::string& path) {
			    if (auto it = index_of.find(&o); it != index_of.end()) live[it->second].path = path;
			    size_t k = 0;
			    for (auto const& c : o.children) {
				    if (c) rec(*c, path + "." + std::to_string(k));
				    ++k;
			    }
		    };
		size_t r = 0;
		for (auto const& root : world_->world_vobs) {
			if (root) rec(*root, std::to_string(r));
			++r;
		}
	}

	auto num_of = [](const std::string& id) -> uint64_t {
		if (id.rfind("vob:", 0) != 0) return 0;
		try { return std::stoull(id.substr(4)); } catch (...) { return 0; }
	};
	uint64_t max_num = 0;
	for (auto const& e : entries) max_num = std::max(max_num, num_of(e.value("id", std::string())));

	auto same_pos = [](const json& a, const json& b) {
		if (!a.is_array() || !b.is_array() || a.size() != 3 || b.size() != 3) return false;
		for (size_t k = 0; k < 3; ++k) {
			if (std::fabs(a[k].get<double>() - b[k].get<double>()) > 0.01) return false;
		}
		return true;
	};

	// Rodzic kazdego zywego obiektu (indeks w live) i glebokosc wpisu tabeli: rodzice przed dziecmi.
	std::vector<int> parent_idx(live.size(), -1);
	for (size_t i = 0; i < live.size(); ++i) {
		auto pit = parent_of_.find(live[i].sp.get());
		if (pit != parent_of_.end() && pit->second) {
			if (auto it = index_of.find(pit->second); it != index_of.end()) parent_idx[i] = static_cast<int>(it->second);
		}
	}
	// ZB-28: powtorzone identyfikatory i cykle w rodzicach wykrywane PRZED dopasowaniem. Kazdy taki wpis jest
	// konfliktowy: raportowany (duplicate_ids / cycles) i nie dopasowywany, wiec nie zajmuje ID ani nie nadpisuje
	// innego wpisu w mapie rodzicow.
	std::map<std::string, size_t> id_count;
	for (auto const& e : entries) ++id_count[e.value("id", std::string())];
	std::set<std::string> duplicated;
	for (auto const& [tid, n] : id_count) {
		if (!tid.empty() && n > 1) duplicated.insert(tid);
	}
	std::map<std::string, std::string> table_parent;
	for (auto const& e : entries) {
		const std::string tid = e.value("id", std::string());
		if (tid.empty() || duplicated.count(tid)) continue;
		std::string pid;
		if (e.contains("parent_id") && e["parent_id"].is_string()) pid = e["parent_id"].get<std::string>();
		table_parent[tid] = pid;
	}
	std::set<std::string> cyclic;
	{
		std::map<std::string, int> state;  // 0 nieodwiedzony, 1 na biezacej sciezce, 2 gotowy
		for (auto const& [start, unused] : table_parent) {
			(void)unused;
			std::vector<std::string> path;
			std::string cur = start;
			while (!cur.empty() && table_parent.count(cur) && state[cur] == 0) {
				state[cur] = 1;
				path.push_back(cur);
				cur = table_parent[cur];
			}
			if (!cur.empty() && state[cur] == 1) {  // cykl: od cur do konca sciezki
				bool on = false;
				for (auto const& p : path) {
					if (p == cur) on = true;
					if (on) cyclic.insert(p);
				}
			}
			for (auto const& p : path) state[p] = 2;
		}
	}
	auto depth_of = [&](const std::string& id) {
		size_t d = 0;
		std::string cur = id;
		// ZB-15/ZB-28: w cyklu rodzicow nie wiecej krokow niz wpisow tabeli.
		while (!table_parent[cur].empty() && d <= table_parent.size()) { cur = table_parent[cur]; ++d; }
		return d;
	};
	std::vector<const json*> ordered;
	for (auto const& e : entries) ordered.push_back(&e);
	std::stable_sort(ordered.begin(), ordered.end(), [&](const json* a, const json* b) {
		return depth_of(a->value("id", std::string())) < depth_of(b->value("id", std::string()));
	});

	// ZB-15: tabela jest powiazana z rewizja pliku (SHA-256). Dla tej samej rewizji tozsamosc wynika z pozycji
	// strukturalnej w hierarchii (bez zgadywania). Dla zmienionego pliku dopasowanie wielokryterialne.
	const bool structural = !world_sha256.empty() && table.value("world_sha256", std::string()) == world_sha256;
	report["mode"] = structural ? "structural" : "multi_criteria";

	std::vector<char> claimed(live.size(), 0);
	std::vector<std::string> assigned(live.size());
	std::set<std::string> used_ids;
	std::set<std::string> resolved;  // identyfikatory juz jednoznacznie dopasowanych rodzicow
	auto claim = [&](size_t i, const std::string& tid) {
		claimed[i] = 1; assigned[i] = tid; used_ids.insert(tid); resolved.insert(tid);
	};
	std::unordered_map<std::string, size_t> path_index;
	std::map<std::pair<std::string, std::string>, std::vector<size_t>> by_name_type;
	if (structural) {
		for (size_t i = 0; i < live.size(); ++i) {
			if (!live[i].path.empty()) path_index.emplace(live[i].path, i);
		}
	} else {
		for (size_t i = 0; i < live.size(); ++i) by_name_type[{live[i].name, live[i].type}].push_back(i);
	}
	size_t matched_by_path = 0;
	for (const json* ep : ordered) {
		const json& e = *ep;
		const std::string tid = e.value("id", std::string());
		const std::string name = e.value("name", std::string());
		const std::string type = e.value("type", std::string());
		const json pos = e.contains("position") ? e["position"] : json();
		if (tid.empty() || !pos.is_array()) {
			report["unmatched"].push_back({{"id", tid}, {"reason", "bad_entry"}});
			continue;
		}
		if (duplicated.count(tid) || used_ids.count(tid)) {
			report["duplicate_ids"].push_back({{"id", tid}, {"name", name}});
			continue;
		}
		if (cyclic.count(tid)) {
			report["cycles"].push_back({{"id", tid}, {"name", name}});
			continue;
		}
		if (structural) {
			const std::string path = e.value("path", std::string());
			auto it = path.empty() ? path_index.end() : path_index.find(path);
			if (it == path_index.end()) {
				report["unmatched"].push_back({{"id", tid}, {"name", name}, {"reason", "no_object_at_path"}});
				continue;
			}
			const size_t i = it->second;
			if (claimed[i]) {
				report["duplicate_ids"].push_back({{"id", tid}, {"name", name}});
				continue;
			}
			if (live[i].name != name || live[i].type != type) {
				// Ta sama rewizja pliku, a pod sciezka lezy inny obiekt: nie przypisujemy ID, tylko zglaszamy.
				report["structure_mismatch"].push_back({{"id", tid}, {"name", name}, {"found_name", live[i].name},
				                                        {"found_type", live[i].type}});
				continue;
			}
			claim(i, tid);
			++matched_by_path;
			continue;
		}
		// Rodzic: korzen musi byc korzeniem. Gdy rodzic w tabeli zostal juz jednoznacznie dopasowany,
		// obiekt musi lezec pod nim. Gdy rodzic nie jest rozstrzygniety, warunku rodzica nie stosujemy
		// (nierozstrzygniety rodzic nie moze odcinac calego poddrzewa); nadal obowiazuje jednoznacznosc.
		const std::string want_parent = table_parent[tid];
		auto parent_ok = [&](size_t i) {
			const int p = parent_idx[i];
			if (want_parent.empty()) return p < 0;
			if (!resolved.count(want_parent)) return true;
			const std::string have = (p >= 0 && claimed[static_cast<size_t>(p)]) ? assigned[static_cast<size_t>(p)] : std::string();
			return have == want_parent;
		};
		std::vector<size_t> exact;
		std::vector<size_t> byname;
		if (auto nt = by_name_type.find({name, type}); nt != by_name_type.end()) {
			for (size_t i : nt->second) {
				if (claimed[i] || !parent_ok(i)) continue;
				byname.push_back(i);
				if (same_pos(live[i].pos, pos)) exact.push_back(i);
			}
		}
		if (exact.size() == 1) {
			claim(exact[0], tid);
			continue;
		}
		if (exact.size() > 1) {
			report["ambiguous"].push_back({{"id", tid}, {"name", name}, {"candidates", exact.size()}});
			continue;
		}
		if (byname.size() == 1) {
			claim(byname[0], tid);
			report["matched_by_name_only"].push_back({{"id", tid}, {"name", name}});
			continue;
		}
		report["unmatched"].push_back({{"id", tid}, {"name", name},
		                               {"reason", byname.empty() ? "not_found" : "several_candidates"}});
	}

	uint64_t matched = 0;
	id_of_.clear();
	by_id_.clear();
	parent_of_.clear();
	retained_.clear();
	next_id_ = max_num + 1;
	for (size_t i = 0; i < live.size(); ++i) {
		if (!claimed[i]) continue;
		id_of_[live[i].sp.get()] = assigned[i];
		retained_.push_back(live[i].sp);
		++matched;
	}
	reindex();
	report["matched"] = matched;
	report["matched_by_path"] = matched_by_path;
	report["new_objects"] = live.size() - matched;
	return report;
}

std::string WorldSession::allocate_id() {
	return "vob:" + std::to_string(next_id_++);
}

void WorldSession::assign_ids_from_scratch() {
	id_of_.clear();
	retained_.clear();
	by_id_.clear();
	parent_of_.clear();
	next_id_ = 1;
	reindex();
}

void WorldSession::reindex() {
	by_id_.clear();
	parent_of_.clear();
	std::function<void(const std::shared_ptr<VirtualObject>&, const VirtualObject*)> rec =
	    [&](const std::shared_ptr<VirtualObject>& obj, const VirtualObject* parent) {
		    if (!obj) return;
		    if (id_of_.find(obj.get()) == id_of_.end()) {
			    id_of_[obj.get()] = allocate_id();
			    retained_.push_back(obj);
		    }
		    by_id_[id_of_[obj.get()]] = obj;
		    parent_of_[obj.get()] = parent;
		    for (auto const& c : obj->children) {
			    rec(c, obj.get());
		    }
	    };
	for (auto const& r : world_->world_vobs) {
		rec(r, nullptr);
	}
}

void WorldSession::index_subtree(const std::shared_ptr<VirtualObject>& obj, const VirtualObject* parent) {
	if (!obj) return;
	if (id_of_.find(obj.get()) == id_of_.end()) {
		id_of_[obj.get()] = allocate_id();
		retained_.push_back(obj);
	}
	by_id_[id_of_[obj.get()]] = obj;
	parent_of_[obj.get()] = parent;
	for (auto const& ch : obj->children) index_subtree(ch, obj.get());
}

void WorldSession::unindex_subtree(const VirtualObject* obj) {
	if (!obj) return;
	for (auto const& ch : obj->children) unindex_subtree(ch.get());
	if (auto it = id_of_.find(obj); it != id_of_.end()) by_id_.erase(it->second);
	parent_of_.erase(obj);
}

std::string WorldSession::id_of(const VirtualObject* obj) const {
	auto it = id_of_.find(obj);
	return it == id_of_.end() ? std::string() : it->second;
}

std::shared_ptr<VirtualObject> WorldSession::shared_object(const std::string& id) const {
	auto it = by_id_.find(id);
	if (it == by_id_.end()) {
		throw OfflineError("unknown_object", "nieznany identyfikator obiektu", {{"id", id}});
	}
	return it->second;
}

const VirtualObject& WorldSession::object(const std::string& id) const {
	return *shared_object(id);
}

void WorldSession::require_edit(const char* operation) const {
	if (!edit_active_) {
		throw OfflineError("no_edit_session",
		                   std::string("operacja wymaga aktywnej sesji edycji: ") + operation,
		                   {{"hint", "wywołaj begin_edit"}});
	}
}

void WorldSession::record(ChangeRecord change) {
	// Zapis zmiany należy do ostatnio dodanej operacji.
	if (cursor_ > 0) ops_[cursor_ - 1].change = std::move(change);
}


void WorldSession::push_mesh_op(std::function<void()> undo, std::function<void()> redo) {
	push_op(std::move(undo), std::move(redo));
	ops_.back().mesh = true;
}

bool WorldSession::mesh_changed() const {
	if (mesh_uncertain_) return true;
	// Podmiana calej sekcji przynosi wlasne bajty silnika, wiec wczesniejsze zmiany siatki przestaja sie liczyc.
	bool changed = mesh_committed_;
	for (size_t i = 0; i < cursor_; ++i) {
		if (ops_[i].mesh_replace) changed = false;
		else if (ops_[i].mesh) changed = true;
	}
	return changed;
}

bool WorldSession::mesh_edit_savable() const {
	return mesh_changed() && !mesh_uncertain_ && !world_->raw_mesh_and_bsp.empty();
}

bool WorldSession::mesh_replaced() const {
	if (mesh_replaced_committed_) return true;
	for (size_t i = 0; i < cursor_; ++i) {
		if (ops_[i].mesh_replace) return true;
	}
	return false;
}

json WorldSession::replace_world_geometry(const std::filesystem::path& path) {
	require_edit("replace_world_geometry");
	std::error_code ec;
	if (!std::filesystem::is_regular_file(path, ec)) throw OfflineError("file_not_found", "plik zrodlowy geometrii nie istnieje", {{"source", path.string()}});
	zenkit::GameVersion donor_version {};
	std::vector<std::string> unknown, partial, errors;
	auto donor = load_world(path, donor_version, &unknown, &partial, &errors);
	require_clean_read(path, unknown, partial, errors, "podmiana geometrii");
	if (donor->raw_mesh_and_bsp.empty() || donor->world_mesh.geometry.empty() || donor->world_bsp_tree.nodes.empty()) {
		throw OfflineError("no_compiled_geometry", "plik nie zawiera skompilowanej geometrii (MeshAndBsp z siatka i drzewem BSP)",
		                   {{"source", path.string()}, {"polygons", donor->world_mesh.geometry.size()}, {"bsp_nodes", donor->world_bsp_tree.nodes.size()}});
	}
	if (donor_version != version_) throw OfflineError("game_version_mismatch", "geometria pochodzi z innej wersji gry niz swiat", {{"source", path.string()}});
	struct Section {
		zenkit::Mesh mesh;
		zenkit::BspTree bsp;
		std::vector<std::byte> raw;
	};
	auto other = std::make_shared<Section>(Section {std::move(donor->world_mesh), std::move(donor->world_bsp_tree), std::move(donor->raw_mesh_and_bsp)});
	const size_t before = world_->world_mesh.geometry.size();
	// Zamiana jest wlasna odwrotnoscia: undo i redo to ta sama operacja.
	auto swap_section = [this, other]() {
		std::swap(world_->world_mesh, other->mesh);
		std::swap(world_->world_bsp_tree, other->bsp);
		std::swap(world_->raw_mesh_and_bsp, other->raw);
	};
	MeshMutationGuard guard(*this);
	swap_section();
	push_mesh_op(swap_section, swap_section);
	ops_.back().mesh_replace = true;
	guard.release();
	record({"replace_world_geometry", "mesh", "geometry", json(before), json(world_->world_mesh.geometry.size())});
	return json {{"geometry", geometry_summary()}, {"bsp", bsp_summary()}, {"polygons_before", before}};
}

void WorldSession::push_op(std::function<void()> undo, std::function<void()> redo) {
	if (keep_redo_ && cursor_ < ops_.size()) {
		std::move(ops_.begin() + static_cast<std::ptrdiff_t>(cursor_), ops_.end(), std::back_inserter(kept_redo_));
		keep_redo_ = false;
	}
	++pushes_;
	ops_.erase(ops_.begin() + static_cast<std::ptrdiff_t>(cursor_), ops_.end()); // nowa operacja unieważnia redo
	// Każda zmiana siatki, także cofnięcie i ponowienie, unieważnia indeks raycast. Zbudowany wcześniej indeks
	// odnosi się do dawnych numerów trójkątów i wielokątów, więc po podmianie geometrii trafienia znikały (N16).
	auto invalidating = [this](std::function<void()> f) {
		return std::function<void()>([this, f = std::move(f)]() {
			grid_.reset();
			f();
		});
	};
	unsigned group = active_group_ ? active_group_ : ++group_counter_;
	ops_.push_back(Op {invalidating(std::move(undo)), invalidating(std::move(redo)), std::nullopt, group});
	grid_.reset();
	cursor_ = ops_.size();
}

void WorldSession::undo_all() {
	while (cursor_ > 0) {
		ops_[cursor_ - 1].undo();
		--cursor_;
	}
	ops_.clear();
}

json WorldSession::changes_report(size_t* count) const {
	json report = json::array();
	for (size_t i = 0; i < cursor_; ++i) {
		if (ops_[i].change) report.push_back(ops_[i].change->to_json());
	}
	if (count) *count = report.size();
	return report;
}

WorldSession::Slot WorldSession::slot_of(const std::shared_ptr<VirtualObject>& obj) const {
	Slot slot;
	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(obj.get()); it != parent_of_.end()) parent = it->second;
	const auto& list = parent ? by_id_.at(id_of(parent))->children : world_->world_vobs;
	if (parent) slot.parent = by_id_.at(id_of(parent));
	for (size_t i = 0; i < list.size(); ++i) {
		if (list[i].get() == obj.get()) {
			slot.index = i;
			break;
		}
	}
	return slot;
}

namespace {

// Klatki kluczowe zCMover sa w przestrzeni swiata, a klatka 0 to pozycja i obrot VOba (sprawdzone na 139 moverach
// OLDWORLD/NEWWORLD/ADDONWORLD). Silnik ustawia movera wedlug klatek, wiec kazda zmiana transformacji musi je objac.
void shift_mover_keyframes(VirtualObject& obj, float dx, float dy, float dz) {
	auto* mv = dynamic_cast<zenkit::VMover*>(&obj);
	if (!mv) return;
	for (auto& k : mv->keyframes) {
		k.position.x += dx;
		k.position.y += dy;
		k.position.z += dz;
	}
}

// Wywolywane po zmianie obj.position i/lub obj.rotation; old_* to stan sprzed zmiany.
void retarget_mover_keyframes(VirtualObject& obj, const zenkit::Vec3& old_pos, const zenkit::Mat3& old_rot) {
	auto* mv = dynamic_cast<zenkit::VMover*>(&obj);
	if (!mv || mv->keyframes.empty()) return;
	bool same_rotation = true;
	for (int j = 0; j < 3; ++j)
		for (unsigned i = 0; i < 3; ++i) same_rotation = same_rotation && obj.rotation.columns[j][i] == old_rot.columns[j][i];
	const auto& np = obj.position;
	if (same_rotation) {
		shift_mover_keyframes(obj, np.x - old_pos.x, np.y - old_pos.y, np.z - old_pos.z);
		return;
	}
	// d = nowy * stary^T (element (i,j) macierzy to columns[j][i]).
	double d[3][3] = {};
	for (int i = 0; i < 3; ++i)
		for (int j = 0; j < 3; ++j)
			for (int k = 0; k < 3; ++k)
				d[i][j] += double(obj.rotation.columns[k][static_cast<unsigned>(i)]) * double(old_rot.columns[k][static_cast<unsigned>(j)]);
	// Kwaternion macierzy d (metoda Shepperda).
	double w, x, y, z, tr = d[0][0] + d[1][1] + d[2][2];
	if (tr > 0) {
		double s = std::sqrt(tr + 1.0) * 2;
		w = 0.25 * s; x = (d[2][1] - d[1][2]) / s; y = (d[0][2] - d[2][0]) / s; z = (d[1][0] - d[0][1]) / s;
	} else if (d[0][0] > d[1][1] && d[0][0] > d[2][2]) {
		double s = std::sqrt(std::max(0.0, 1.0 + d[0][0] - d[1][1] - d[2][2])) * 2;
		w = (d[2][1] - d[1][2]) / s; x = 0.25 * s; y = (d[0][1] + d[1][0]) / s; z = (d[0][2] + d[2][0]) / s;
	} else if (d[1][1] > d[2][2]) {
		double s = std::sqrt(std::max(0.0, 1.0 + d[1][1] - d[0][0] - d[2][2])) * 2;
		w = (d[0][2] - d[2][0]) / s; x = (d[0][1] + d[1][0]) / s; y = 0.25 * s; z = (d[1][2] + d[2][1]) / s;
	} else {
		double s = std::sqrt(std::max(0.0, 1.0 + d[2][2] - d[0][0] - d[1][1])) * 2;
		w = (d[1][0] - d[0][1]) / s; x = (d[0][2] + d[2][0]) / s; y = (d[1][2] + d[2][1]) / s; z = 0.25 * s;
	}
	for (auto& k : mv->keyframes) {
		double p[3] = {k.position.x - double(old_pos.x), k.position.y - double(old_pos.y), k.position.z - double(old_pos.z)};
		double r[3] = {};
		for (int i = 0; i < 3; ++i) r[i] = d[i][0] * p[0] + d[i][1] * p[1] + d[i][2] * p[2];
		k.position = zenkit::Vec3(float(r[0] + np.x), float(r[1] + np.y), float(r[2] + np.z));
		// ZenGin zapisuje kwaternion, dla ktorego macierz VOba to R(q)^T, stad q' = q * sprzezenie(q_d).
		const double qw = k.rotation.w, qx = k.rotation.x, qy = k.rotation.y, qz = k.rotation.z;
		const double cx = -x, cy = -y, cz = -z;
		k.rotation.w = float(qw * w - qx * cx - qy * cy - qz * cz);
		k.rotation.x = float(qw * cx + qx * w + qy * cz - qz * cy);
		k.rotation.y = float(qw * cy - qx * cz + qy * w + qz * cx);
		k.rotation.z = float(qw * cz + qx * cy - qy * cx + qz * w);
	}
}

} // namespace

WorldSession::FieldSnapshot WorldSession::capture_fields(const VirtualObject& obj) {
	FieldSnapshot s {obj.vob_name, obj.preset_name, obj.visual, obj.visual ? obj.visual->name : std::string(),
	                 obj.show_visual, obj.cd_static, obj.cd_dynamic, obj.vob_static, obj.position, obj.rotation, obj.bbox};
	if (auto* mv = dynamic_cast<const zenkit::VMover*>(&obj)) {
		s.is_mover = true;
		s.keyframes = mv->keyframes;
	}
	return s;
}

void WorldSession::apply_fields(VirtualObject& obj, const FieldSnapshot& f) {
	obj.vob_name = f.name;
	obj.preset_name = f.preset;
	obj.visual = f.visual;
	if (obj.visual) obj.visual->name = f.visual_name;
	obj.show_visual = f.show_visual;
	obj.cd_static = f.cd_static;
	obj.cd_dynamic = f.cd_dynamic;
	obj.vob_static = f.vob_static;
	obj.position = f.position;
	obj.rotation = f.rotation;
	obj.bbox = f.bbox;
	if (f.is_mover) {
		if (auto* mv = dynamic_cast<zenkit::VMover*>(&obj)) mv->keyframes = f.keyframes;
	}
}

void WorldSession::push_field_op(const std::shared_ptr<VirtualObject>& obj, const FieldSnapshot& before) {
	FieldSnapshot after = capture_fields(*obj);
	push_op([obj, before]() { apply_fields(*obj, before); }, [obj, after]() { apply_fields(*obj, after); });
}

json WorldSession::vob_json(const VirtualObject& obj, bool detailed) const {
	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(&obj); it != parent_of_.end()) parent = it->second;
	json out = {
	    {"id", id_of(&obj)},
	    {"name", obj.vob_name},
	    {"type", std::string(vob_type_name(vob_type_of(obj)))},
	    {"visual", (obj.visual && !obj.visual->name.empty()) ? json(obj.visual->name) : json(nullptr)},
	    {"position", vec_json(obj.position)},
	    {"show_visual", obj.show_visual},
	    {"children_count", obj.children.size()},
	    {"parent_id", parent ? json(id_of(parent)) : json(nullptr)},
	};
	if (detailed) {
		out["rotation"] = rotation_json(obj.rotation);
		out["cd_static"] = obj.cd_static;
		out["cd_dynamic"] = obj.cd_dynamic;
		out["vob_static"] = obj.vob_static;
		out["preset_name"] = obj.preset_name;
		out["bbox"] = {{"min", vec_json(obj.bbox.min)}, {"max", vec_json(obj.bbox.max)}};
	}
	return out;
}

// ---------------------------------------------------------------------------
// Zapytania
// ---------------------------------------------------------------------------

json WorldSession::summary() const {
	size_t vobs = 0;
	visit([&](const VirtualObject&, const VirtualObject*, int) { ++vobs; });
	size_t points = world_->way_net ? world_->way_net->points.size() : 0;
	size_t edges = world_->way_net ? world_->way_net->edges.size() : 0;
	return json {
	    {"session", id_},
	    {"source", source_.string()},
	    {"game", game_name(version_)},
	    {"root_count", world_->world_vobs.size()},
	    {"vob_count", vobs},
	    {"waypoints", points},
	    {"waynet_edges", edges},
	    {"materials", world_->world_mesh.materials.size()},
	    {"in_edit", edit_active_},
	    {"unknown_classes", unknown_classes_},
	    {"partial_classes", partial_classes_},
	    {"reader_errors", reader_errors_},
	    {"retained_objects", retained_.size()},
	    {"pending_changes", [&] { size_t n = 0; (void)changes_report(&n); return n; }()},
	};
}

json WorldSession::find_vobs(std::optional<std::string> name_contains,
                             std::optional<std::string> type,
                             std::optional<std::string> visual_contains,
                             size_t limit, size_t offset) const {
	auto lower = [](std::string s) {
		for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
		return s;
	};
	// ZB-14: szukany tekst w UTF-8 porównujemy z bajtami świata (CP1250); gdy się nie da, zostaje oryginał.
	std::optional<std::string> needle;
	if (name_contains) {
		std::string engine;
		needle = lower(text_to_engine(*name_contains, engine) ? engine : *name_contains);
	}
	std::optional<std::string> vneedle = visual_contains ? std::optional(lower(*visual_contains)) : std::nullopt;
	if (type && !vob_type_from_name(*type)) {
		throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", *type}});
	}

	json matches = json::array();
	size_t total = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (needle && lower(o.vob_name).find(*needle) == std::string::npos) return;
		if (type && vob_type_name(vob_type_of(o)) != *type) return;
		if (vneedle && (!o.visual || lower(o.visual->name).find(*vneedle) == std::string::npos)) return;
		++total;
		if (total > offset && matches.size() < limit) matches.push_back(vob_json(o, false));
	});
	return json {{"total_matches", total}, {"returned", matches.size()}, {"offset", offset},
	             {"has_more", offset + matches.size() < total}, {"objects", matches}};
}

json WorldSession::hierarchy(std::optional<std::string> root_id, int max_depth) const {
	std::function<json(const VirtualObject&, int)> node = [&](const VirtualObject& o, int depth) {
		json n = vob_json(o, false);
		json kids = json::array();
		if (max_depth < 0 || depth < max_depth) {
			for (auto const& c : o.children) {
				if (c) kids.push_back(node(*c, depth + 1));
			}
		}
		n["children"] = kids;
		return n;
	};
	json roots = json::array();
	if (root_id) {
		roots.push_back(node(object(*root_id), 0));
	} else {
		for (auto const& r : world_->world_vobs) {
			if (r) roots.push_back(node(*r, 0));
		}
	}
	return json {{"max_depth", max_depth}, {"roots", roots}};
}

json WorldSession::get_object(const std::string& id) const {
	const auto& o = object(id);
	auto out = vob_json(o, true);
	if (o.visual) {
		out["visual_type"] = static_cast<int>(o.visual->type);
	}
	json props = json::object();
	for (auto const* p : class_properties_for(o)) props[p->name] = p->get(o);
	out["properties"] = props;
	out["has_ai"] = o.ai != nullptr;
	out["has_event_manager"] = o.event_manager != nullptr;
	return out;
}

json WorldSession::waynet_summary() const {
	const auto* wn = world_->way_net.get();
	size_t main_list = 0, fp_named = 0, wp_named = 0, isolated = 0;
	if (wn) {
		std::unordered_map<const zenkit::WayPoint*, size_t> degree;
		for (auto const& e : wn->edges) {
			if (e.first) degree[e.first.get()]++;
			if (e.second) degree[e.second.get()]++;
		}
		for (auto const& p : wn->points) {
			if (!p) continue;
			if (p->free_point) ++main_list;
			if (p->name.rfind("FP_", 0) == 0) ++fp_named;
			if (p->name.rfind("WP_", 0) == 0) ++wp_named;
			if (!degree.count(p.get())) ++isolated;
		}
	}
	return json {
	    {"present", wn != nullptr},
	    {"waypoints", wn ? wn->points.size() : 0},
	    {"edges", wn ? wn->edges.size() : 0},
	    // Punkty z listy głównej pliku (numWaypoints). ZenKit nazywa je free_point, ale to NIE potwierdza,
	    // że są to freepointy Gothica (patrz freepoint_report).
	    {"main_list_points", main_list},
	    {"fp_named_waypoints", fp_named},
	    {"wp_named_waypoints", wp_named},
	    {"isolated_waypoints", isolated},
	};
}

json WorldSession::list_waypoints(bool main_list_only, size_t limit, size_t offset) const {
	json items = json::array();
	size_t total = 0;
	const auto* wn = world_->way_net.get();
	if (wn) {
		std::unordered_map<const zenkit::WayPoint*, size_t> degrees;
		for (auto const& e : wn->edges) {
			if (e.first) degrees[e.first.get()]++;
			if (e.second) degrees[e.second.get()]++;
		}
		for (size_t i = 0; i < wn->points.size(); ++i) {
			const auto& p = wn->points[i];
			if (!p) continue;
			if (main_list_only && !p->free_point) continue;
			++total;
			if (total <= offset || items.size() >= limit) continue;
			size_t degree = degrees.count(p.get()) ? degrees[p.get()] : 0;
			items.push_back({
			    {"id", p->name},
			    {"name", p->name},
			    {"position", vec_json(p->position)},
			    {"direction", vec_json(p->direction)},
			    {"water_depth", p->water_depth},
			    {"under_water", p->under_water},
			    {"in_main_list", p->free_point},
			    {"edges", degree},
			});
		}
	}
	return json {{"total", total}, {"returned", items.size()}, {"offset", offset},
	             {"has_more", offset + items.size() < total}, {"items", items}};
}

json WorldSession::list_freepoints(size_t limit) const {
	json items = json::array();
	size_t total = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (vob_type_of(o) != zenkit::VirtualObjectType::zCVobSpot) return;
		++total;
		if (items.size() >= limit) return;
		auto j = vob_json(o, false);
		j["fp_named"] = o.vob_name.rfind("FP_", 0) == 0;
		items.push_back(j);
	});
	return json {{"total", total}, {"returned", items.size()}, {"items", items},
	             {"definition", "VOby zCVobSpot (w Gothicu freepointy FP_*); zgodnie z dokumentacją ZenKit zCVobSpot jest odpowiednikiem freepointu"}};
}

json WorldSession::freepoint_report() const {
	size_t spots = 0, spots_fp = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (vob_type_of(o) == zenkit::VirtualObjectType::zCVobSpot) {
			++spots;
			if (o.vob_name.rfind("FP_", 0) == 0) ++spots_fp;
		}
	});
	auto wn = waynet_summary();
	size_t wp_fp = wn["fp_named_waypoints"].get<size_t>();
	std::string verdict = "nierozstrzygnięte (brak danych FP_ w tym świecie)";
	if (spots_fp > 0 && wp_fp == 0) {
		verdict = "freepointy FP_* są VObami zCVobSpot; punkty WayNet to waypointy (zgodne z dokumentacją ZenKit)";
	} else if (wp_fp > 0 && spots_fp == 0) {
		verdict = "nazwy FP_* występują w WayNecie, nie w zCVobSpot; interpretacja wymaga ręcznej weryfikacji";
	} else if (wp_fp > 0 && spots_fp > 0) {
		verdict = "nazwy FP_* występują zarówno w zCVobSpot, jak i w WayNecie; interpretacja wymaga ręcznej weryfikacji";
	}
	return json {
	    {"vob_spots", spots},
	    {"vob_spots_fp_named", spots_fp},
	    {"waypoints", wn["waypoints"]},
	    {"waypoints_fp_named", wp_fp},
	    {"waypoints_wp_named", wn["wp_named_waypoints"]},
	    {"main_list_points", wn["main_list_points"]},
	    {"verdict", verdict},
	    {"status", "hipoteza: potwierdzenie wymaga prawdziwych światów (uruchom na kopii świata z gry)"},
	};
}

json WorldSession::list_properties(const std::string& id) const {
	const auto& o = object(id);
	json items = json::array();
	for (auto const* p : class_properties_for(o)) {
		items.push_back({{"name", p->name}, {"type", prop_kind_name(p->kind)}, {"class", p->owner_class},
		                 {"value", p->get(o)}});
	}
	return json {{"id", id}, {"type", std::string(vob_type_name(vob_type_of(o)))}, {"properties", items}};
}

namespace {
// Grupa materiału (zMAT_GROUP silnika): nazwa bez względu na wielkość liter albo liczba 0..6.
zenkit::MaterialGroup material_group_value(const json& value) {
	static const char* const names[] = {"UNDEFINED", "METAL", "STONE", "WOOD", "EARTH", "WATER", "SNOW"};
	if (value.is_string()) {
		std::string up = value.get<std::string>();
		for (auto& ch : up) ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
		for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); ++i) {
			if (up == names[i]) return static_cast<zenkit::MaterialGroup>(i);
		}
	} else if (value.is_number_integer()) {
		const auto v = value.get<long long>();
		if (v >= 0 && v <= 6) return static_cast<zenkit::MaterialGroup>(v);
	}
	throw OfflineError("invalid_params", "group: nazwa (UNDEFINED, METAL, STONE, WOOD, EARTH, WATER, SNOW) albo liczba 0..6");
}

json material_json(size_t index, const zenkit::Material& m) {
	return json {{"index", index}, {"name", m.name}, {"texture", m.texture},
	             {"color", json::array({m.color.r, m.color.g, m.color.b, m.color.a})},
	             {"smooth_angle", m.smooth_angle}, {"texture_anim_fps", m.texture_anim_fps},
	             {"disable_collision", m.disable_collision}, {"disable_lightmap", m.disable_lightmap},
	             {"dont_collapse", m.dont_collapse}, {"force_occluder", m.force_occluder},
	             {"ignore_sun", m.ignore_sun}, {"detail_object", m.detail_object},
	             {"group", static_cast<int>(m.group)},
	             {"texture_scale", {m.texture_scale.x, m.texture_scale.y}}, {"default_mapping", {m.default_mapping.x, m.default_mapping.y}},
	             {"texture_anim_map_mode", static_cast<int>(m.texture_anim_map_mode)},
	             {"texture_anim_map_dir", {m.texture_anim_map_dir.x, m.texture_anim_map_dir.y}},
	             {"detail_object_scale", m.detail_object_scale}, {"environment_mapping", m.environment_mapping},
	             {"environment_mapping_strength", m.environment_mapping_strength}, {"wave_mode", static_cast<int>(m.wave_mode)},
	             {"wave_speed", static_cast<int>(m.wave_speed)}, {"wave_max_amplitude", m.wave_max_amplitude},
	             {"wave_grid_size", m.wave_grid_size}, {"alpha_func", static_cast<int>(m.alpha_func)}};
}
} // namespace

json WorldSession::bsp_locate(nlohmann::json const& positions) const {
	// Liść BSP i sektory dla punktów. node_indices sektora to numery liści (indeksy w leaf_node_indices): potwierdzone w silniku
	// (zCVob::GetSectorNameVobIsIn zgodne dla wszystkich 2750 świateł statycznych NEWWORLD, F05, 2026-12-21).
	const auto& b = world_->world_bsp_tree;
	json out = json::array();
	std::vector<std::vector<size_t>> by_leaf(b.leaf_node_indices.size());
	std::map<std::uint64_t, size_t> leaf_ordinal;
	for (size_t k = 0; k < b.leaf_node_indices.size(); ++k) leaf_ordinal[b.leaf_node_indices[k]] = k;
	for (size_t i = 0; i < b.sectors.size(); ++i) {
		for (auto idx : b.sectors[i].node_indices) if (idx < by_leaf.size()) by_leaf[idx].push_back(i);
	}
	for (auto const& pos : positions) {
		if (!pos.is_array() || (pos.size() != 3 && pos.size() != 4)) throw OfflineError("invalid_params", "locate: każdy punkt to [x, y, z] albo [x, y, z, zasięg]");
		const float x = pos[0].get<float>(), y = pos[1].get<float>(), z = pos[2].get<float>();
		json item = {{"position", pos}};
		std::int32_t node = 0;
		for (size_t guard = 0; !b.nodes.empty() && node >= 0 && static_cast<size_t>(node) < b.nodes.size() && guard <= b.nodes.size(); ++guard) {
			auto const& n = b.nodes[static_cast<size_t>(node)];
			if (n.is_leaf()) break;
			const float side = n.plane.x * x + n.plane.y * y + n.plane.z * z - n.plane.w;
			node = side >= 0.0f ? n.front_index : n.back_index;
		}
		auto lo = (!b.nodes.empty() && node >= 0) ? leaf_ordinal.find(static_cast<std::uint64_t>(node)) : leaf_ordinal.end();
		item["leaf_node"] = lo == leaf_ordinal.end() ? json(nullptr) : json(node);
		item["leaf_ordinal"] = lo == leaf_ordinal.end() ? json(nullptr) : json(lo->second);
		json sectors = json::array();
		if (lo != leaf_ordinal.end() && lo->second < by_leaf.size()) for (auto s : by_leaf[lo->second]) sectors.push_back(b.sectors[s].name);
		item["sectors"] = sectors;
		item["sector"] = sectors.empty() ? json(nullptr) : sectors[0];
		if (pos.size() == 4 && !b.nodes.empty()) {
			// Jak AddVob w silniku: obiekt z bryłą brzegową (pozycja ± zasięg) trafia do wszystkich liści, które bryła dotyka; zwracamy PIERWSZY liść
			// przy przejściu w głąb z przodem przed tyłem oraz liczbę liści. zCVob::GetSectorNameVobIsIn patrzy na pierwszy liść obiektu.
			const float r = pos[3].get<float>();
			std::vector<std::int32_t> stack {0};
			std::vector<size_t> touched;
			while (!stack.empty()) {
				const std::int32_t at = stack.back();
				stack.pop_back();
				if (at < 0 || static_cast<size_t>(at) >= b.nodes.size()) continue;
				auto const& n = b.nodes[static_cast<size_t>(at)];
				if (n.is_leaf()) {
					auto it = leaf_ordinal.find(static_cast<std::uint64_t>(at));
					if (it != leaf_ordinal.end()) touched.push_back(it->second);
					continue;
				}
				const float d = n.plane.x * x + n.plane.y * y + n.plane.z * z - n.plane.w;
				const float reach = r * (std::fabs(n.plane.x) + std::fabs(n.plane.y) + std::fabs(n.plane.z));
				const bool front = d + reach >= 0.0f, back = d - reach < 0.0f;
				if (back) stack.push_back(n.back_index);
				if (front) stack.push_back(n.front_index);
			}
			item["bbox_leaf_count"] = touched.size();
			if (!touched.empty()) {
				item["bbox_first_leaf_ordinal"] = touched.front();
				json first = json::array();
				if (touched.front() < by_leaf.size()) for (auto s : by_leaf[touched.front()]) first.push_back(b.sectors[s].name);
				item["bbox_first_leaf_sectors"] = first;
			}
		}
		out.push_back(std::move(item));
	}
	return out;
}

json WorldSession::bsp_summary() const {
	const auto& b = world_->world_bsp_tree;
	json sectors = json::array();
	for (size_t i = 0; i < b.sectors.size(); ++i) {
		const auto& sc = b.sectors[i];
		sectors.push_back({{"index", i}, {"name", sc.name}, {"nodes", sc.node_indices.size()},
		                   {"portals", sc.portal_polygon_indices.size()}});
	}
	return {{"mode", b.mode == zenkit::BspTreeType::INDOOR ? "indoor" : "outdoor"}, {"nodes", b.nodes.size()}, {"leaves", b.leaf_node_indices.size()},
	        {"polygon_indices", b.polygon_indices.size()}, {"sector_count", sectors.size()}, {"sectors", sectors}};
}

json WorldSession::materials() const {
	json items = json::array();
	for (size_t i = 0; i < world_->world_mesh.materials.size(); ++i) {
		items.push_back(material_json(i, world_->world_mesh.materials[i]));
	}
	return json {{"count", items.size()}, {"items", items}};
}

json WorldSession::uv_analysis(float extreme_limit, size_t limit, const std::optional<UvLimits>& spacer) const {
	const auto& mesh = world_->world_mesh;
	size_t non_finite = 0, extreme = 0, flat_uv = 0, bad_feature = 0, checked = 0;
	json samples = json::array();
	auto note = [&](size_t pi, const char* kind) {
		if (samples.size() < limit) samples.push_back({{"polygon", pi}, {"problem", kind}});
	};
	for (size_t pi = 0; pi < mesh.geometry.size(); ++pi) {
		auto const& p = mesh.geometry[pi];
		if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_feature_indices.size()) continue;
		++checked;
		bool nf = false, ex = false, bf = false;
		float u0 = 0, v0 = 0;
		bool all_same = true;
		for (size_t i = 0; i < p.index_count; ++i) {
			auto fi = mesh.polygon_feature_indices[p.index_offset + i];
			if (fi >= mesh.features.size()) {
				bf = true;
				continue;
			}
			auto const& uv = mesh.features[fi].texture;
			if (!std::isfinite(uv.x) || !std::isfinite(uv.y)) {
				nf = true;
				continue;
			}
			if (std::fabs(uv.x) > extreme_limit || std::fabs(uv.y) > extreme_limit) ex = true;
			if (i == 0) {
				u0 = uv.x;
				v0 = uv.y;
			} else if (uv.x != u0 || uv.y != v0) {
				all_same = false;
			}
		}
		if (bf) { ++bad_feature; note(pi, "feature_index_out_of_range"); }
		if (nf) { ++non_finite; note(pi, "non_finite_uv"); }
		if (ex) { ++extreme; note(pi, "extreme_uv"); }
		if (!nf && !bf && all_same && p.index_count >= 3) { ++flat_uv; note(pi, "identical_uv_all_vertices"); }
	}
	if (spacer) {
		// Te same cztery kryteria i ta sama kolejność co MatManager::IsBadUV: na trzech pierwszych wierzchołkach wielokąta.
		std::map<std::string, size_t> by_reason;
		json bad = json::array();
		size_t considered = 0;
		for (size_t pi = 0; pi < mesh.geometry.size(); ++pi) {
			auto const& p = mesh.geometry[pi];
			if (p.index_count < 3 || p.index_offset + 3 > mesh.polygon_feature_indices.size() || p.index_offset + 3 > mesh.polygon_vertex_indices.size()) continue;
			if (p.flags.is_portal || p.flags.is_occluder) continue; // bez tekstury: UV nic nie znaczą
			if (spacer->ignore_no_collision && p.material < mesh.materials.size() && mesh.materials[p.material].disable_collision) continue;
			double v[3][3], uv[3][2];
			bool valid = true;
			for (size_t i = 0; i < 3; ++i) {
				const auto vi = mesh.polygon_vertex_indices[p.index_offset + i], fi = mesh.polygon_feature_indices[p.index_offset + i];
				if (vi >= mesh.vertices.size() || fi >= mesh.features.size()) { valid = false; break; }
				auto const& a = mesh.vertices[vi];
				auto const& t = mesh.features[fi].texture;
				v[i][0] = a.x; v[i][1] = a.y; v[i][2] = a.z; uv[i][0] = t.x; uv[i][1] = t.y;
			}
			if (!valid) continue;
			++considered;
			const char* reason = nullptr;
			double value = 0;
			double edge3[3], edge2[3]; // boki 01, 02, 12
			const int pairs[3][2] = {{0, 1}, {0, 2}, {1, 2}};
			for (int k = 0; k < 3; ++k) {
				double s3 = 0, s2 = 0;
				for (int c = 0; c < 3; ++c) s3 += (v[pairs[k][1]][c] - v[pairs[k][0]][c]) * (v[pairs[k][1]][c] - v[pairs[k][0]][c]);
				for (int c = 0; c < 2; ++c) s2 += (uv[pairs[k][1]][c] - uv[pairs[k][0]][c]) * (uv[pairs[k][1]][c] - uv[pairs[k][0]][c]);
				edge3[k] = std::sqrt(s3);
				edge2[k] = std::sqrt(s2);
			}
			auto angles = [](const double e[3]) {
				// kąty z twierdzenia cosinusów, posortowane; NaN dla trójkąta zdegenerowanego
				auto angle = [](double a, double b, double opposite) { return std::acos(std::clamp((a * a + b * b - opposite * opposite) / (2 * a * b), -1.0, 1.0)); };
				std::array<double, 3> out {angle(e[0], e[1], e[2]), angle(e[0], e[2], e[1]), angle(e[1], e[2], e[0])};
				std::sort(out.begin(), out.end());
				return out;
			};
			for (int i = 0; i < 3 && !reason; ++i) for (int c = 0; c < 2; ++c) if (std::fabs(uv[i][c]) > extreme_limit) { reason = "out_of_range"; value = uv[i][c]; }
			if (!reason) {
				value = 0.5 * std::fabs((uv[1][0] - uv[0][0]) * (uv[2][1] - uv[0][1]) - (uv[1][1] - uv[0][1]) * (uv[2][0] - uv[0][0]));
				if (value < spacer->min_area) reason = "area_too_small";
				else if (value > spacer->max_area) reason = "area_too_large";
			}
			if (!reason) {
				double lo = 999999.0, hi = 0.0;
				for (int k = 0; k < 3; ++k) if (edge3[k] > 1e-4) { lo = std::min(lo, edge2[k] / edge3[k]); hi = std::max(hi, edge2[k] / edge3[k]); }
				value = lo > 1e-6 ? hi / lo : 9999.0;
				if (value > spacer->max_stretch) reason = "stretched";
			}
			if (!reason) {
				const auto a = angles(edge3), b = angles(edge2);
				double worst = 0;
				for (int k = 0; k < 3; ++k) if (!std::isnan(a[k]) && !std::isnan(b[k])) worst = std::max(worst, std::fabs(a[k] - b[k]));
				value = worst * 180.0 / 3.14159265358979323846;
				if (value > spacer->max_angle_deg) reason = "distorted_angles";
			}
			if (!reason) continue;
			++by_reason[reason];
			if (bad.size() < limit) {
				bad.push_back({{"polygon", pi}, {"reason", reason}, {"value", value}, {"material", p.material < mesh.materials.size() ? mesh.materials[p.material].name : ""},
				               {"center", {(v[0][0] + v[1][0] + v[2][0]) / 3, (v[0][1] + v[1][1] + v[2][1]) / 3, (v[0][2] + v[1][2] + v[2][2]) / 3}}});
			}
		}
		size_t total = 0;
		for (auto const& r : by_reason) total += r.second;
		return json {{"polygons_checked", considered}, {"bad_polygons", total}, {"by_reason", by_reason}, {"returned", bad.size()}, {"polygons", bad},
		             {"limits", {{"max_coordinate", extreme_limit}, {"min_area", spacer->min_area}, {"max_area", spacer->max_area}, {"max_stretch", spacer->max_stretch}, {"max_angle_deg", spacer->max_angle_deg}}}};
	}
	return json {{"polygons_checked", checked}, {"non_finite_uv", non_finite}, {"extreme_uv", extreme},
	             {"identical_uv_polygons", flat_uv}, {"feature_index_out_of_range", bad_feature},
	             {"extreme_limit", extreme_limit}, {"samples", samples},
	             {"note", "heurystyka: jednakowe UV we wszystkich wierzchołkach to prawdopodobny błąd mapowania; nie ma odpowiednika w ZenGin (hipoteza)"}};
}

json WorldSession::camera_add_frame(const std::string& id, bool target, const json& frame, std::optional<size_t> index) {
	require_edit("camera_add_frame");
	auto obj = shared_object(id);
	if (!dynamic_cast<zenkit::VCutsceneCamera*>(obj.get())) throw OfflineError("not_a_camera", "obiekt nie jest kamerą fabularną (zCCSCamera)", {{"id", id}});
	const char* field = target ? "target_frames" : "position_frames";
	json list = find_class_property(*obj, field)->get(*obj);
	if (index && *index > list.size()) throw OfflineError("invalid_params", "index poza zakresem", {{"index", *index}, {"count", list.size()}});
	const size_t at = index.value_or(list.size());
	list.insert(list.begin() + static_cast<std::ptrdiff_t>(at), frame);
	const auto& camera = static_cast<const zenkit::VCutsceneCamera&>(*obj);
	const auto reference = target ? camera.target_trajectory_for : camera.trajectory_for;
	const bool relative = reference == zenkit::CameraCoordinateReference::OBJECT;
	if (relative && frame.is_object() && !frame.contains("original_pose")) {
		// originalPose w układzie kamery (trajectory_for = 1), bezwzględnie w układzie świata (0). Zgodne z danymi gry:
		// 16/16 klatek DialogCams.zen (obiekt) i 25/25 klatek kamer NEWWORLD i ADDONWORLD (świat).
		atomically([&]() -> json {
			set_property(id, field, list);
			json full = find_class_property(*obj, field)->get(*obj);
			auto const& f = target ? camera.target_frames[at] : camera.trajectory_frames[at];
			const float d[3] = {f->position.x - obj->position.x, f->position.y - obj->position.y, f->position.z - obj->position.z};
			json pose = json::array();
			for (int c = 0; c < 4; ++c) {
				for (int r = 0; r < 3; ++r) {
					float sum = 0;
					for (int k = 0; k < 3; ++k) sum += obj->rotation.columns[r][static_cast<unsigned>(k)] * (c < 3 ? f->rotation.columns[c][static_cast<unsigned>(k)] : d[k]);
					pose.push_back(sum);
				}
				pose.push_back(c < 3 ? 0.0f : 1.0f);
			}
			full[at]["original_pose"] = pose;
			return set_property(id, field, full);
		});
	} else {
		set_property(id, field, list);
	}
	return json {{"id", id}, {"frames", list.size()}, {"target", target}};
}

json WorldSession::camera_remove_frame(const std::string& id, bool target, size_t index) {
	require_edit("camera_remove_frame");
	auto obj = shared_object(id);
	if (!dynamic_cast<zenkit::VCutsceneCamera*>(obj.get())) throw OfflineError("not_a_camera", "obiekt nie jest kamerą fabularną (zCCSCamera)", {{"id", id}});
	const char* field = target ? "target_frames" : "position_frames";
	json list = find_class_property(*obj, field)->get(*obj);
	if (index >= list.size()) throw OfflineError("invalid_params", "index poza zakresem", {{"index", index}, {"count", list.size()}});
	list.erase(list.begin() + static_cast<std::ptrdiff_t>(index));
	set_property(id, field, list);
	return json {{"id", id}, {"frames", list.size()}, {"target", target}};
}

json WorldSession::export_mesh_obj(const std::filesystem::path& output, bool include_uv, bool include_normals, bool source) const {
	const auto& mesh = world_->world_mesh;
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik OBJ już istnieje; eksport nie nadpisuje plików", {{"output", output.string()}});
	}
	if (!source_.empty() && std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(source_, ec)) {
		throw OfflineError("output_is_source", "eksport nie może nadpisać pliku źródłowego");
	}
	// Plik .mtl obok OBJ: nazwy materiałów z 'usemtl' oraz tekstura każdego materiału (map_Kd), żeby
	// konwerter 3DS mógł zachować tekstury. Nie nadpisujemy istniejącego pliku.
	auto mtl_path = output;
	mtl_path.replace_extension(".mtl");
	// Nazwy materialow sa semantyczne w ZenGin (P:, PN:, PI: - portale; GHOSTOCCLUDER; S: - sekcje/tekstury),
	// wiec musza zostac dokladnie takie, jak w zrodle. Sufiks _<indeks> dodajemy tylko przy duplikacie nazwy,
	// zeby 'usemtl' i 'newmtl' pozostaly jednoznaczne.
	std::vector<std::string> mat_labels;
	{
		std::map<std::string, size_t> uses;
		std::vector<std::string> base;
		for (const auto& mat : mesh.materials) {
			auto name = mat.name.empty() ? std::string("MAT") : mat.name;
			// Prefiks sektora nadaje kompilator silnika na podstawie portali; w zrodle podwoilby sie.
			while (source && name.rfind("S:", 0) == 0 && name.find('_') != std::string::npos) name.erase(0, name.find('_') + 1);
			base.push_back(name);
			++uses[base.back()];
		}
		for (size_t i = 0; i < base.size(); ++i) {
			mat_labels.push_back(uses[base[i]] > 1 && !source ? base[i] + '_' + std::to_string(i) : base[i]);
		}
	}
	if (std::filesystem::exists(mtl_path, ec)) {
		throw OfflineError("output_exists", "plik MTL już istnieje; eksport nie nadpisuje plików", {{"output", mtl_path.string()}});
	}
	std::ofstream f(output, std::ios::binary);
	if (!f) throw OfflineError("write_failed", "nie można utworzyć pliku OBJ", {{"output", output.string()}});
	f.imbue(std::locale::classic());
	f << "# ZenBridge: eksport siatki swiata (tylko odczyt; swiat nie zostal zmieniony)\n";
	f << "mtllib " << mtl_path.filename().string() << '\n';
	{
		std::ofstream m(mtl_path, std::ios::binary);
		if (!m) throw OfflineError("write_failed", "nie można utworzyć pliku MTL", {{"output", mtl_path.string()}});
		m.imbue(std::locale::classic());
		m << "# ZenBridge: materialy eksportowanej siatki (tylko odczyt zrodla)\n";
		for (size_t i = 0; i < mesh.materials.size(); ++i) {
			const auto& mat = mesh.materials[i];
			m << "newmtl " << mat_labels[i] << "\nKd 1 1 1\n";
			if (!mat.texture.empty()) m << "map_Kd " << mat.texture << '\n';
		}
	}
	for (const auto& v : mesh.vertices) f << "v " << v.x << ' ' << v.y << ' ' << v.z << '\n';
	if (include_uv) for (const auto& ft : mesh.features) f << "vt " << ft.texture.x << ' ' << (1.0f - ft.texture.y) << '\n';
	if (include_normals) for (const auto& ft : mesh.features) f << "vn " << ft.normal.x << ' ' << ft.normal.y << ' ' << ft.normal.z << '\n';
	size_t faces = 0, skipped = 0;
	uint32_t current = UINT32_MAX;
	for (const auto& p : mesh.geometry) {
		if (source && p.flags.is_lod) continue;
		if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_vertex_indices.size() ||
		    p.index_offset + p.index_count > mesh.polygon_feature_indices.size()) {
			++skipped;
			continue;
		}
		bool ok = true;
		for (size_t i = 0; i < p.index_count; ++i) {
			if (mesh.polygon_vertex_indices[p.index_offset + i] >= mesh.vertices.size() ||
			    mesh.polygon_feature_indices[p.index_offset + i] >= mesh.features.size()) ok = false;
		}
		if (!ok) {
			++skipped;
			continue;
		}
		if (p.material != current) {
			current = p.material;
			f << "usemtl " << (current < mat_labels.size() ? mat_labels[current] : std::string("mat_") + std::to_string(current)) << '\n';
		}
		f << 'f';
		for (size_t i = 0; i < p.index_count; ++i) {
			auto vi = mesh.polygon_vertex_indices[p.index_offset + i] + 1;
			auto fi = mesh.polygon_feature_indices[p.index_offset + i] + 1;
			f << ' ' << vi;
			if (include_uv && include_normals) f << '/' << fi << '/' << fi;
			else if (include_uv) f << '/' << fi;
			else if (include_normals) f << "//" << fi;
		}
		f << '\n';
		++faces;
	}
	f.close();
	if (!f) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", "zapis pliku OBJ nie powiódł się");
	}
	return json {{"output", output.string()}, {"vertices", mesh.vertices.size()}, {"faces", faces}, {"skipped_polygons", skipped},
	             {"note", "OBJ: V odwrócone (1-v); format nie niesie lightmap ani flag wielokątów (hipoteza: import wymaga osobnej ścieżki)"}};
}

json WorldSession::get_polygon(size_t polygon) const {
	const auto& mesh = world_->world_mesh;
	if (polygon >= mesh.geometry.size()) throw OfflineError("unknown_polygon", "brak wielokąta", {{"polygon", polygon}, {"count", mesh.geometry.size()}});
	auto const& p = mesh.geometry[polygon];
	if (p.index_offset + p.index_count > mesh.polygon_vertex_indices.size() || p.index_offset + p.index_count > mesh.polygon_feature_indices.size()) {
		throw OfflineError("invalid_polygon", "indeksy wielokąta wykraczają poza tablice siatki", {{"polygon", polygon}});
	}
	json verts = json::array(), uvs = json::array(), normals = json::array(), features = json::array();
	for (size_t i = 0; i < p.index_count; ++i) {
		auto vi = mesh.polygon_vertex_indices[p.index_offset + i];
		auto fi = mesh.polygon_feature_indices[p.index_offset + i];
		verts.push_back(vi < mesh.vertices.size() ? vec_json(mesh.vertices[vi]) : json(nullptr));
		features.push_back(fi);
		if (fi < mesh.features.size()) {
			uvs.push_back(json::array({mesh.features[fi].texture.x, mesh.features[fi].texture.y}));
			normals.push_back(vec_json(mesh.features[fi].normal));
		} else {
			uvs.push_back(nullptr);
			normals.push_back(nullptr);
		}
	}
	json flags {{"portal", static_cast<int>(p.flags.is_portal)},       {"occluder", p.flags.is_occluder != 0},
	            {"sector", p.flags.is_sector != 0},                    {"sector_index", static_cast<int>(p.flags.sector_index)},
	            {"outdoor", p.flags.is_outdoor != 0},                  {"ghost_occluder", p.flags.is_ghost_occluder != 0},
	            {"dynamically_lit", p.flags.is_dynamically_lit != 0},  {"lod", p.flags.is_lod != 0}};
	return json {{"polygon", polygon}, {"material", p.material}, {"vertex_count", p.index_count}, {"vertices", verts},
	             {"uv", uvs}, {"normals", normals}, {"feature_indices", features},
	             {"lightmap", p.lightmap < 0 ? json(nullptr) : json(p.lightmap)}, {"flags", flags}};
}

json WorldSession::apply_uv_edits(const UvEdits& edits) {
	auto& mesh = world_->world_mesh;
	struct Saved {
		size_t polygon;
		std::vector<std::uint32_t> old_indices, new_indices;
	};
	std::vector<Saved> saved;
	size_t base = mesh.features.size();
	std::vector<zenkit::VertexFeature> added;
	for (auto const& [pi, uvs] : edits) {
		auto const& p = mesh.geometry[pi];
		Saved sv {pi, {}, {}};
		for (size_t i = 0; i < p.index_count; ++i) {
			auto fi = mesh.polygon_feature_indices[p.index_offset + i];
			sv.old_indices.push_back(fi);
			zenkit::VertexFeature f = fi < mesh.features.size() ? mesh.features[fi] : zenkit::VertexFeature {};
			f.texture = zenkit::Vec2(uvs[i][0], uvs[i][1]);
			sv.new_indices.push_back(static_cast<std::uint32_t>(base + added.size()));
			added.push_back(f);
		}
		saved.push_back(std::move(sv));
	}
	auto apply = [this, base](std::vector<zenkit::VertexFeature> const& add, std::vector<Saved> const& sv, bool use_new) {
		auto& m = world_->world_mesh;
		m.features.resize(base);
		if (use_new) {
			m.features.insert(m.features.end(), add.begin(), add.end());
		}
		for (auto const& e : sv) {
			auto const& p = m.geometry[e.polygon];
			auto const& idx = use_new ? e.new_indices : e.old_indices;
			for (size_t i = 0; i < idx.size(); ++i) m.polygon_feature_indices[p.index_offset + i] = idx[i];
		}
	};
	MeshMutationGuard guard(*this);
	apply(added, saved, true);
	push_mesh_op([apply, added, saved]() { apply(added, saved, false); }, [apply, added, saved]() { apply(added, saved, true); });
	guard.release();
	record({"set_polygon_uv", "poly", "uv", json(saved.size()), json(added.size())});
	return json {{"polygons", saved.size()}, {"features_added", added.size()}};
}

json WorldSession::set_polygon_uv(size_t polygon, const std::vector<std::array<float, 2>>& uvs) {
	require_edit("set_polygon_uv");
	auto& mesh = world_->world_mesh;
	if (polygon >= mesh.geometry.size()) throw OfflineError("unknown_polygon", "brak wielokąta", {{"polygon", polygon}});
	auto const& p = mesh.geometry[polygon];
	if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_feature_indices.size()) {
		throw OfflineError("invalid_polygon", "niepoprawny wielokąt", {{"polygon", polygon}});
	}
	if (uvs.size() != p.index_count) throw OfflineError("invalid_params", "liczba par UV musi równać się liczbie wierzchołków wielokąta", {{"expected", p.index_count}});
	for (auto const& uv : uvs) {
		if (!std::isfinite(uv[0]) || !std::isfinite(uv[1]) || std::fabs(uv[0]) > 1.0e6f || std::fabs(uv[1]) > 1.0e6f) {
			throw OfflineError("invalid_params", "UV muszą być skończone i mniejsze od 1e6");
		}
	}
	return apply_uv_edits({{polygon, uvs}});
}

json WorldSession::transform_uv(const std::vector<size_t>& polygons, const std::array<float, 2>& offset, const std::array<float, 2>& scale,
                                float rotate_degrees, const std::array<float, 2>& pivot) {
	require_edit("transform_uv");
	auto& mesh = world_->world_mesh;
	if (polygons.empty() || polygons.size() > 200000) throw OfflineError("invalid_params", "polygons: od 1 do 200000 pozycji");
	for (float v : {offset[0], offset[1], scale[0], scale[1], rotate_degrees, pivot[0], pivot[1]}) {
		if (!std::isfinite(v) || std::fabs(v) > 1.0e6f) throw OfflineError("invalid_params", "parametry UV muszą być skończone i < 1e6");
	}
	double rad = double(rotate_degrees) * 3.14159265358979323846 / 180.0;
	double cs = std::cos(rad), sn = std::sin(rad);
	UvEdits edits;
	for (size_t pi : polygons) {
		if (pi >= mesh.geometry.size()) throw OfflineError("unknown_polygon", "brak wielokąta", {{"polygon", pi}});
		auto const& p = mesh.geometry[pi];
		if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_feature_indices.size()) {
			throw OfflineError("invalid_polygon", "niepoprawny wielokąt", {{"polygon", pi}});
		}
		std::vector<std::array<float, 2>> uvs;
		for (size_t i = 0; i < p.index_count; ++i) {
			auto fi = mesh.polygon_feature_indices[p.index_offset + i];
			if (fi >= mesh.features.size()) throw OfflineError("invalid_polygon", "indeks cechy poza zakresem", {{"polygon", pi}});
			double u = (double(mesh.features[fi].texture.x) - pivot[0]) * scale[0];
			double v = (double(mesh.features[fi].texture.y) - pivot[1]) * scale[1];
			double ru = u * cs - v * sn, rv = u * sn + v * cs;
			uvs.push_back({static_cast<float>(ru + pivot[0] + offset[0]), static_cast<float>(rv + pivot[1] + offset[1])});
		}
		edits.emplace_back(pi, std::move(uvs));
	}
	return apply_uv_edits(edits);
}

json WorldSession::find_polygons(std::optional<size_t> material, const std::string& texture_contains, size_t limit, size_t offset) const {
	const auto& mesh = world_->world_mesh;
	auto lower = [](std::string t) {
		for (auto& c : t) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
		return t;
	};
	auto needle = lower(texture_contains);
	json items = json::array();
	size_t total = 0;
	for (size_t i = 0; i < mesh.geometry.size(); ++i) {
		auto const& poly = mesh.geometry[i];
		if (material && poly.material != *material) continue;
		if (!needle.empty()) {
			if (poly.material >= mesh.materials.size()) continue;
			if (lower(mesh.materials[poly.material].texture).find(needle) == std::string::npos) continue;
		}
		if (total >= offset && items.size() < limit) {
			items.push_back({{"polygon", i}, {"material", poly.material}, {"vertex_count", poly.index_count}});
		}
		++total;
	}
	return json {{"total", total}, {"returned", items.size()}, {"has_more", total > offset + items.size()}, {"items", items}};
}

namespace {
// Nazwa materiału wyznacza portale (P:, PN:, PI:), sektory (S:) i niewidoczne zasłony. Sektory są zapisane także w drzewie BSP,
// którego te polecenia nie zmieniają, więc taka zmiana dałaby siatkę niezgodną z drzewem.
bool is_structural_material(const std::string& name) {
	std::string up = name;
	for (auto& c : up) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
	for (const char* prefix : {"P:", "PN:", "PI:", "S:"}) {
		if (up.rfind(prefix, 0) == 0) return true;
	}
	return up.find("GHOSTOCCLUDER") != std::string::npos;
}

void refuse_structural_material(const std::string& from, const std::string& to) {
	if (from == to || (!is_structural_material(from) && !is_structural_material(to))) return;
	throw OfflineError("structural_material", "materiał portalu, sektora albo GHOSTOCCLUDER jest powiązany z drzewem BSP; zmień go w warsztacie geometrii i skompiluj świat (compile_geometry)",
	                   {{"from", from}, {"to", to}});
}
} // namespace

json WorldSession::set_polygon_material(const std::vector<size_t>& polygons, size_t material) {
	require_edit("set_polygon_material");
	auto& mesh = world_->world_mesh;
	if (material >= mesh.materials.size()) {
		throw OfflineError("unknown_material", "brak materiału o tym indeksie", {{"index", material}, {"count", mesh.materials.size()}});
	}
	if (polygons.empty() || polygons.size() > 200000) throw OfflineError("invalid_params", "polygons: od 1 do 200000 pozycji");
	std::vector<std::pair<size_t, std::uint32_t>> before;
	for (size_t i : polygons) {
		if (i >= mesh.geometry.size()) throw OfflineError("unknown_polygon", "brak wielokąta", {{"polygon", i}});
		const auto old = mesh.geometry[i].material;
		if (old < mesh.materials.size()) refuse_structural_material(mesh.materials[old].name, mesh.materials[material].name);
		before.emplace_back(i, old);
	}
	MeshMutationGuard guard(*this);
	for (size_t i : polygons) mesh.geometry[i].material = static_cast<std::uint32_t>(material);
	push_mesh_op(
	    [this, before]() {
		    for (auto const& [i, m] : before) world_->world_mesh.geometry[i].material = m;
	    },
	    [this, polygons, material]() {
		    for (size_t i : polygons) world_->world_mesh.geometry[i].material = static_cast<std::uint32_t>(material);
	    });
	guard.release();
	record({"set_polygon_material", "poly", "material", json(before.front().second), json(material)});
	return json {{"changed", polygons.size()}, {"material", material}};
}

// ---------------------------------------------------------------------------
// Presety świateł
// ---------------------------------------------------------------------------

namespace {
const char* const kLightPresetFields[] = {"light_type", "range", "color", "cone_angle", "is_static", "quality", "lensflare_fx", "on",
                                          "range_animation_scale", "range_animation_fps", "range_animation_smooth",
                                          "color_animation_list", "color_animation_fps", "color_animation_smooth", "can_move"};

json light_preset_json(const zenkit::VLight& l) {
	json out = json::object();
	for (const char* f : kLightPresetFields) {
		if (auto const* p = find_class_property(l, f)) out[f] = p->get(l);
	}
	return out;
}
void apply_preset_fields(zenkit::VLight& dst, const zenkit::VLight& src) {
	static_cast<zenkit::LightPreset&>(dst) = static_cast<const zenkit::LightPreset&>(src);
}
std::string visual_extension(const std::string& name) {
	std::string ext;
	if (auto dot = name.rfind('.'); dot != std::string::npos) {
		ext = name.substr(dot + 1);
		for (auto& c : ext) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
	}
	return ext;
}

// Klasa, którą silnik sam tworzy z nazwy modelu przy wczytywaniu VOba (zCVisual::LoadVisual). Potem czyta z pliku zapisany obiekt na jej miejsce,
// a przy innej klasie pomija fragment i zgłasza Fault: „class from file does not match class from 'objectUseThis'”; gra uruchomiona z dziennikiem
// zatrzymuje się wtedy na oknie błędu. W oryginalnych światach reguła nie ma wyjątków: we wszystkich 10 światach G2 i Nocy Kruka 36 970 modeli .3DS
// to zCProgMeshProto, a zCMesh ma tylko 52 obiekty zCVobLevelCompo. Pusty wynik: rozszerzenie, którego silnik nie zna.
std::optional<zenkit::VisualType> engine_visual_type(const VirtualObject& owner, const std::string& name) {
	const auto ext = visual_extension(name);
	if (ext == "3DS") return vob_type_of(owner) == zenkit::VirtualObjectType::zCVobLevelCompo ? zenkit::VisualType::MESH : zenkit::VisualType::MULTI_RESOLUTION_MESH;
	if (ext == "ASC" || ext == "MDS") return zenkit::VisualType::MODEL;
	if (ext == "MMS") return zenkit::VisualType::MORPH_MESH;
	if (ext == "PFX") return zenkit::VisualType::PARTICLE_EFFECT;
	if (ext == "TGA") return zenkit::VisualType::DECAL;
	return std::nullopt;
}

std::string upper_copy_ascii(std::string text) {
	for (auto& c : text) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
	return text;
}

bool visual_class_mismatch(const VirtualObject& o) {
	if (!o.visual || o.visual->name.empty()) return false;
	const auto expected = engine_visual_type(o, o.visual->name);
	return expected && *expected != o.visual->type;
}

const char* visual_class_name(zenkit::VisualType type) {
	switch (type) {
	case zenkit::VisualType::DECAL: return "zCDecal";
	case zenkit::VisualType::MESH: return "zCMesh";
	case zenkit::VisualType::MULTI_RESOLUTION_MESH: return "zCProgMeshProto";
	case zenkit::VisualType::PARTICLE_EFFECT: return "zCParticleFX";
	case zenkit::VisualType::AI_CAMERA: return "zCAICamera";
	case zenkit::VisualType::MODEL: return "zCModel";
	case zenkit::VisualType::MORPH_MESH: return "zCMorphMesh";
	default: return "?";
	}
}

std::shared_ptr<zenkit::Visual> make_visual_for(const VirtualObject& owner, const std::string& name) {
	const auto ext = visual_extension(name);
	auto type = engine_visual_type(owner, name).value_or(zenkit::VisualType::MESH);
	// Rozszerzenia plików skompilowanych: silnik nie wczyta ich z nazwy, ale zachowujemy dotychczasowy odczyt i zapis.
	if (ext == "MDL" || ext == "MDM") type = zenkit::VisualType::MODEL;
	else if (ext == "MMB") type = zenkit::VisualType::MORPH_MESH;
	else if (ext == "MRM") type = zenkit::VisualType::MULTI_RESOLUTION_MESH;
	std::shared_ptr<zenkit::Visual> v;
	switch (type) {
	case zenkit::VisualType::PARTICLE_EFFECT: v = std::make_shared<zenkit::VisualParticleEffect>(); break;
	case zenkit::VisualType::MODEL: v = std::make_shared<zenkit::VisualModel>(); break;
	case zenkit::VisualType::MORPH_MESH: v = std::make_shared<zenkit::VisualMorphMesh>(); break;
	case zenkit::VisualType::MULTI_RESOLUTION_MESH: v = std::make_shared<zenkit::VisualMultiResolutionMesh>(); break;
	case zenkit::VisualType::DECAL: v = std::make_shared<zenkit::VisualDecal>(); break;
	default: v = std::make_shared<zenkit::VisualMesh>(); break;
	}
	v->type = type;
	v->name = name;
	return v;
}

} // namespace

json WorldSession::script_references() const {
	struct Ref { const char* prop; const char* expect; };
	static const Ref kRefs[] = {{"instance", "C_ITEM"}, {"npc_instance", "C_NPC"}, {"pfx_name", "C_PARTICLEFX"},
	                            {"start_ai_state", "FUNCTION"}, {"function", "FUNCTION"}, {"condition_function", "FUNCTION"},
	                            // Funkcja stanu obiektu interaktywnego to przedrostek: skrypty mają NAZWA_S0 .. NAZWA_S4 (jak w kontroli Spacera).
	                            {"on_state_change_function", "FUNCTION_STATE"}};
	json out = json::array();
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		auto id = id_of(&o);
		for (auto const* cp : class_properties_for(o)) {
			for (auto const& r : kRefs) {
				if (cp->name != r.prop || cp->kind != PropKind::String) continue;
				auto v = cp->get(o);
				if (v.is_string() && !v.get<std::string>().empty()) {
					// zCPFXController zapisuje pusty efekt jako ".PFX" (pusta nazwa z rozszerzeniem): to nie odwołanie do skryptu
					if (cp->name == "pfx_name") {
						auto n = v.get<std::string>();
						for (auto& c : n) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
						if (n == ".PFX") continue;
					}
					out.push_back({{"id", id}, {"property", cp->name}, {"value", v}, {"expect", r.expect}});
				}
			}
		}
		// Wizualizacja efektu cząsteczkowego: nazwa pliku PFX to nazwa instancji C_PARTICLEFX.
		if (o.visual && o.visual->type == zenkit::VisualType::PARTICLE_EFFECT && !o.visual->name.empty()) {
			auto n = o.visual->name;
			if (auto dot = n.rfind('.'); dot != std::string::npos) n.resize(dot);
			out.push_back({{"id", id}, {"property", "visual"}, {"value", n}, {"expect", "C_PARTICLEFX"}});
		}
	});
	return out;
}

WorldSession::AuxState WorldSession::aux_snapshot() const {
	AuxState s;
	s.selections = selections_;
	for (auto const& [name, p] : light_presets_) s.light_presets[name] = std::make_shared<zenkit::VLight>(*p);
	return s;
}

void WorldSession::aux_restore(const AuxState& state) {
	selections_ = state.selections;
	light_presets_.clear();
	for (auto const& [name, p] : state.light_presets) light_presets_[name] = std::make_shared<zenkit::VLight>(*p);
}

json WorldSession::light_presets() const {
	json items = json::array();
	std::map<std::string, size_t> usage;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (auto const* l = dynamic_cast<const zenkit::VLight*>(&o); l && !l->preset.empty()) usage[l->preset]++;
	});
	for (auto const& [name, p] : light_presets_) {
		items.push_back({{"name", name}, {"used_by_lights", usage.count(name) ? usage[name] : 0}, {"data", light_preset_json(*p)}});
	}
	json unknown = json::array();
	for (auto const& [name, n] : usage) {
		if (!light_presets_.count(name)) unknown.push_back({{"name", name}, {"lights", n}});
	}
	return json {{"count", items.size()}, {"items", items}, {"names_used_without_preset", unknown},
	             {"note", "biblioteka ZenBridge (nie plik presetów silnika); preset działa przez pole preset (lightPresetInUse) świateł"}};
}

json WorldSession::light_preset_create(const std::string& name, const std::optional<std::string>& from_id, const json& overrides) {
	if (name.empty() || name.size() > 128) throw OfflineError("invalid_params", "nazwa presetu: 1..128 znaków");
	if (light_presets_.count(name)) throw OfflineError("preset_exists", "preset o tej nazwie już istnieje", {{"name", name}});
	auto p = std::make_shared<zenkit::VLight>();
	if (from_id) {
		auto obj = shared_object(*from_id);
		auto* l = dynamic_cast<zenkit::VLight*>(obj.get());
		if (!l) throw OfflineError("not_a_light", "obiekt nie jest światłem (zCVobLight)", {{"id", *from_id}});
		apply_preset_fields(*p, *l);
	}
	p->preset = name;
	if (!overrides.is_null() && !overrides.is_object()) throw OfflineError("invalid_params", "overrides musi być obiektem");
	for (auto it = overrides.begin(); it != overrides.end() && overrides.is_object(); ++it) {
		auto const* prop = find_class_property(*p, it.key());
		bool allowed = prop && std::find_if(std::begin(kLightPresetFields), std::end(kLightPresetFields),
		                                    [&](const char* f) { return it.key() == f; }) != std::end(kLightPresetFields);
		if (!allowed) throw OfflineError("unknown_field", "nieobsługiwane pole presetu", {{"field", it.key()}});
		prop->set(*p, it.value());
	}
	light_presets_[name] = p;
	return json {{"name", name}, {"data", light_preset_json(*p)}};
}

json WorldSession::light_preset_set(const std::string& name, const std::string& field, const json& value) {
	auto it = light_presets_.find(name);
	if (it == light_presets_.end()) throw OfflineError("unknown_preset", "brak presetu", {{"name", name}});
	bool allowed = std::find_if(std::begin(kLightPresetFields), std::end(kLightPresetFields), [&](const char* f) { return field == f; }) !=
	               std::end(kLightPresetFields);
	auto const* prop = find_class_property(*it->second, field);
	if (!allowed || !prop) throw OfflineError("unknown_field", "nieobsługiwane pole presetu", {{"field", field}});
	json before = prop->get(*it->second);
	prop->set(*it->second, value);
	return json {{"name", name}, {"field", field}, {"before", before}, {"after", prop->get(*it->second)}};
}

json WorldSession::light_preset_delete(const std::string& name) {
	if (light_presets_.erase(name) == 0) throw OfflineError("unknown_preset", "brak presetu", {{"name", name}});
	return json {{"deleted", name}};
}

json WorldSession::light_preset_update_from_vob(const std::string& name, const std::string& from_id) {
	auto it = light_presets_.find(name);
	if (it == light_presets_.end()) throw OfflineError("unknown_preset", "brak presetu", {{"name", name}});
	auto obj = shared_object(from_id);
	auto* l = dynamic_cast<zenkit::VLight*>(obj.get());
	if (!l) throw OfflineError("not_a_light", "obiekt nie jest światłem (zCVobLight)", {{"id", from_id}});
	apply_preset_fields(*it->second, *l);
	it->second->preset = name;
	return json {{"name", name}, {"data", light_preset_json(*it->second)}};
}

json WorldSession::light_preset_apply(const std::string& name, const std::vector<std::string>& ids) {
	require_edit("light_preset_apply");
	auto it = light_presets_.find(name);
	if (it == light_presets_.end()) throw OfflineError("unknown_preset", "brak presetu", {{"name", name}});
	std::vector<std::shared_ptr<zenkit::VLight>> targets;
	if (ids.empty()) {
		visit([&](const VirtualObject& o, const VirtualObject*, int) {
			if (auto const* l = dynamic_cast<const zenkit::VLight*>(&o); l && l->preset == name) {
				targets.push_back(std::dynamic_pointer_cast<zenkit::VLight>(shared_object(id_of(&o))));
			}
		});
	} else {
		for (auto const& id : ids) {
			auto l = std::dynamic_pointer_cast<zenkit::VLight>(shared_object(id));
			if (!l) throw OfflineError("not_a_light", "obiekt nie jest światłem (zCVobLight)", {{"id", id}});
			targets.push_back(l);
		}
	}
	auto preset = it->second;
	return atomically([&]() {
		json changed = json::array();
		for (auto const& l : targets) {
			zenkit::LightPreset before = *l;
			zenkit::LightPreset after = *preset;
			after.preset = name;
			json fb = light_preset_json(*l);
			static_cast<zenkit::LightPreset&>(*l) = after;
			push_op([l, before]() { static_cast<zenkit::LightPreset&>(*l) = before; },
			        [l, after]() { static_cast<zenkit::LightPreset&>(*l) = after; });
			record({"light_preset_apply", id_of(l.get()), "preset", fb, light_preset_json(*l)});
			changed.push_back(id_of(l.get()));
		}
		return json {{"preset", name}, {"applied", changed.size()}, {"ids", changed}};
	});
}

json WorldSession::light_presets_export() const {
	json items = json::object();
	for (auto const& [name, p] : light_presets_) items[name] = light_preset_json(*p);
	return json {{"format", "zenbridge-light-presets-1"}, {"presets", items}};
}

json WorldSession::light_presets_import(const json& data, bool overwrite) {
	if (!data.is_object() || data.value("format", "") != "zenbridge-light-presets-1" || !data.contains("presets") ||
	    !data["presets"].is_object()) {
		throw OfflineError("invalid_params", "oczekiwano danych zenbridge-light-presets-1");
	}
	// Najpierw walidacja na kopii, potem zatwierdzenie (atomowo).
	std::map<std::string, std::shared_ptr<zenkit::VLight>> staged;
	for (auto it = data["presets"].begin(); it != data["presets"].end(); ++it) {
		if (it.key().empty() || it.key().size() > 128) throw OfflineError("invalid_params", "nazwa presetu: 1..128 znaków");
		if (!overwrite && light_presets_.count(it.key())) throw OfflineError("preset_exists", "preset już istnieje", {{"name", it.key()}});
		auto p = std::make_shared<zenkit::VLight>();
		p->preset = it.key();
		if (!it.value().is_object()) throw OfflineError("invalid_params", "dane presetu muszą być obiektem", {{"name", it.key()}});
		for (auto f = it.value().begin(); f != it.value().end(); ++f) {
			bool allowed = std::find_if(std::begin(kLightPresetFields), std::end(kLightPresetFields), [&](const char* n) { return f.key() == n; }) !=
			               std::end(kLightPresetFields);
			auto const* prop = find_class_property(*p, f.key());
			if (!allowed || !prop) throw OfflineError("unknown_field", "nieobsługiwane pole presetu", {{"name", it.key()}, {"field", f.key()}});
			prop->set(*p, f.value());
		}
		staged[it.key()] = p;
	}
	for (auto& [k, v] : staged) light_presets_[k] = v;
	return json {{"imported", staged.size()}};
}

json WorldSession::set_material(size_t index, const std::string& field, const json& value) {
	require_edit("set_material");
	auto& mats = world_->world_mesh.materials;
	if (index >= mats.size()) {
		throw OfflineError("unknown_material", "brak materiału o tym indeksie", {{"index", index}, {"count", mats.size()}});
	}
	// Edycja na kopii roboczej: błąd walidacji nie zostawia materiału w stanie częściowym.
	zenkit::Material work = mats[index];
	auto& m = work;
	zenkit::Material before_copy = m;
	json before = material_json(index, m);
	auto str = [&](std::string& dst, bool allow_empty) {
		if (!value.is_string()) throw OfflineError("invalid_params", field + " musi być tekstem");
		auto v = value.get<std::string>();
		if (v.size() > 1024 || (!allow_empty && v.empty())) throw OfflineError("invalid_params", field + ": niepoprawna długość");
		for (unsigned char ch : v) {
			if (ch < 0x20 || ch == 0x7f) throw OfflineError("invalid_params", field + ": znaki sterujące");
		}
		dst = text_in_engine_bytes(json(v)).get<std::string>();
	};
	auto boolean = [&](bool& dst) {
		if (!value.is_boolean()) throw OfflineError("invalid_params", field + " musi być wartością logiczną");
		dst = value.get<bool>();
	};
	auto number = [&](float& dst, float lo, float hi) {
		if (!value.is_number()) throw OfflineError("invalid_params", field + " musi być liczbą");
		double v = value.get<double>();
		if (!std::isfinite(v) || v < lo || v > hi) throw OfflineError("invalid_params", field + ": wartość poza zakresem");
		dst = static_cast<float>(v);
	};
	auto pair = [&](zenkit::Vec2& dst, float lo, float hi) {
		if (!value.is_array() || value.size() != 2 || !value[0].is_number() || !value[1].is_number()) throw OfflineError("invalid_params", field + ": wymagane [x,y]");
		const double x = value[0].get<double>(), y = value[1].get<double>();
		if (!std::isfinite(x) || !std::isfinite(y) || x < lo || x > hi || y < lo || y > hi) throw OfflineError("invalid_params", field + ": wartość poza zakresem");
		dst = zenkit::Vec2(static_cast<float>(x), static_cast<float>(y));
	};
	auto choice = [&](int count) {
		if (!value.is_number_integer() || value.get<int>() < 0 || value.get<int>() >= count) {
			throw OfflineError("invalid_params", field + ": liczba całkowita 0.." + std::to_string(count - 1));
		}
		return value.get<int>();
	};
	if (field == "name") {
		str(m.name, false);
		refuse_structural_material(before_copy.name, m.name);
	}
	else if (field == "texture") str(m.texture, true);
	else if (field == "detail_object") str(m.detail_object, true);
	else if (field == "disable_collision") boolean(m.disable_collision);
	else if (field == "disable_lightmap") boolean(m.disable_lightmap);
	else if (field == "dont_collapse") boolean(m.dont_collapse);
	else if (field == "force_occluder") boolean(m.force_occluder);
	else if (field == "ignore_sun") boolean(m.ignore_sun);
	else if (field == "smooth_angle") number(m.smooth_angle, 0.0f, 360.0f);
	else if (field == "texture_anim_fps") number(m.texture_anim_fps, 0.0f, 1000.0f);
	else if (field == "group") m.group = material_group_value(value);
	else if (field == "texture_scale") pair(m.texture_scale, -1.0e6f, 1.0e6f);
	else if (field == "default_mapping") pair(m.default_mapping, -1.0e6f, 1.0e6f);
	else if (field == "texture_anim_map_dir") pair(m.texture_anim_map_dir, -1000.0f, 1000.0f);
	else if (field == "texture_anim_map_mode") m.texture_anim_map_mode = static_cast<zenkit::AnimationMapping>(choice(2));
	else if (field == "detail_object_scale") number(m.detail_object_scale, 0.0f, 1000.0f);
	else if (field == "environment_mapping") boolean(m.environment_mapping);
	else if (field == "environment_mapping_strength") number(m.environment_mapping_strength, 0.0f, 1.0f);
	else if (field == "wave_mode") m.wave_mode = static_cast<zenkit::WaveMode>(choice(8));
	else if (field == "wave_speed") m.wave_speed = static_cast<zenkit::WaveSpeed>(choice(4));
	else if (field == "wave_max_amplitude") number(m.wave_max_amplitude, 0.0f, 10000.0f);
	else if (field == "wave_grid_size") number(m.wave_grid_size, 0.0f, 100000.0f);
	else if (field == "alpha_func") m.alpha_func = static_cast<zenkit::AlphaFunction>(choice(7));
	else if (field == "color") {
		if (!value.is_array() || value.size() != 4) throw OfflineError("invalid_params", "color: wymagane [r,g,b,a]");
		for (size_t i = 0; i < 4; ++i) {
			if (!value[i].is_number_integer() || value[i].get<int>() < 0 || value[i].get<int>() > 255) {
				throw OfflineError("invalid_params", "color: składowe to liczby całkowite 0..255");
			}
			m.color[static_cast<unsigned>(i)] = static_cast<unsigned char>(value[i].get<int>());
		}
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole materiału",
		                   {{"field", field}, {"supported", json::array({"name", "texture", "detail_object", "color", "group", "smooth_angle", "texture_anim_fps", "disable_collision", "disable_lightmap", "dont_collapse", "force_occluder", "ignore_sun", "texture_scale", "default_mapping", "texture_anim_map_mode", "texture_anim_map_dir", "detail_object_scale", "environment_mapping", "environment_mapping_strength", "wave_mode", "wave_speed", "wave_max_amplitude", "wave_grid_size", "alpha_func"})}});
	}
	zenkit::Material after_copy = m;
	MeshMutationGuard guard(*this);
	world_->world_mesh.materials[index] = after_copy;
	push_mesh_op([this, index, before_copy]() { world_->world_mesh.materials[index] = before_copy; },
	        [this, index, after_copy]() { world_->world_mesh.materials[index] = after_copy; });
	guard.release();
	json after = material_json(index, m);
	record({"set_material", "mat:" + std::to_string(index), field, before, after});
	return json {{"index", index}, {"before", before}, {"after", after}};
}

json WorldSession::geometry_summary() const {
	const auto& mesh = world_->world_mesh;
	json bbox = nullptr;
	if (!mesh.vertices.empty()) {
		zenkit::Vec3 lo = mesh.vertices.front();
		zenkit::Vec3 hi = lo;
		for (const auto& v : mesh.vertices) {
			lo = {std::min(lo.x, v.x), std::min(lo.y, v.y), std::min(lo.z, v.z)};
			hi = {std::max(hi.x, v.x), std::max(hi.y, v.y), std::max(hi.z, v.z)};
		}
		bbox = {{"min", vec_json(lo)}, {"max", vec_json(hi)}};
	}
	return json {
	    {"vertices", mesh.vertices.size()},
	    {"polygons", mesh.geometry.size()},
	    {"features", mesh.features.size()},
	    {"lightmaps", mesh.lightmaps.size()},
	    {"materials", mesh.materials.size()},
	    {"bounding_box", bbox},
	};
}

json WorldSession::validate() const {
	json issues = json::array();
	std::map<std::string, size_t> counts;
	auto add = [&](const char* severity, const std::string& id, const std::string& msg, const char* code = "other") {
		issues.push_back({{"severity", severity}, {"id", id}, {"message", msg}, {"code", code}});
		++counts[code];
	};
	// Zjawiska powszechne w prawidłowych światach Gothica liczymy zbiorczo, bez pozycji na liście (nie są ostrzeżeniami).
	size_t empty_names = 0, show_visual_without_visual = 0, rotation_drift = 0;
	float max_drift = 0;
	std::vector<std::string> drift_examples;
	std::set<std::string> seen;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		std::string id = id_of(&o);
		if (!seen.insert(id).second) add("error", id, "zduplikowany identyfikator");
		if (!by_id_.count(id)) add("error", id, "obiekt nie jest zindeksowany");
		for (float f : {o.position.x, o.position.y, o.position.z}) {
			if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
				add("error", id, "pozycja poza zakresem lub nieskończona");
				break;
			}
		}
		{
			float dev = rotation_deviation(o.rotation);
			if (rotation_corrupt(o.rotation)) {
				add("error", id, "macierz obrotu jest uszkodzona (NaN/inf, zdegenerowana albo absurdalna skala)", "rotation_corrupt");
			} else if (dev > kOrthoTolerance) {
				++rotation_drift; // zastane odchylenie: dane oryginalne, bez normalizacji
				max_drift = std::max(max_drift, dev);
				if (drift_examples.size() < 5) drift_examples.push_back(id);
			}
		}
		if (o.vob_name.empty()) ++empty_names;
		{
			const auto& b = o.bbox;
			bool finite = std::isfinite(b.min.x) && std::isfinite(b.min.y) && std::isfinite(b.min.z) &&
			              std::isfinite(b.max.x) && std::isfinite(b.max.y) && std::isfinite(b.max.z);
			if (!finite) add("error", id, "bbox zawiera NaN/inf");
			else if (b.min.x > b.max.x || b.min.y > b.max.y || b.min.z > b.max.z) add("warning", id, "bbox odwrócony (min > max)");
		}
		if (o.show_visual && (!o.visual || o.visual->name.empty())) ++show_visual_without_visual;
		if (visual_class_mismatch(o)) {
			// Zastana niezgodność (np. świat z 1.0.0-rc.2) nie blokuje zapisu, bo dotąd nie blokowała; nowa jest błędem. Naprawia obie repair_world.
			const bool inherited = !visual_baseline_ || visual_baseline_->count(id);
			add(inherited ? "warning" : "error", id,
			    std::string("klasa wizualizacji ") + visual_class_name(o.visual->type) + " nie pasuje do " + o.visual->name + " (silnik tworzy " +
			        visual_class_name(*engine_visual_type(o, o.visual->name)) + "); gra może zatrzymać się przy wczytywaniu świata",
			    "visual_class_mismatch");
		}
		// Silnik zgłasza Fault „could not load visual '.PFX'”; w oryginalnych światach każdy kontroler ma efekt.
		if (auto const* pfx = dynamic_cast<const zenkit::VParticleEffectController*>(&o); pfx && (pfx->pfx_name.empty() || upper_copy_ascii(pfx->pfx_name) == ".PFX")) {
			add("warning", id, "zCPFXController bez nazwy efektu (pfx_name); gra zgłosi błąd przy wczytywaniu świata", "pfx_controller_without_effect");
		}
		if (auto const* l = dynamic_cast<const zenkit::VLight*>(&o)) {
			if (!std::isfinite(l->range) || l->range < 0) add("error", id, "zasięg światła ujemny lub nieskończony");
		}
		if (auto const* m = dynamic_cast<const zenkit::VMover*>(&o)) {
			for (size_t i = 1; i < m->keyframes.size(); ++i) {
				if (!std::isfinite(m->keyframes[i].position.x)) { add("error", id, "klatka kluczowa movera z NaN"); break; }
			}
		}
	});
	{
		// Mesh::save w ZenKit indeksuje polygon_feature_indices bez sprawdzania zakresu (potwierdzone ASan),
		// więc niespójna siatka zakończyłaby zapis awarią.
		const auto& mesh = world_->world_mesh;
		if (!mesh.geometry.empty() && mesh.polygon_feature_indices.size() < mesh.polygon_vertex_indices.size()) {
			add("error", "mesh", "polygon_feature_indices jest krótsze niż polygon_vertex_indices; zapis siatki byłby niebezpieczny");
		}
		for (auto const& p : mesh.geometry) {
			if (p.index_offset + p.index_count > mesh.polygon_vertex_indices.size()) {
				add("error", "mesh", "wielokąt wychodzi poza polygon_vertex_indices");
				break;
			}
		}
		// Rozszerzone kontrole indeksów (zakresy względem tablic siatki).
		size_t bad_vertex = 0, bad_feature = 0, bad_material = 0, bad_nan = 0;
		for (auto idx : mesh.polygon_vertex_indices) if (idx >= mesh.vertices.size()) ++bad_vertex;
		for (auto idx : mesh.polygon_feature_indices) if (idx >= mesh.features.size()) ++bad_feature;
		for (auto const& p : mesh.geometry) if (p.material >= mesh.materials.size()) ++bad_material;
		for (auto const& v : mesh.vertices) if (!std::isfinite(v.x) || !std::isfinite(v.y) || !std::isfinite(v.z)) ++bad_nan;
		if (bad_vertex) add("error", "mesh", std::to_string(bad_vertex) + " indeksów wierzchołków poza zakresem");
		if (bad_feature) add("error", "mesh", std::to_string(bad_feature) + " indeksów cech wierzchołków (UV/normalne) poza zakresem");
		if (bad_material) add("error", "mesh", std::to_string(bad_material) + " wielokątów z indeksem materiału poza zakresem");
		if (bad_nan) add("error", "mesh", std::to_string(bad_nan) + " wierzchołków z NaN/inf");
	}
	if (const auto* wn = world_->way_net.get()) {
		std::set<std::string> names;
		std::set<const zenkit::WayPoint*> known;
		for (auto const& p : wn->points) {
			if (!p) {
				add("error", "waynet", "pusty wskaźnik punktu");
				continue;
			}
			known.insert(p.get());
			if (p->name.empty()) add("error", "wp:?", "waypoint bez nazwy");
			else if (!names.insert(p->name).second) add("error", "wp:" + p->name, "zduplikowana nazwa waypointu");
			for (float f : {p->position.x, p->position.y, p->position.z}) {
				if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
					add("error", "wp:" + p->name, "pozycja poza zakresem lub nieskończona");
					break;
				}
			}
		}
		std::set<std::pair<const zenkit::WayPoint*, const zenkit::WayPoint*>> seen;
		for (auto const& e : wn->edges) {
			if (!e.first || !e.second || !known.count(e.first.get()) || !known.count(e.second.get())) {
				add("error", "waynet", "krawędź wskazuje punkt spoza listy punktów");
				continue;
			}
			// Zastana pętla występuje w oryginalnym OLDWORLD.ZEN i zapisuje się poprawnie (zweryfikowany round-trip), więc to ostrzeżenie,
			// a nie błąd blokujący zapis. Nie usuwamy jej automatycznie; nowe pętle są odrzucane przez connect_waypoints.
			if (e.first == e.second) add("warning", "wp:" + e.first->name, "krawędź łączy punkt z samym sobą (dane zastane; nie jest usuwana automatycznie)", "waynet_self_edge");
			const zenkit::WayPoint* lo = e.first.get();
			const zenkit::WayPoint* hi = e.second.get();
			if (std::less<const zenkit::WayPoint*> {}(hi, lo)) std::swap(lo, hi);
			if (!seen.insert({lo, hi}).second) {
				add("warning", "wp:" + e.first->name, "zduplikowana krawędź do " + e.second->name, "waynet_duplicate_edge");
			}
		}
	}
	bool ok = true;
	for (auto const& i : issues) {
		if (i["severity"] == "error") ok = false;
	}
	json notes {{"empty_name_objects", empty_names}, {"show_visual_without_visual", show_visual_without_visual},
	            {"rotation_drift", {{"objects", rotation_drift}, {"max_deviation", max_drift}, {"examples", drift_examples},
	                                {"note", "zastane odchylenie ortonormalności macierzy obrotu występuje w oryginalnych światach Gothica; nie jest błędem i nie jest naprawiane ani normalizowane"}}}};
	return json {{"ok", ok}, {"checked_objects", seen.size()}, {"issues", issues}, {"counts", counts}, {"informational", notes}};
}

// ---------------------------------------------------------------------------
// Sesja edycji
// ---------------------------------------------------------------------------

json WorldSession::begin_edit() {
	if (edit_active_) {
		throw OfflineError("edit_already_active", "sesja edycji jest już aktywna");
	}
	if (!visual_baseline_) {
		visual_baseline_.emplace();
		visit([&](const VirtualObject& o, const VirtualObject*, int) {
			if (visual_class_mismatch(o)) visual_baseline_->insert(id_of(&o));
		});
	}
	edit_active_ = true;
	edit_first_id_ = next_id_;
	ops_.clear();
	cursor_ = 0;
	return json {{"session", id_}, {"in_edit", true}, {"visual_class_mismatches", visual_baseline_->size()}};
}

json WorldSession::commit_edit() {
	require_edit("commit_edit");
	mesh_committed_ = mesh_changed() && !mesh_uncertain_;
	mesh_replaced_committed_ = mesh_replaced();
	size_t count = 0;
	json report = changes_report(&count);
	edit_active_ = false;
	ops_.clear();
	cursor_ = 0;
	return json {{"committed", true}, {"change_count", count}, {"changes", report}, {"validation", validate()}};
}

json WorldSession::rollback_edit() {
	require_edit("rollback_edit");
	size_t discarded = 0;
	(void)changes_report(&discarded);
	// Cofamy tylko operacje bieżącej sesji, więc wcześniej zatwierdzone zmiany zostają.
	undo_all();
	release_detached_from(edit_first_id_);
	edit_active_ = false;
	return json {{"rolled_back", true}, {"discarded_changes", discarded}};
}

json WorldSession::undo(size_t steps) {
	require_edit("undo");
	size_t done = 0;
	while (done < steps && cursor_ > 0) {
		unsigned group = ops_[cursor_ - 1].group;
		while (cursor_ > 0 && ops_[cursor_ - 1].group == group) {
			ops_[cursor_ - 1].undo();
			--cursor_;
		}
		++done;
	}
	return json {{"undone_steps", done}, {"remaining_undo", cursor_}, {"available_redo", ops_.size() - cursor_}};
}

json WorldSession::redo(size_t steps) {
	require_edit("redo");
	size_t done = 0;
	while (done < steps && cursor_ < ops_.size()) {
		unsigned group = ops_[cursor_].group;
		while (cursor_ < ops_.size() && ops_[cursor_].group == group) {
			ops_[cursor_].redo();
			++cursor_;
		}
		++done;
	}
	return json {{"redone_steps", done}, {"remaining_undo", cursor_}, {"available_redo", ops_.size() - cursor_}};
}

void WorldSession::begin_undo_group() {
	require_edit("batch");
	if (active_group_ != 0) throw OfflineError("nested_batch", "grupa cofania jest już otwarta");
	active_group_ = ++group_counter_;
}

size_t WorldSession::history_mark() const {
	if (!edit_active_) throw OfflineError("no_edit_session", "brak aktywnej sesji edycji");
	next_id_at_mark_[cursor_] = next_id_;  // ZB-22
	pushes_at_mark_[cursor_] = pushes_;
	return cursor_;
}

json WorldSession::changes_since(size_t mark) const {
	json report = json::array();
	for (size_t i = mark; i < cursor_ && i < ops_.size(); ++i) {
		if (ops_[i].change) report.push_back(ops_[i].change->to_json());
	}
	return report;
}

void WorldSession::release_detached_from(uint64_t first_id) {
	// Obiekty o ID >= first_id, nieobecne w swiecie, byly tylko w cofnietych zmianach. Odlaczamy je od retained_
	// i od mapy ID, zeby pamiec nie rosla z kazdym wycofaniem. Wpis w id_of_ usuwamy razem z obiektem,
	// bo adres moglby zostac ponownie uzyty.
	auto created_later = [&](const std::shared_ptr<VirtualObject>& sp) {
		auto idit = id_of_.find(sp.get());
		if (idit == id_of_.end() || by_id_.count(idit->second) || idit->second.rfind("vob:", 0) != 0) return false;
		try { return std::stoull(idit->second.substr(4)) >= first_id; } catch (...) { return false; }
	};
	std::vector<std::shared_ptr<VirtualObject>> keep;
	keep.reserve(retained_.size());
	for (auto& sp : retained_) {
		if (created_later(sp)) {
			id_of_.erase(sp.get());
			rotation_baseline_.erase(sp.get());
		} else {
			keep.push_back(std::move(sp));
		}
	}
	retained_.swap(keep);
}

void WorldSession::rollback_to(size_t mark) {
	if (!edit_active_) throw OfflineError("no_edit_session", "brak aktywnej sesji edycji");
	while (cursor_ > mark) {
		ops_[cursor_ - 1].undo();
		--cursor_;
	}
	// Bez żadnej nowej operacji od zaznaczenia nie ma czego usuwać: kroki za kursorem to redo sprzed odrzuconego polecenia.
	const auto pushed = pushes_at_mark_.find(mark);
	if (pushed == pushes_at_mark_.end() || pushed->second != pushes_) ops_.erase(ops_.begin() + static_cast<std::ptrdiff_t>(mark), ops_.end());
	// ZB-22: identyfikatory z cofnietych zmian wracaja do puli (wczesniej licznik szedl dalej i dry-run
	// przewidywal ID, ktorych zmiana nie dostawala). Nigdy nie ponizej najwyzszego zywego ID.
	if (auto it = next_id_at_mark_.find(mark); it != next_id_at_mark_.end()) {
		const uint64_t saved = it->second;
		uint64_t floor = saved;
		for (auto const& [id, sp] : by_id_) {
			(void)sp;
			if (id.rfind("vob:", 0) != 0) continue;
			try { floor = std::max<uint64_t>(floor, std::stoull(id.substr(4)) + 1); } catch (...) {}
		}
		next_id_ = floor;
		release_detached_from(saved);
	}
	next_id_at_mark_.erase(next_id_at_mark_.upper_bound(mark), next_id_at_mark_.end());
	pushes_at_mark_.erase(pushes_at_mark_.upper_bound(mark), pushes_at_mark_.end());
}

json WorldSession::changes() const {
	return json {{"in_edit", edit_active_}, {"changes", changes_report()}, {"redo_available", ops_.size() - cursor_}};
}

// ---------------------------------------------------------------------------
// Operacje edycji
// ---------------------------------------------------------------------------

WorldSession::Slot WorldSession::detach(const std::shared_ptr<VirtualObject>& obj) {
	Slot slot;
	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(obj.get()); it != parent_of_.end()) parent = it->second;
	auto& list = parent ? by_id_.at(id_of(parent))->children : world_->world_vobs;
	if (parent) slot.parent = by_id_.at(id_of(parent));
	auto pos = std::find_if(list.begin(), list.end(),
	                        [&](const std::shared_ptr<VirtualObject>& c) { return c.get() == obj.get(); });
	slot.index = static_cast<size_t>(pos - list.begin());
	if (pos != list.end()) {
		list.erase(pos);
		unindex_subtree(obj.get());
	}
	return slot;
}

void WorldSession::attach(const std::shared_ptr<VirtualObject>& obj, const Slot& slot) {
	auto& list = slot.parent ? slot.parent->children : world_->world_vobs;
	auto index = std::min(slot.index, list.size());
	list.insert(list.begin() + static_cast<std::ptrdiff_t>(index), obj);
	index_subtree(obj, slot.parent.get());
}

json WorldSession::set_property(const std::string& id, const std::string& field, const json& value) {
	require_edit("set_property");
	auto obj = shared_object(id);
	auto fields_before = capture_fields(*obj);
	json before;
	if (field == "name") {
		before = obj->vob_name;
		obj->vob_name = checked_name(value, "name");
	} else if (field == "preset_name") {
		before = obj->preset_name;
		obj->preset_name = checked_name(value, "preset_name");
	} else if (field == "visual") {
		auto name = checked_name(value, "visual");
		if (name.empty()) {
			throw OfflineError("invalid_params", "visual nie może być pusty");
		}
		before = (obj->visual && !obj->visual->name.empty()) ? json(obj->visual->name) : json(nullptr);
		// Wizualizacje inne niż mesh mogą być współdzielone po duplikacji: zastępujemy je, nie edytujemy.
		obj->visual = make_visual_for(*obj, name);
	} else if (field == "show_visual" || field == "cd_static" || field == "cd_dynamic" || field == "vob_static") {
		if (!value.is_boolean()) {
			throw OfflineError("invalid_params", field + " musi być wartością logiczną");
		}
		bool v = value.get<bool>();
		bool& target = field == "show_visual" ? obj->show_visual
		             : field == "cd_static"   ? obj->cd_static
		             : field == "cd_dynamic"  ? obj->cd_dynamic
		                                      : obj->vob_static;
		before = target;
		target = v;
	} else if (field == "position") {
		if (!value.is_array() || value.size() != 3) {
			throw OfflineError("invalid_params", "position: wymagane 3 liczby");
		}
		auto p = to_vec3(array3(value));
		require_finite(p, "position");
		before = vec_json(obj->position);
		obj->position = p;
	} else if (field == "rotation") {
		if (!value.is_array() || value.size() != 9) {
			throw OfflineError("invalid_params", "rotation: wymagane 9 liczb (macierz 3x3, wierszami)");
		}
		std::array<float, 9> a {};
		for (size_t i = 0; i < 9; ++i) a[i] = value[i].get<float>();
		auto m = to_mat3(a);
		validate_rotation_edit(m, obj->rotation, rotation_baseline_[obj.get()]);
		before = rotation_json(obj->rotation);
		obj->rotation = m;
	} else if (field == "bbox") {
		if (!value.is_object() || !value.contains("min") || !value.contains("max")) {
			throw OfflineError("invalid_params", "bbox: wymagany obiekt {min:[x,y,z], max:[x,y,z]}");
		}
		for (const char* k : {"min", "max"}) {
			if (!value[k].is_array() || value[k].size() != 3) throw OfflineError("invalid_params", "bbox: min i max to 3 liczby");
			for (auto const& x : value[k]) if (!x.is_number()) throw OfflineError("invalid_params", "bbox: wymagane liczby");
		}
		auto lo = to_vec3(array3(value["min"]));
		auto hi = to_vec3(array3(value["max"]));
		require_finite(lo, "bbox.min");
		require_finite(hi, "bbox.max");
		if (lo.x > hi.x || lo.y > hi.y || lo.z > hi.z) throw OfflineError("invalid_params", "bbox: min musi być <= max");
		before = {{"min", vec_json(obj->bbox.min)}, {"max", vec_json(obj->bbox.max)}};
		obj->bbox.min = lo;
		obj->bbox.max = hi;
	} else if (const auto* prop = find_class_property(*obj, field)) {
		require_world_npc_field(*obj, field, value);
		json old = prop->get(*obj);
		prop->set(*obj, value);
		json now = prop->get(*obj);
		push_op([obj, prop, old]() { prop->set(*obj, old); }, [obj, prop, now]() { prop->set(*obj, now); });
		record({"set_property", id, field, old, now});
		json res {{"id", id}, {"field", field}, {"before", old}, {"after", now}};
		if (auto note = property_persistence_note(*obj, field); !note.empty()) res["warnings"] = json::array({note});
		return res;
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole", {{"field", field},
		    {"supported", json::array({"name", "preset_name", "visual", "show_visual", "cd_static", "cd_dynamic",
		                              "vob_static", "position", "rotation", "bbox"})},
		    {"class_properties", [&] {
			    json names = json::array();
			    for (auto const* p : class_properties_for(*obj)) names.push_back(p->name);
			    return names;
		    }()}});
	}
	json after;
	if (field == "position") {
		after = vec_json(obj->position);
	} else if (field == "rotation") {
		after = rotation_json(obj->rotation);
	} else if (field == "bbox") {
		after = {{"min", vec_json(obj->bbox.min)}, {"max", vec_json(obj->bbox.max)}};
	} else if (field == "visual") {
		after = obj->visual->name;
	} else if (field == "name") {
		after = obj->vob_name;
	} else if (field == "preset_name") {
		after = obj->preset_name;
	} else {
		after = value;
	}
	if (field == "position" || field == "rotation") retarget_mover_keyframes(*obj, fields_before.position, fields_before.rotation);
	push_field_op(obj, fields_before);
	record({"set_property", id, field, before, after});
	return json {{"id", id}, {"field", field}, {"before", before}, {"after", after}};
}

json WorldSession::move_object(const std::string& id, const std::array<float, 3>& value, bool relative,
                               bool with_children) {
	require_edit("move_object");
	if (with_children) {
		auto root = shared_object(id);
		zenkit::Vec3 cur = root->position;
		zenkit::Vec3 tgt = relative ? zenkit::Vec3(cur.x + value[0], cur.y + value[1], cur.z + value[2]) : to_vec3(value);
		require_finite(tgt, "move_object");
		std::array<float, 3> delta {tgt.x - cur.x, tgt.y - cur.y, tgt.z - cur.z};
		return atomically([&]() {
			auto res = move_object(id, delta, true, false);
			size_t moved = 0;
			std::function<void(const std::shared_ptr<VirtualObject>&)> walk = [&](const std::shared_ptr<VirtualObject>& o) {
				for (auto const& ch : o->children) {
					if (!ch) continue;
					move_object(id_of(ch.get()), delta, true, false);
					++moved;
					walk(ch);
				}
			};
			walk(root);
			res["moved_descendants"] = moved;
			return res;
		});
	}
	auto obj = shared_object(id);
	auto fields_before = capture_fields(*obj);
	zenkit::Vec3 before = obj->position;
	zenkit::Vec3 target = to_vec3(value);
	if (relative) {
		target = zenkit::Vec3(before.x + value[0], before.y + value[1], before.z + value[2]);
	}
	require_finite(target, "move_object");
	obj->position = target;
	// ZB-05: granica świata przesuwa się o ten sam wektor co pozycja; stara bryła fałszowała kolizje i rozmieszczenie.
	obj->bbox.min.x += target.x - before.x;
	obj->bbox.min.y += target.y - before.y;
	obj->bbox.min.z += target.z - before.z;
	obj->bbox.max.x += target.x - before.x;
	obj->bbox.max.y += target.y - before.y;
	obj->bbox.max.z += target.z - before.z;
	retarget_mover_keyframes(*obj, fields_before.position, fields_before.rotation);
	push_field_op(obj, fields_before);
	record({"move_object", id, "position", vec_json(before), vec_json(target)});
	return json {{"id", id}, {"before", vec_json(before)}, {"after", vec_json(target)}};
}

json WorldSession::rotate_object(const std::string& id, const std::array<float, 3>& axis, double degrees) {
	require_edit("rotate_object");
	if (!std::isfinite(degrees) || std::fabs(degrees) > 360000.0) {
		throw OfflineError("invalid_params", "degrees: wartość poza zakresem");
	}
	double len = std::sqrt(double(axis[0]) * axis[0] + double(axis[1]) * axis[1] + double(axis[2]) * axis[2]);
	if (!(len > 1e-9)) {
		throw OfflineError("invalid_params", "oś obrotu nie może być zerowa");
	}
	double x = axis[0] / len, y = axis[1] / len, z = axis[2] / len;
	double rad = degrees * 3.14159265358979323846 / 180.0;
	double c = std::cos(rad), s = std::sin(rad), t = 1.0 - c;
	// Macierz Rodriguesa R_axis (w porządku wierszowym).
	double ra[3][3] = {
	    {t * x * x + c, t * x * y - s * z, t * x * z + s * y},
	    {t * x * y + s * z, t * y * y + c, t * y * z - s * x},
	    {t * x * z - s * y, t * y * z + s * x, t * z * z + c},
	};

	auto obj = shared_object(id);
	auto fields_before = capture_fields(*obj);
	json before = rotation_json(obj->rotation);
	zenkit::Mat3 next {};
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			double acc = 0;
			for (int k = 0; k < 3; ++k) {
				acc += ra[i][k] * static_cast<double>(obj->rotation.columns[j][static_cast<unsigned>(k)]);
			}
			next.columns[j][static_cast<unsigned>(i)] = static_cast<float>(acc);
		}
	}
	validate_rotation_edit(next, obj->rotation, rotation_baseline_[obj.get()]);
	obj->rotation = next;
	// ZB-05: obrót zmienia zasięg świata. Narożniki granicy (względem pozycji) obracamy tą samą macierzą i bierzemy AABB.
	// Obrócony obiekt mieści się w tej bryle, bo granica wejściowa zawierała go przed obrotem.
	{
		auto& bb = obj->bbox;
		if (bb.min.x <= bb.max.x && bb.min.y <= bb.max.y && bb.min.z <= bb.max.z) {
			const double p[3] = {obj->position.x, obj->position.y, obj->position.z};
			double lo[3] = {1e300, 1e300, 1e300}, hi[3] = {-1e300, -1e300, -1e300};
			for (int corner = 0; corner < 8; ++corner) {
				const double v[3] = {(corner & 1) ? bb.max.x : bb.min.x, (corner & 2) ? bb.max.y : bb.min.y,
				                     (corner & 4) ? bb.max.z : bb.min.z};
				for (int i = 0; i < 3; ++i) {
					double r = p[i];
					for (int k = 0; k < 3; ++k) r += ra[i][k] * (v[k] - p[k]);
					lo[i] = std::min(lo[i], r);
					hi[i] = std::max(hi[i], r);
				}
			}
			bb.min = zenkit::Vec3(static_cast<float>(lo[0]), static_cast<float>(lo[1]), static_cast<float>(lo[2]));
			bb.max = zenkit::Vec3(static_cast<float>(hi[0]), static_cast<float>(hi[1]), static_cast<float>(hi[2]));
		}
	}
	retarget_mover_keyframes(*obj, fields_before.position, fields_before.rotation);
	json after = rotation_json(next);
	push_field_op(obj, fields_before);
	record({"rotate_object", id, "rotation", before, after});
	return json {{"id", id}, {"before", before}, {"after", after}};
}

json WorldSession::add_object(const std::string& type,
                              const std::string& name,
                              const std::array<float, 3>& position,
                              const std::optional<std::array<float, 9>>& rotation,
                              const std::optional<std::string>& visual,
                              const std::optional<std::string>& parent_id,
                              const json& properties) {
	require_edit("add_object");
	auto vtype = vob_type_from_name(type);
	if (!vtype) {
		throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", type}});
	}
	if (!vob_type_is_creatable(*vtype)) {
		throw OfflineError("unsupported_type", "tego typu nie można jeszcze utworzyć w interfejsie",
		                   {{"type", type}, {"creatable", creatable_types()}});
	}
	const std::string stored_name = checked_name(json(name), "name"); // pusta nazwa jest dozwolona (większość dekoracji w oryginalnych światach jej nie ma)
	zenkit::Vec3 pos = to_vec3(position);
	require_finite(pos, "position");

	std::shared_ptr<VirtualObject> parent;
	if (parent_id) parent = shared_object(*parent_id);

	auto obj = create_vob(*vtype);
	obj->vob_name = stored_name;
	obj->position = pos;
	if (rotation) {
		auto m = to_mat3(*rotation);
		validate_rotation(m);
		obj->rotation = m;
	}
	if (!properties.is_object()) {
		throw OfflineError("invalid_params", "properties musi być obiektem");
	}
	std::vector<std::string> property_warnings;
	for (auto const& [key, value] : properties.items()) {
		// Pola bazowe VOba (nie zależą od klasy) można podać razem z klasowymi, więc nowy obiekt powstaje w jednej rewizji.
		if (key == "cd_static" || key == "cd_dynamic" || key == "vob_static" || key == "show_visual") {
			if (!value.is_boolean()) throw OfflineError("invalid_params", key + " musi być wartością logiczną");
			bool& target = key == "cd_static" ? obj->cd_static : key == "cd_dynamic" ? obj->cd_dynamic : key == "vob_static" ? obj->vob_static : obj->show_visual;
			target = value.get<bool>();
			continue;
		}
		if (key == "bbox") {
			if (!value.is_object() || !value.contains("min") || !value.contains("max")) throw OfflineError("invalid_params", "bbox: wymagany obiekt {min:[x,y,z], max:[x,y,z]}");
			for (const char* k : {"min", "max"}) {
				if (!value[k].is_array() || value[k].size() != 3) throw OfflineError("invalid_params", "bbox: min i max to 3 liczby");
				for (auto const& x : value[k]) if (!x.is_number()) throw OfflineError("invalid_params", "bbox: wymagane liczby");
			}
			auto lo = to_vec3(array3(value["min"]));
			auto hi = to_vec3(array3(value["max"]));
			require_finite(lo, "bbox.min");
			require_finite(hi, "bbox.max");
			if (lo.x > hi.x || lo.y > hi.y || lo.z > hi.z) throw OfflineError("invalid_params", "bbox: min musi być <= max");
			obj->bbox.min = lo;
			obj->bbox.max = hi;
			continue;
		}
		const auto* prop = find_class_property(*obj, key);
		if (!prop) {
			throw OfflineError("unknown_property", "właściwość nie istnieje dla tej klasy",
			                   {{"property", key}, {"type", type}});
		}
		require_world_npc_field(*obj, key, value);
		prop->set(*obj, value);
		if (auto note = property_persistence_note(*obj, key); !note.empty()) {
			property_warnings.push_back(key + ": " + note);
		}
	}
	if (auto const* npc = dynamic_cast<const zenkit::VNpc*>(obj.get()); npc && npc->npc_instance.empty()) {
		throw OfflineError("npc_instance_required", "oCNpc wymaga właściwości npc_instance (nazwa instancji C_NPC ze skryptów gry)", {{"type", type}});
	}
	if (visual) {
		if (visual->empty()) throw OfflineError("invalid_params", "visual nie może być pusty");
		obj->visual = make_visual_for(*obj, *visual);
		obj->show_visual = true;
	}

	if (parent) {
		parent->children.push_back(obj);
	} else {
		world_->world_vobs.push_back(obj);
	}
	std::string new_id = allocate_id();
	retained_.push_back(obj);
	id_of_[obj.get()] = new_id;
	index_subtree(obj, parent.get());
	{
		auto slot = slot_of(obj);
		push_op([this, obj]() { detach(obj); }, [this, obj, slot]() { attach(obj, slot); });
	}
	json after = vob_json(*obj, true);
	record({"add_object", new_id, "", nullptr, after});
	json result {{"id", new_id}, {"object", after}};
	if (!property_warnings.empty()) result["warnings"] = property_warnings;
	if (*vtype == zenkit::VirtualObjectType::oCNpc) {
		if (!result.contains("warnings")) result["warnings"] = json::array();
		result["warnings"].push_back(std::string("oCNpc: w świecie zapisywana jest tylko instancja (npc_instance), jak w silniku; wygląd, statystyki, rutynę i nazwę obiektu w grze ustawia skrypt (nazwą staje się instancja). Instancja musi istnieć w GOTHIC.DAT."));
	}
	return result;
}

json WorldSession::convert_object(const std::string& id, const std::string& new_type, bool allow_loss) {
	require_edit("convert_object");
	auto old_obj = shared_object(id);
	const auto vtype = vob_type_from_name(new_type);
	if (!vtype) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", new_type}});
	if (!vob_type_is_creatable(*vtype)) {
		throw OfflineError("unsupported_type", "tego typu nie można jeszcze utworzyć w interfejsie",
		                   {{"type", new_type}, {"creatable", creatable_types()}});
	}
	const auto from_type = vob_type_of(*old_obj);
	if (from_type == *vtype) throw OfflineError("invalid_params", "obiekt ma już ten typ", {{"type", new_type}});
	if (from_type == zenkit::VirtualObjectType::oCNpc || *vtype == zenkit::VirtualObjectType::oCNpc) {
		throw OfflineError("unsupported_type", "konwersja z NPC lub do NPC nie jest obsługiwana (pola NPC są osobne)", {{"type", new_type}});
	}
	auto fresh = create_vob(*vtype);
	if (!fresh) throw OfflineError("unsupported_type", "nie udało się utworzyć obiektu nowej klasy", {{"type", new_type}});
	const auto lost = lost_class_properties(*old_obj, *fresh);
	if (!lost.empty() && !allow_loss) {
		throw OfflineError("conversion_would_lose_fields",
		                   "konwersja zgubiłaby pola, których nowa klasa nie ma (set allow_loss=true, aby je świadomie odrzucić)",
		                   {{"fields", lost}, {"from", std::string(vob_type_name(from_type))}, {"to", new_type}});
	}
	json before = vob_json(*old_obj, true);
	const std::string from_name(vob_type_name(from_type));

	copy_vob_base(*old_obj, *fresh);
	fresh->type = *vtype;
	// zCVobLevelCompo ma zCMesh, pozostałe klasy zCProgMeshProto: nowy obiekt dostaje klasę właściwą dla siebie, a stary zachowuje swoją do cofnięcia.
	if (visual_class_mismatch(*fresh)) fresh->visual = make_visual_for(*fresh, fresh->visual->name);
	id_of_[fresh.get()] = id;  // identyfikator sesji przechodzi na nowy obiekt
	retained_.push_back(fresh);
	const auto slot = detach(old_obj);
	fresh->children = std::move(old_obj->children);
	old_obj->children.clear();
	attach(fresh, slot);
	// Cofnięcie oddaje dzieci staremu obiektowi, ponowienie przenosi je z powrotem; mapy rodziców przelicza attach/detach.
	push_op(
	    [this, old_obj, fresh, slot]() {
		    detach(fresh);
		    old_obj->children = std::move(fresh->children);
		    fresh->children.clear();
		    attach(old_obj, slot);
	    },
	    [this, old_obj, fresh, slot]() {
		    detach(old_obj);
		    fresh->children = std::move(old_obj->children);
		    old_obj->children.clear();
		    attach(fresh, slot);
	    });
	json after = vob_json(*fresh, true);
	record({"convert_object", id, "", before, after});
	return json {{"id", id}, {"from", from_name}, {"to", new_type}, {"lost_fields", lost}};
}

json WorldSession::remove_object(const std::string& id, bool recursive) {
	require_edit("remove_object");
	auto obj = shared_object(id);
	if (!obj->children.empty() && !recursive) {
		throw OfflineError("object_has_children", "obiekt ma obiekty podrzędne; użyj recursive=true",
		                   {{"id", id}, {"children_count", obj->children.size()}});
	}
	json before = vob_json(*obj, true);
	size_t removed = 0;
	std::function<void(const VirtualObject&)> count = [&](const VirtualObject& o) {
		++removed;
		for (auto const& c : o.children) if (c) count(*c);
	};
	count(*obj);

	// Odłączenie od rodzica lub od korzeni świata; obiekt pozostaje w pamięci (retained_) do cofnięcia.
	auto slot = detach(obj);
	push_op([this, obj, slot]() { attach(obj, slot); }, [this, obj]() { detach(obj); });
	record({"remove_object", id, "", before, nullptr});
	return json {{"id", id}, {"removed_count", removed}};
}

std::shared_ptr<VirtualObject> WorldSession::deep_clone(const VirtualObject& src) {
	if (src.ai || src.event_manager) {
		throw OfflineError("duplicate_unsupported",
		                   "obiekt ma dane AI lub menedżera zdarzeń; duplikacja tych danych nie jest jeszcze obsługiwana",
		                   {{"name", src.vob_name}});
	}
	auto copy = clone_vob_shallow(src);
	if (!copy) {
		throw OfflineError("duplicate_unsupported", "nieznana klasa obiektu", {{"name", src.vob_name}});
	}
	copy->children.clear();
	// Wizualizacje mesh kopiujemy; pozostałe (w tym puste) są współdzielone, bo set_property
	// zastępuje wizualizacje niebędące meshem zamiast je edytować.
	if (visual_class_mismatch(src)) { // kopia obiektu z wersji do 1.0.0-rc.2 nie dziedziczy złej klasy
		copy->visual = make_visual_for(src, src.visual->name);
	} else if (src.visual && src.visual->type == zenkit::VisualType::MESH) {
		auto v = std::make_shared<zenkit::VisualMesh>();
		v->type = src.visual->type;
		v->name = src.visual->name;
		copy->visual = v;
	}
	for (auto const& child : src.children) {
		if (child) copy->children.push_back(deep_clone(*child));
	}
	return copy;
}

json WorldSession::duplicate_object(const std::string& id, const std::array<float, 3>& offset, const DuplicateOptions& options) {
	require_edit("duplicate_object");
	const auto& mode = options.name_mode;
	if (mode != "keep" && mode != "unique" && mode != "prefix" && mode != "map") {
		throw OfflineError("invalid_params", "name_mode: keep | unique | prefix | map", {{"name_mode", mode}});
	}
	if (mode == "prefix" && options.name_prefix.empty()) {
		throw OfflineError("invalid_params", "name_mode=prefix wymaga niepustego name_prefix");
	}
	auto src = shared_object(id);
	zenkit::Vec3 off = to_vec3(offset);
	require_finite(off, "offset");

	// Nazwy zajete w sesji przed kopiowaniem (oryginaly tez).
	std::set<std::string> taken;
	visit([&](const VirtualObject& o, const VirtualObject*, int) { if (!o.vob_name.empty()) taken.insert(o.vob_name); });

	auto clone = deep_clone(*src);
	clone->position = zenkit::Vec3(src->position.x + off.x, src->position.y + off.y, src->position.z + off.z);
	shift_mover_keyframes(*clone, off.x, off.y, off.z);
	require_finite(clone->position, "duplicate position");

	// Wezly kopii w kolejnosci pre-order (jeszcze nie podpiete do sesji, wiec bledy nie zostawiaja stanu).
	std::vector<VirtualObject*> nodes;
	std::function<void(VirtualObject&)> collect = [&](VirtualObject& o) {
		nodes.push_back(&o);
		for (auto const& c : o.children) collect(*c);
	};
	collect(*clone);

	// Nowe nazwy. "keep" (domyslne) zachowuje dotychczasowe zachowanie: nazwy zrodla bez zmian.
	std::set<std::string> assigned;
	auto fresh = [&](const std::string& base) {
		for (size_t k = 1;; ++k) {
			std::string cand = base + "_" + std::to_string(k);
			if (!taken.count(cand) && !assigned.count(cand)) return cand;
		}
	};
	std::vector<std::pair<std::string, std::string>> renames;     // (stara, nowa) dla kazdego wezla zmienionego
	std::map<std::string, std::string> first_new_for_old;       // pierwsza nowa nazwa dla danej starej (pre-order)
	for (auto* node : nodes) {
		const std::string old = node->vob_name;
		std::string nn = old;
		if (mode == "unique") {
			nn = fresh(old.empty() ? std::string("vob") : old);
		} else if (mode == "prefix") {
			nn = options.name_prefix + old;
		} else if (mode == "map") {
			auto it = options.name_map.find(old);
			nn = it != options.name_map.end() ? it->second : fresh(old.empty() ? std::string("vob") : old);
		}
		if (mode != "keep" && nn != old) {
			if (nn.empty()) throw OfflineError("invalid_params", "pusta nazwa kopii", {{"old_name", old}});
			if (taken.count(nn) || assigned.count(nn)) {
				throw OfflineError("name_conflict", "nazwa kopii jest zajęta", {{"name", nn}, {"old_name", old}, {"name_mode", mode}});
			}
		}
		assigned.insert(nn);
		if (nn != old) {
			renames.emplace_back(old, nn);
			first_new_for_old.emplace(old, nn);
		}
		node->vob_name = nn;
	}

	// Aktualizacja wewnetrznych powiazan kopii: wlasciwosci tekstowe kopii, ktore wskazuja nazwe wezla skopiowanego
	// poddrzewa, dostaja nowa nazwe. Odwolania spoza kopii nie sa zmieniane.
	json remapped = json::array();
	if (options.remap_references && !first_new_for_old.empty()) {
		for (auto* node : nodes) {
			for (auto const* p : class_properties_for(*node)) {
				if (p->kind != PropKind::String) continue;
				auto v = p->get(*node);
				if (!v.is_string()) continue;
				auto hit = first_new_for_old.find(v.get<std::string>());
				if (hit == first_new_for_old.end()) continue;
				const std::string from = v.get<std::string>();
				p->set(*node, json(hit->second));
				remapped.push_back({{"name", node->vob_name}, {"property", p->name}, {"from", from}, {"to", hit->second}});
			}
		}
	}

	// Pozycje w ZEN są (hipoteza) w przestrzeni świata, więc cała kopia poddrzewa jest przesuwana razem.
	std::function<void(VirtualObject&)> shift = [&](VirtualObject& o) {
		for (auto const& ch : o.children) {
			ch->position = zenkit::Vec3(ch->position.x + off.x, ch->position.y + off.y, ch->position.z + off.z);
			shift_mover_keyframes(*ch, off.x, off.y, off.z);
			shift(*ch);
		}
	};
	shift(*clone);

	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(src.get()); it != parent_of_.end()) parent = it->second;
	if (parent) {
		auto& siblings = const_cast<VirtualObject*>(parent)->children;
		siblings.push_back(clone);
	} else {
		world_->world_vobs.push_back(clone);
	}

	// Każdy węzeł poddrzewa dostaje nowy identyfikator.
	std::function<void(const std::shared_ptr<VirtualObject>&)> assign = [&](const std::shared_ptr<VirtualObject>& o) {
		retained_.push_back(o);
		id_of_[o.get()] = allocate_id();
		for (auto const& c : o->children) assign(c);
	};
	assign(clone);
	index_subtree(clone, parent);
	{
		auto slot = slot_of(clone);
		push_op([this, clone]() { detach(clone); }, [this, clone, slot]() { attach(clone, slot); });
	}
	std::string new_id = id_of(clone.get());
	json after = vob_json(*clone, true);
	record({"duplicate_object", new_id, "", vob_json(*src, true), after});
	json renamedJson = json::array();
	for (auto const& r : renames) renamedJson.push_back({{"old", r.first}, {"new", r.second}});
	return json {{"id", new_id}, {"source_id", id}, {"object", after}, {"name_mode", mode},
	             {"renamed", renamedJson}, {"remapped_references", remapped}};
}

// ---------------------------------------------------------------------------
// Wyszukiwanie przestrzenne i analiza geometrii
// ---------------------------------------------------------------------------

namespace {
double dist2(const zenkit::Vec3& a, const std::array<float, 3>& b) {
	double dx = double(a.x) - b[0], dy = double(a.y) - b[1], dz = double(a.z) - b[2];
	return dx * dx + dy * dy + dz * dz;
}
} // namespace

json WorldSession::find_near(const std::array<float, 3>& center, float radius, std::optional<std::string> type,
                             size_t limit) const {
	if (!(radius >= 0.0f) || !std::isfinite(radius)) throw OfflineError("invalid_params", "radius musi być liczbą >= 0");
	require_finite(to_vec3(center), "center");
	if (type && !vob_type_from_name(*type)) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", *type}});
	std::vector<std::pair<double, const VirtualObject*>> hits;
	double r2 = double(radius) * radius;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (type && vob_type_name(vob_type_of(o)) != *type) return;
		double d = dist2(o.position, center);
		if (d <= r2) hits.push_back({d, &o});
	});
	std::sort(hits.begin(), hits.end(), [](auto const& a, auto const& b) { return a.first < b.first; });
	json items = json::array();
	for (size_t i = 0; i < hits.size() && i < limit; ++i) {
		auto j = vob_json(*hits[i].second, false);
		j["distance"] = std::sqrt(hits[i].first);
		items.push_back(j);
	}
	return json {{"total_matches", hits.size()}, {"returned", items.size()}, {"objects", items}};
}

namespace {
bool aabb_overlap(const zenkit::AxisAlignedBoundingBox& a, const zenkit::AxisAlignedBoundingBox& b, float margin);
bool bbox_valid(const zenkit::AxisAlignedBoundingBox& b);
} // namespace

json WorldSession::find_in_box(const std::array<float, 3>& min, const std::array<float, 3>& max,
                               std::optional<std::string> type, size_t limit, bool intersect) const {
	for (int i = 0; i < 3; ++i) {
		if (!std::isfinite(min[static_cast<size_t>(i)]) || !std::isfinite(max[static_cast<size_t>(i)]) ||
		    min[static_cast<size_t>(i)] > max[static_cast<size_t>(i)]) {
			throw OfflineError("invalid_params", "box: min musi być <= max i skończone");
		}
	}
	if (type && !vob_type_from_name(*type)) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", *type}});
	zenkit::AxisAlignedBoundingBox box {};
	box.min = {min[0], min[1], min[2]};
	box.max = {max[0], max[1], max[2]};
	json items = json::array();
	size_t total = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (type && vob_type_name(vob_type_of(o)) != *type) return;
		if (intersect && bbox_valid(o.bbox)) {
			// Tryb przecięcia: obiekt pasuje, gdy jego bbox dotyka prostopadłościanu (np. drzwi przy ścianie).
			if (!aabb_overlap(o.bbox, box, 0)) return;
		} else {
			// Tryb domyślny albo obiekt bez bboxa: liczy się pozycja (środek).
			const auto& p = o.position;
			if (p.x < min[0] || p.x > max[0] || p.y < min[1] || p.y > max[1] || p.z < min[2] || p.z > max[2]) return;
		}
		++total;
		if (items.size() < limit) items.push_back(vob_json(o, false));
	});
	return json {{"total_matches", total}, {"returned", items.size()}, {"objects", items}, {"intersect", intersect}};
}

json WorldSession::surroundings(const std::string& id, float radius) const {
	const auto& center = object(id);
	std::array<float, 3> c {center.position.x, center.position.y, center.position.z};
	auto near_set = find_near(c, radius, std::nullopt, 1000000);
	std::map<std::string, size_t> by_type;
	json nearest = json::array();
	for (auto const& o : near_set["objects"]) {
		if (o["id"] == id) continue;
		by_type[o["type"].get<std::string>()]++;
		if (nearest.size() < 5) nearest.push_back(o);
	}
	json waypoint = nullptr;
	if (world_->way_net) {
		double best = -1;
		for (auto const& p : world_->way_net->points) {
			double d = dist2(p->position, c);
			if (best < 0 || d < best) {
				best = d;
				waypoint = {{"name", p->name}, {"distance", std::sqrt(d)}};
			}
		}
	}
	json spot = nullptr;
	double best_spot = -1;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (&o == &center || vob_type_of(o) != zenkit::VirtualObjectType::zCVobSpot) return;
		double d = dist2(o.position, c);
		if (best_spot < 0 || d < best_spot) {
			best_spot = d;
			spot = {{"id", id_of(&o)}, {"name", o.vob_name}, {"distance", std::sqrt(d)}};
		}
	});
	return json {{"id", id}, {"radius", radius}, {"objects_in_radius", near_set["total_matches"].get<size_t>() - 1},
	             {"by_type", by_type}, {"nearest", nearest}, {"nearest_waypoint", waypoint},
	             {"nearest_freepoint_spot", spot}};
}

std::map<std::string, size_t> WorldSession::visual_names() const {
	std::map<std::string, size_t> out;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (o.visual && !o.visual->name.empty()) out[o.visual->name]++;
	});
	return out;
}

void WorldSession::visual_names_split(std::map<std::string, size_t>& objects, std::map<std::string, size_t>& level) const {
	objects.clear();
	level.clear();
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (!o.visual || o.visual->name.empty()) return;
		auto& dst = vob_type_of(o) == zenkit::VirtualObjectType::zCVobLevelCompo ? level : objects;
		dst[o.visual->name]++;
	});
}

json WorldSession::geometry_analysis() const {
	const auto& mesh = world_->world_mesh;
	struct Acc { size_t polygons = 0; double area = 0; };
	std::map<std::string, Acc> by_material;
	double total_area = 0;
	size_t invalid = 0, degenerate = 0, portals = 0, outdoor = 0;
	for (auto const& p : mesh.geometry) {
		bool ok = p.index_count >= 3 && p.index_offset + p.index_count <= mesh.polygon_vertex_indices.size();
		double area = 0;
		if (ok) {
			std::vector<const zenkit::Vec3*> pts;
			for (size_t i = 0; i < p.index_count; ++i) {
				auto vi = mesh.polygon_vertex_indices[p.index_offset + i];
				if (vi >= mesh.vertices.size()) {
					ok = false;
					break;
				}
				pts.push_back(&mesh.vertices[vi]);
			}
			if (ok) {
				for (size_t i = 1; i + 1 < pts.size(); ++i) {
					double ax = pts[i]->x - pts[0]->x, ay = pts[i]->y - pts[0]->y, az = pts[i]->z - pts[0]->z;
					double bx = pts[i + 1]->x - pts[0]->x, by = pts[i + 1]->y - pts[0]->y, bz = pts[i + 1]->z - pts[0]->z;
					double cx = ay * bz - az * by, cy = az * bx - ax * bz, cz = ax * by - ay * bx;
					area += 0.5 * std::sqrt(cx * cx + cy * cy + cz * cz);
				}
			}
		}
		if (!ok) {
			++invalid;
			continue;
		}
		if (area < 1e-4) ++degenerate;
		total_area += area;
		if (p.flags.is_portal) ++portals;
		if (p.flags.is_outdoor) ++outdoor;
		std::string mat = p.material < mesh.materials.size() ? mesh.materials[p.material].name : "?";
		auto& acc = by_material[mat];
		acc.polygons++;
		acc.area += area;
	}
	json materials = json::array();
	for (auto const& [name, acc] : by_material) {
		materials.push_back({{"material", name}, {"polygons", acc.polygons}, {"area", acc.area}});
	}
	return json {{"polygons", mesh.geometry.size()}, {"invalid_polygons", invalid}, {"degenerate_polygons", degenerate},
	             {"portal_polygons", portals}, {"outdoor_polygons", outdoor}, {"total_area", total_area},
	             {"materials", materials}, {"summary", geometry_summary()}};
}

// ---------------------------------------------------------------------------
// Zaznaczenia i operacje masowe
// ---------------------------------------------------------------------------

template <class Fn> json WorldSession::atomically(Fn&& fn) {
	if (active_group_ != 0) return fn(); // zagnieżdżone: odpowiada zewnętrzne wywołanie
	const uint64_t pushes_before = pushes_;
	size_t mark = cursor_;
	active_group_ = ++group_counter_; // całe wywołanie masowe to jeden krok undo/redo
	keep_redo_ = true; // odrzucone wywołanie nie zmienia świata, więc nie może też zabrać kroków czekających na redo
	kept_redo_.clear();
	try {
		auto result = fn();
		active_group_ = 0;
		keep_redo_ = false;
		if (cursor_ == mark && !kept_redo_.empty()) { // wywołanie samo wycofało wszystkie swoje operacje: nic się nie zmieniło, więc redo wraca
			std::move(kept_redo_.begin(), kept_redo_.end(), std::back_inserter(ops_));
			pushes_ = pushes_before;
		}
		kept_redo_.clear();
		return result;
	} catch (...) {
		active_group_ = 0;
		keep_redo_ = false;
		while (cursor_ > mark) {
			ops_[cursor_ - 1].undo();
			--cursor_;
		}
		if (!kept_redo_.empty()) { // pierwsza operacja wywołania unieważniła redo; stan jest znów taki jak przed nią
			ops_.erase(ops_.begin() + static_cast<std::ptrdiff_t>(mark), ops_.end());
			std::move(kept_redo_.begin(), kept_redo_.end(), std::back_inserter(ops_));
			kept_redo_.clear();
		} else if (pushes_ != pushes_before) {
			ops_.erase(ops_.begin() + static_cast<std::ptrdiff_t>(mark), ops_.end());
		}
		pushes_ = pushes_before; // historia jest dokładnie taka jak przed wywołaniem, więc zewnętrzny rollback_to nie ma czego usuwać
		throw;
	}
}

json WorldSession::run_atomic(const std::function<json()>& fn) { return atomically(fn); }

namespace {
template <class... T> bool is_any(const VirtualObject& o) { return ((dynamic_cast<const T*>(&o) != nullptr) || ...); }

std::string lower_ascii(std::string s) {
	for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
	return s;
}

// Rodzaj obiektu wg filtrów grupowych Spacera (SpacerNET_Union: MultiSelect::MatchesFilter, SpacerSelection::Matches). Dziedziczenie klas
// ZenKit odpowiada silnikowi, więc rzutowanie obejmuje też klasy pochodne. Waypointy są w WayNecie, a nie wśród VObów.
struct SpacerKind {
	bool item, mover, mover_ancestor, freepoint, mob, dynamic_collision, interactive, light, sound, pfx, invisible, decal, trigger, zone, music_zone, exact_vob;
};

const std::vector<std::pair<std::string, std::function<bool(const SpacerKind&)>>>& spacer_filters() {
	using K = const SpacerKind&;
	static const std::vector<std::pair<std::string, std::function<bool(const SpacerKind&)>>> filters {
	    {"all", [](K) { return true; }},
	    {"without_movers", [](K k) { return !k.mover && !k.mover_ancestor; }},
	    {"without_waypoints", [](K k) { return !k.freepoint; }},
	    {"items", [](K k) { return k.item; }},
	    {"vobs", [](K k) { return !k.item && !k.mover; }},
	    {"points", [](K k) { return k.freepoint; }},
	    {"freepoints", [](K k) { return k.freepoint; }},
	    {"mobs", [](K k) { return k.mob; }},
	    {"dynamic_collision", [](K k) { return k.dynamic_collision; }},
	    {"interactive_mobs", [](K k) { return k.interactive; }},
	    {"lights", [](K k) { return k.light; }},
	    {"sounds", [](K k) { return k.sound; }},
	    {"without_particles", [](K k) { return !k.pfx; }},
	    {"invisible", [](K k) { return k.invisible; }},
	    {"without_decals", [](K k) { return !k.decal; }},
	    {"without_decals_and_particles", [](K k) { return !k.decal && !k.pfx; }},
	    {"decals", [](K k) { return k.decal; }},
	    {"particles", [](K k) { return k.pfx; }},
	    {"triggers", [](K k) { return k.trigger; }},
	    {"zones", [](K k) { return k.zone; }},
	    {"music_zones", [](K k) { return k.music_zone; }},
	    {"only_zcvob", [](K k) { return k.exact_vob; }},
	    {"zcvob_and_mobs", [](K k) { return k.exact_vob || k.mob; }},
	    {"movers", [](K k) { return k.mover; }},
	};
	return filters;
}
} // namespace

std::vector<std::string> WorldSession::selection_filters() {
	std::vector<std::string> names;
	for (auto const& f : spacer_filters()) names.push_back(f.first);
	return names;
}

std::function<bool(const VirtualObject&)> WorldSession::object_filter(const json& q, bool& filtered) const {
	std::vector<std::function<bool(const VirtualObject&)>> tests; // od najtańszych; where na końcu
	auto text = [&](const char* k) -> std::optional<std::string> {
		if (!q.contains(k)) return std::nullopt;
		if (!q[k].is_string()) throw OfflineError("invalid_params", std::string(k) + " musi być tekstem");
		return q[k].get<std::string>();
	};
	auto flag = [&](const char* k) -> std::optional<bool> {
		if (!q.contains(k)) return std::nullopt;
		if (!q[k].is_boolean()) throw OfflineError("invalid_params", std::string(k) + " musi być wartością logiczną");
		return q[k].get<bool>();
	};
	// ZB-14: szukany tekst w UTF-8 porównujemy z bajtami świata (CP1250); gdy się nie da, zostaje oryginał.
	auto needle = [](const std::string& s) {
		std::string engine;
		return lower_ascii(text_to_engine(s, engine) ? engine : s);
	};
	auto pattern = [&](const std::string& s, const char* k) {
		if (s.size() > 256) throw OfflineError("invalid_params", std::string(k) + ": najwyżej 256 znaków");
		try {
			std::string engine;
			return std::make_shared<std::regex>(text_to_engine(s, engine) ? engine : s, std::regex::ECMAScript | std::regex::icase);
		} catch (std::regex_error const& e) {
			throw OfflineError("invalid_params", std::string(k) + ": niepoprawne wyrażenie regularne", {{"error", e.what()}});
		}
	};
	auto visual_name = [](const VirtualObject& o) { return o.visual ? o.visual->name : std::string(); };

	std::vector<std::string> types;
	if (auto t = text("type")) types.push_back(*t);
	if (q.contains("types")) {
		if (!q["types"].is_array() || q["types"].empty()) throw OfflineError("invalid_params", "types musi być niepustą tablicą nazw klas");
		for (auto const& t : q["types"]) {
			if (!t.is_string()) throw OfflineError("invalid_params", "types musi zawierać teksty");
			types.push_back(t.get<std::string>());
		}
	}
	if (!types.empty()) {
		for (auto const& t : types) if (!vob_type_from_name(t)) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", t}});
		if (flag("derived").value_or(false)) {
			tests.push_back([types](const VirtualObject& o) {
				return std::any_of(types.begin(), types.end(), [&](const std::string& t) { return vob_is_kind_of(o, *vob_type_from_name(t)); });
			});
		} else {
			tests.push_back([types](const VirtualObject& o) {
				return std::find(types.begin(), types.end(), vob_type_name(vob_type_of(o))) != types.end();
			});
		}
	} else if (q.contains("derived")) {
		throw OfflineError("invalid_params", "derived wymaga type albo types");
	}
	if (auto s = text("filter")) {
		auto const& all = spacer_filters();
		auto it = std::find_if(all.begin(), all.end(), [&](auto const& f) { return f.first == *s; });
		if (it == all.end()) throw OfflineError("invalid_params", "nieznany filtr", {{"filter", *s}, {"allowed", selection_filters()}});
		tests.push_back([this, match = it->second](const VirtualObject& o) {
			if (is_any<zenkit::VLevel>(o)) return false; // Spacer nie pozwala zaznaczyć siatki poziomu
			bool under_mover = false;
			for (auto p = parent_of_.find(&o); p != parent_of_.end() && p->second && !under_mover; p = parent_of_.find(p->second)) under_mover = is_any<zenkit::VMover>(*p->second);
			const auto visual = o.visual ? o.visual->type : zenkit::VisualType::UNKNOWN;
			const bool has_visual = o.visual && !o.visual->name.empty();
			SpacerKind k {is_any<zenkit::VItem>(o), is_any<zenkit::VMover>(o), under_mover, is_any<zenkit::VSpot>(o), is_any<zenkit::VMovableObject>(o), o.cd_dynamic,
			              is_any<zenkit::VInteractiveObject>(o), is_any<zenkit::VLight>(o), is_any<zenkit::VSound>(o), visual == zenkit::VisualType::PARTICLE_EFFECT,
			              !has_visual || !o.show_visual, visual == zenkit::VisualType::DECAL, is_any<zenkit::VTrigger>(o),
			              is_any<zenkit::VZoneMusic, zenkit::VZoneFarPlane, zenkit::VZoneFog>(o), is_any<zenkit::VZoneMusic>(o),
			              vob_type_of(o) == zenkit::VirtualObjectType::zCVob};
			return match(k);
		});
	}
	if (auto v = flag("has_children")) tests.push_back([want = *v](const VirtualObject& o) { return o.children.empty() != want; });
	if (auto s = text("name_contains")) tests.push_back([n = needle(*s)](const VirtualObject& o) { return lower_ascii(o.vob_name).find(n) != std::string::npos; });
	if (auto s = text("visual_contains")) tests.push_back([n = lower_ascii(*s), visual_name](const VirtualObject& o) { return o.visual && lower_ascii(visual_name(o)).find(n) != std::string::npos; });
	if (auto s = text("name_regex")) tests.push_back([re = pattern(*s, "name_regex")](const VirtualObject& o) { return std::regex_search(o.vob_name, *re); });
	if (auto s = text("visual_regex")) tests.push_back([re = pattern(*s, "visual_regex"), visual_name](const VirtualObject& o) { return std::regex_search(visual_name(o), *re); });
	if (auto s = text("contains_item")) {
		// Przedmiot w skrzyni (ItemsLocator Spacera): "contents" to lista INSTANCJA:ILOSC po przecinku.
		tests.push_back([n = lower_ascii(*s)](const VirtualObject& o) {
			auto const* c = dynamic_cast<const zenkit::VContainer*>(&o);
			if (!c) return false;
			std::istringstream in(lower_ascii(c->contents));
			for (std::string part; std::getline(in, part, ',');) if (part.substr(0, part.find(':')).find(n) != std::string::npos) return true;
			return false;
		});
	}
	if (q.contains("where")) {
		if (!q["where"].is_array() || q["where"].empty()) throw OfflineError("invalid_params", "where musi być niepustą tablicą warunków {field, op, value}");
		for (auto const& c : q["where"]) {
			if (!c.is_object() || !c.contains("field") || !c["field"].is_string() || !c.contains("op") || !c["op"].is_string()) throw OfflineError("invalid_params", "warunek where: {field, op, value}", {{"condition", c}});
			static const std::set<std::string> ops {"==", "!=", "contains", "regex", ">", "<", ">=", "<="};
			const auto op = c["op"].get<std::string>();
			if (!ops.count(op)) throw OfflineError("invalid_params", "operator where: ==, !=, contains, regex, >, <, >=, <=", {{"op", op}});
			const json value = text_in_engine_bytes(c.contains("value") ? c["value"] : json(nullptr), false); // ZB-14: w świecie są bajty CP1250
			auto text_of = [](json v) {
				if (v.is_string()) return v.get<std::string>();
				sanitize_json_text(v); // dump() wymaga UTF-8
				return v.dump();
			};
			std::shared_ptr<std::regex> re;
			if (op == "regex") re = pattern(value.is_string() ? value.get<std::string>() : throw OfflineError("invalid_params", "regex wymaga tekstu"), "where.value");
			tests.push_back([this, field = c["field"].get<std::string>(), op, value, re, text_of](const VirtualObject& o) {
				const json full = vob_json(o, true);
				const json* actual = nullptr;
				if (full.contains("properties") && full["properties"].contains(field)) actual = &full["properties"][field];
				else if (full.contains(field)) actual = &full[field];
				if (!actual) return false;
				if (op == "==") return *actual == value;
				if (op == "!=") return *actual != value;
				const auto as_text = text_of(*actual);
				if (op == "contains") return lower_ascii(as_text).find(lower_ascii(text_of(value))) != std::string::npos;
				if (op == "regex") return std::regex_search(as_text, *re);
				if (!actual->is_number() || !value.is_number()) return false;
				const double a = actual->get<double>(), b = value.get<double>();
				return op == ">" ? a > b : op == "<" ? a < b : op == ">=" ? a >= b : a <= b;
			});
		}
	}
	filtered = !tests.empty();
	return [tests = std::move(tests)](const VirtualObject& o) {
		return std::all_of(tests.begin(), tests.end(), [&](auto const& t) { return t(o); });
	};
}

json WorldSession::query_objects(const json& query, size_t limit, size_t offset) const {
	const auto ids = resolve_targets(json {{"query", query}});
	json objects = json::array();
	for (size_t i = offset; i < ids.size() && objects.size() < limit; ++i) {
		auto const& o = object(ids[i]);
		auto item = vob_json(o, false);
		item["bbox"] = {{"min", vec_json(o.bbox.min)}, {"max", vec_json(o.bbox.max)}};
		objects.push_back(std::move(item));
	}
	return json {{"total_matches", ids.size()}, {"returned", objects.size()}, {"offset", offset}, {"has_more", offset + objects.size() < ids.size()}, {"objects", objects}};
}

std::vector<std::string> WorldSession::resolve_targets(const json& targets) const {
	if (!targets.is_object() || targets.size() != 1) {
		throw OfflineError("invalid_params", "targets musi być obiektem z dokładnie jednym kluczem: ids, selection lub query");
	}
	std::vector<std::string> out;
	std::set<std::string> seen;
	auto add = [&](const std::string& id) {
		if (by_id_.count(id) && seen.insert(id).second) out.push_back(id);
	};
	if (targets.contains("ids")) {
		if (!targets["ids"].is_array()) throw OfflineError("invalid_params", "ids musi być tablicą tekstów");
		for (auto const& v : targets["ids"]) {
			if (!v.is_string()) throw OfflineError("invalid_params", "ids musi zawierać teksty");
			if (!by_id_.count(v.get<std::string>())) {
				throw OfflineError("unknown_object", "nieznany identyfikator obiektu", {{"id", v}});
			}
			add(v.get<std::string>());
		}
	} else if (targets.contains("selection")) {
		auto name = targets["selection"].get<std::string>();
		auto it = selections_.find(name);
		if (it == selections_.end()) throw OfflineError("unknown_selection", "nieznane zaznaczenie", {{"name", name}});
		for (auto const& id : it->second) add(id);
	} else if (targets.contains("query")) {
		const auto& q = targets["query"];
		if (!q.is_object()) throw OfflineError("invalid_params", "query musi być obiektem");
		// ZB-01: nieznany klucz (np. literówka name_contain) nie może być pominięty po cichu, bo zapytanie
		// objęłoby cały świat. Dozwolone klucze są jawnie wymienione.
		static const std::set<std::string> known_keys {"name_contains", "type", "visual_contains", "box", "sphere",
			"top_level_only", "all", "expect_count", "types", "derived", "filter", "has_children", "name_regex", "visual_regex", "contains_item", "where"};
		for (auto it = q.begin(); it != q.end(); ++it) {
			if (!known_keys.count(it.key())) {
				json allowed = json::array();
				for (auto const& k : known_keys) allowed.push_back(k);
				throw OfflineError("unknown_query_key", "nieznany klucz zapytania: " + it.key(), {{"key", it.key()}, {"allowed", allowed}});
			}
		}
		if (q.contains("all") && !q["all"].is_boolean()) throw OfflineError("invalid_params", "all musi być wartością logiczną");
		if (q.contains("expect_count") && (!q["expect_count"].is_number_integer() || q["expect_count"].get<long long>() < 0)) {
			throw OfflineError("invalid_params", "expect_count musi być nieujemną liczbą całkowitą");
		}
		const bool all = q.contains("all") && q["all"].get<bool>();
		bool by_field = false;
		const auto accepts = object_filter(q, by_field);
		const bool filtered = by_field || q.contains("box") || q.contains("sphere");
		// Cały świat wymaga jawnego "all": true; pusty filtr nie może oznaczać wszystkich obiektów (ZB-01).
		if (all && filtered) throw OfflineError("invalid_params", "all: true nie łączy się z filtrami");
		if (!all && !filtered) throw OfflineError("empty_query", "zapytanie bez warunku; podaj filtr albo \"all\": true dla całego świata");
		// Filtry przestrzenne (pozycja obiektu): box {min,max} albo sphere {center,radius}; top_level_only pomija obiekty,
		// których przodek też został wybrany (operacje na fragmencie świata nie przesuwają potomków dwa razy).
		auto vec = [&](const json& v, const char* what) {
			if (!v.is_array() || v.size() != 3) throw OfflineError("invalid_params", std::string(what) + " musi być [x,y,z]");
			for (auto const& x : v) if (!x.is_number() || !std::isfinite(x.get<double>())) throw OfflineError("invalid_params", std::string(what) + ": skończone liczby");
			return std::array<float, 3> {v[0].get<float>(), v[1].get<float>(), v[2].get<float>()};
		};
		std::optional<std::array<float, 3>> bmin, bmax, scenter;
		float sradius = 0;
		if (q.contains("box")) {
			if (!q["box"].is_object() || !q["box"].contains("min") || !q["box"].contains("max")) throw OfflineError("invalid_params", "box wymaga min i max");
			bmin = vec(q["box"]["min"], "box.min");
			bmax = vec(q["box"]["max"], "box.max");
		}
		if (q.contains("sphere")) {
			if (!q["sphere"].is_object() || !q["sphere"].contains("center") || !q["sphere"].contains("radius") || !q["sphere"]["radius"].is_number())
				throw OfflineError("invalid_params", "sphere wymaga center i radius");
			scenter = vec(q["sphere"]["center"], "sphere.center");
			sradius = q["sphere"]["radius"].get<float>();
			if (!(sradius >= 0)) throw OfflineError("invalid_params", "sphere.radius musi być >= 0");
		}
		const bool top_only = q.contains("top_level_only") && q["top_level_only"].is_boolean() && q["top_level_only"].get<bool>();
		std::vector<std::string> matched;
		visit([&](const VirtualObject& obj, const VirtualObject*, int) {
			if (bmin) {
				if (obj.position.x < (*bmin)[0] || obj.position.y < (*bmin)[1] || obj.position.z < (*bmin)[2] ||
				    obj.position.x > (*bmax)[0] || obj.position.y > (*bmax)[1] || obj.position.z > (*bmax)[2]) return;
			}
			if (scenter) {
				float dx = obj.position.x - (*scenter)[0], dy = obj.position.y - (*scenter)[1], dz = obj.position.z - (*scenter)[2];
				if (dx * dx + dy * dy + dz * dz > sradius * sradius) return;
			}
			if (accepts(obj)) matched.push_back(id_of(&obj));
		});
		if (top_only) {
			std::set<const VirtualObject*> chosen;
			for (auto const& id : matched) chosen.insert(&object(id));
			for (auto const& id : matched) {
				bool covered = false;
				for (auto it = parent_of_.find(&object(id)); it != parent_of_.end(); it = parent_of_.find(it->second)) {
					if (chosen.count(it->second)) { covered = true; break; }
				}
				if (!covered) add(id);
			}
		} else {
			for (auto const& id : matched) add(id);
		}
	} else {
		throw OfflineError("invalid_params", "targets: dozwolone klucze to ids, selection, query");
	}
	// expect_count: liczba trafień musi zgadzać się z planem, zanim cokolwiek zostanie zmienione (ZB-01).
	if (targets.contains("query") && targets["query"].is_object() && targets["query"].contains("expect_count")) {
		const size_t expected = static_cast<size_t>(targets["query"]["expect_count"].get<long long>());
		if (expected != out.size()) {
			throw OfflineError("count_mismatch", "liczba trafień różni się od oczekiwanej; nic nie zmieniono",
				{{"expected", expected}, {"matched", out.size()}});
		}
	}
	return out;
}

json WorldSession::select_set(const std::string& name, const json& targets) {
	checked_name(json(name), "name");
	if (name.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
	auto ids = resolve_targets(targets);
	selections_[name] = ids;
	return json {{"name", name}, {"count", ids.size()}};
}

json WorldSession::selections() const {
	json out = json::object();
	for (auto const& [name, ids] : selections_) {
		size_t alive = 0;
		for (auto const& id : ids) alive += by_id_.count(id);
		out[name] = {{"count", ids.size()}, {"existing", alive}};
	}
	return out;
}

json WorldSession::delete_selection(const std::string& name) {
	if (selections_.erase(name) == 0) throw OfflineError("unknown_selection", "nieznane zaznaczenie", {{"name", name}});
	return json {{"deleted", name}};
}

json WorldSession::bulk_set_property(const json& targets, const std::string& field, const json& value) {
	require_edit("bulk_set_property");
	auto ids = resolve_targets(targets);
	return atomically([&]() {
		for (auto const& id : ids) set_property(id, field, value);
		return json {{"field", field}, {"count", ids.size()}};
	});
}

json WorldSession::bulk_move(const json& targets, const std::array<float, 3>& offset) {
	require_edit("bulk_move");
	auto ids = resolve_targets(targets);
	return atomically([&]() {
		for (auto const& id : ids) move_object(id, offset, true);
		return json {{"count", ids.size()}};
	});
}

json WorldSession::bulk_reparent(const json& targets, const std::optional<std::string>& new_parent_id) {
	require_edit("bulk_reparent");
	auto ids = resolve_targets(targets);
	if (ids.empty()) throw OfflineError("invalid_params", "brak obiektów do przeniesienia");
	return atomically([&]() {
		for (auto const& id : ids) reparent_object(id, new_parent_id);
		return json {{"count", ids.size()}, {"new_parent_id", new_parent_id ? json(*new_parent_id) : json(nullptr)}};
	});
}

json WorldSession::bulk_rename(const json& targets, const std::string& pattern, int start) {
	require_edit("bulk_rename");
	auto ids = resolve_targets(targets);
	if (ids.empty()) throw OfflineError("invalid_params", "brak obiektów do przemianowania");
	// Wzorzec ma dokładnie jedno {n} albo {n:0W} (W = szerokość z zerami wiodącymi); reszta to stały tekst.
	const auto open = pattern.find("{n");
	const auto close = open == std::string::npos ? std::string::npos : pattern.find('}', open);
	if (open == std::string::npos || close == std::string::npos || pattern.find("{n", open + 1) != std::string::npos) {
		throw OfflineError("invalid_params", "wzorzec musi zawierać dokładnie jedno {n} albo {n:0W}", {{"pattern", pattern}});
	}
	const std::string spec = pattern.substr(open + 2, close - open - 2);
	int width = 0;
	if (!spec.empty()) {
		const bool digits = spec.size() >= 3 && spec[0] == ':' && spec[1] == '0' &&
		                    std::all_of(spec.begin() + 2, spec.end(), [](unsigned char c) { return std::isdigit(c) != 0; });
		if (!digits || spec.size() > 3 + 8) {
			throw OfflineError("invalid_params", "w {n:...} dozwolone jest tylko {n:0W}, np. {n:03}", {{"pattern", pattern}});
		}
		width = std::stoi(spec.substr(2));
		if (width < 1 || width > 9) throw OfflineError("invalid_params", "szerokość numeru: 1..9", {{"pattern", pattern}});
	}
	if (start < 0 || start > 999999999) throw OfflineError("invalid_params", "start: 0..999999999");
	std::vector<std::string> names;
	for (size_t i = 0; i < ids.size(); ++i) {
		std::string number = std::to_string(static_cast<long long>(start) + static_cast<long long>(i));
		if (static_cast<int>(number.size()) < width) number.insert(0, static_cast<size_t>(width) - number.size(), '0');
		names.push_back(pattern.substr(0, open) + number + pattern.substr(close + 1));
		checked_name(json(names.back()), "name");
	}
	// Nowe nazwy nie mogą być już zajęte przez obiekty spoza celów (odwołania w tej operacji nie są zmieniane).
	std::set<std::string> chosen(ids.begin(), ids.end());
	std::set<std::string> taken;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (!chosen.count(id_of(&o))) taken.insert(o.vob_name);
	});
	for (auto const& name : names) {
		if (taken.count(name)) throw OfflineError("name_taken", "nazwa jest już używana przez inny obiekt", {{"name", name}});
	}
	return atomically([&]() {
		for (size_t i = 0; i < ids.size(); ++i) rename_object(ids[i], names[i], false);
		return json {{"count", ids.size()}, {"first", names.front()}, {"last", names.back()}};
	});
}

json WorldSession::bulk_remove(const json& targets, bool recursive) {
	require_edit("bulk_remove");
	auto ids = resolve_targets(targets);
	return atomically([&]() {
		size_t removed = 0, skipped = 0;
		for (auto const& id : ids) {
			if (!by_id_.count(id)) { // usunięty wraz z rodzicem w tym samym wywołaniu
				++skipped;
				continue;
			}
			removed += remove_object(id, recursive)["removed_count"].get<size_t>();
		}
		return json {{"removed_objects", removed}, {"already_removed_with_parent", skipped}};
	});
}

json WorldSession::array_objects(const json& targets, size_t count, const std::array<float, 3>& offset,
                                 const std::optional<std::array<float, 3>>& pivot, const std::array<float, 3>& axis, float degrees) {
	require_edit("array_objects");
	if (count == 0 || count > 1000) throw OfflineError("invalid_params", "count: 1..1000");
	for (float f : {offset[0], offset[1], offset[2], degrees}) if (!std::isfinite(f)) throw OfflineError("invalid_params", "offset i degrees muszą być skończone");
	auto ids = resolve_targets(targets);
	if (ids.size() * count > 100000) throw OfflineError("invalid_params", "wynik przekroczyłby 100000 obiektów");
	return atomically([&]() {
		json all = json::array();
		for (size_t k = 1; k <= count; ++k) {
			std::array<float, 3> off = pivot ? std::array<float, 3> {0, 0, 0} : std::array<float, 3> {offset[0] * k, offset[1] * k, offset[2] * k};
			json copies = json::array();
			for (auto const& id : ids) {
				auto id_new = duplicate_object(id, off)["id"];
				copies.push_back(id_new);
				all.push_back(id_new);
			}
			if (pivot) rotate_group(json {{"ids", copies}}, *pivot, axis, degrees * static_cast<float>(k));
		}
		return json {{"count", all.size()}, {"new_ids", all}, {"sources", ids.size()}};
	});
}

json WorldSession::bulk_duplicate(const json& targets, const std::array<float, 3>& offset) {
	require_edit("bulk_duplicate");
	auto ids = resolve_targets(targets);
	return atomically([&]() {
		json created = json::array();
		for (auto const& id : ids) created.push_back(duplicate_object(id, offset)["id"]);
		return json {{"count", created.size()}, {"new_ids", created}};
	});
}

// ---------------------------------------------------------------------------
// WayNet
// ---------------------------------------------------------------------------

std::shared_ptr<zenkit::WayPoint> WorldSession::find_waypoint(const std::string& name) const {
	if (world_->way_net) {
		for (auto const& p : world_->way_net->points) {
			if (p && p->name == name) return p;
		}
	}
	throw OfflineError("unknown_waypoint", "nieznany waypoint", {{"name", name}});
}

std::ptrdiff_t WorldSession::find_edge(const zenkit::WayPoint* a, const zenkit::WayPoint* b) const {
	if (!world_->way_net) return -1;
	auto const& edges = world_->way_net->edges;
	for (size_t i = 0; i < edges.size(); ++i) {
		if ((edges[i].first.get() == a && edges[i].second.get() == b) ||
		    (edges[i].first.get() == b && edges[i].second.get() == a)) {
			return static_cast<std::ptrdiff_t>(i);
		}
	}
	return -1;
}

namespace {
json waypoint_json(const zenkit::WayPoint& p) {
	return json {{"name", p.name}, {"position", vec_json(p.position)}, {"direction", vec_json(p.direction)},
	             {"water_depth", p.water_depth}, {"under_water", p.under_water}, {"in_main_list", p.free_point}};
}
} // namespace

json WorldSession::add_waypoint(const std::string& name, const std::array<float, 3>& position,
                                const std::array<float, 3>& direction, bool in_main_list) {
	require_edit("add_waypoint");
	const std::string stored_name = checked_name(json(name), "name");
	if (name.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
	auto pos = to_vec3(position);
	auto dir = to_vec3(direction);
	require_finite(pos, "position");
	require_finite(dir, "direction");
	if (world_->way_net) {
		for (auto const& p : world_->way_net->points) {
			if (p && p->name == name) {
				throw OfflineError("waypoint_exists", "waypoint o tej nazwie już istnieje", {{"name", name}});
			}
		}
	}
	bool created_net = false;
	if (!world_->way_net) {
		world_->way_net = std::make_shared<zenkit::WayNet>();
		created_net = true;
	}
	auto wp = std::make_shared<zenkit::WayPoint>();
	wp->name = stored_name;
	wp->position = pos;
	wp->direction = dir;
	wp->water_depth = 0;
	wp->under_water = false;
	// ZenKit zapisuje w liście głównej tylko punkty z flagą; punkt bez krawędzi i bez flagi zginąłby przy zapisie.
	wp->free_point = in_main_list;
	world_->way_net->points.push_back(wp);
	push_op(
	    [this, wp, created_net]() {
		    auto& pts = world_->way_net->points;
		    pts.erase(std::remove(pts.begin(), pts.end(), wp), pts.end());
		    if (created_net) world_->way_net.reset();
	    },
	    [this, wp, created_net]() {
		    if (created_net || !world_->way_net) world_->way_net = std::make_shared<zenkit::WayNet>();
		    world_->way_net->points.push_back(wp);
	    });
	auto after = waypoint_json(*wp);
	record({"add_waypoint", "wp:" + name, "", nullptr, after});
	return json {{"name", name}, {"waypoint", after}};
}

json WorldSession::remove_waypoint(const std::string& name, bool remove_edges) {
	require_edit("remove_waypoint");
	auto wp = find_waypoint(name);
	auto& wn = *world_->way_net;
	std::vector<std::pair<size_t, std::pair<std::shared_ptr<zenkit::WayPoint>, std::shared_ptr<zenkit::WayPoint>>>> removed;
	for (size_t i = 0; i < wn.edges.size(); ++i) {
		if (wn.edges[i].first == wp || wn.edges[i].second == wp) removed.push_back({i, wn.edges[i]});
	}
	if (!removed.empty() && !remove_edges) {
		throw OfflineError("waypoint_has_edges", "waypoint ma krawędzie; użyj remove_edges=true",
		                   {{"name", name}, {"edges", removed.size()}});
	}
	json before = waypoint_json(*wp);
	for (auto it = removed.rbegin(); it != removed.rend(); ++it) {
		wn.edges.erase(wn.edges.begin() + static_cast<std::ptrdiff_t>(it->first));
	}
	auto pos = std::find(wn.points.begin(), wn.points.end(), wp);
	size_t index = static_cast<size_t>(pos - wn.points.begin());
	wn.points.erase(pos);
	push_op(
	    [this, wp, index, removed]() {
		    auto& net = *world_->way_net;
		    net.points.insert(net.points.begin() + static_cast<std::ptrdiff_t>(std::min(index, net.points.size())), wp);
		    for (auto const& r : removed) {
			    net.edges.insert(net.edges.begin() + static_cast<std::ptrdiff_t>(std::min(r.first, net.edges.size())), r.second);
		    }
	    },
	    [this, wp, removed]() {
		    auto& net = *world_->way_net;
		    for (auto it = removed.rbegin(); it != removed.rend(); ++it) {
			    net.edges.erase(net.edges.begin() + static_cast<std::ptrdiff_t>(it->first));
		    }
		    net.points.erase(std::remove(net.points.begin(), net.points.end(), wp), net.points.end());
	    });
	record({"remove_waypoint", "wp:" + name, "", before, nullptr});
	return json {{"name", name}, {"removed_edges", removed.size()}};
}

json WorldSession::set_waypoint(const std::string& name, const std::string& field, const json& value) {
	require_edit("set_waypoint");
	auto wp = find_waypoint(name);
	json before = waypoint_json(*wp);
	auto snapshot = *wp;
	if (field == "name") {
		auto n = checked_name(value, "name");
		if (n.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
		if (n != wp->name) {
			for (auto const& p : world_->way_net->points) {
				if (p && p->name == n) throw OfflineError("waypoint_exists", "waypoint o tej nazwie już istnieje", {{"name", n}});
			}
		}
		wp->name = n;
	} else if (field == "position" || field == "direction") {
		if (!value.is_array() || value.size() != 3) {
			throw OfflineError("invalid_params", field + ": wymagane 3 liczby");
		}
		for (auto const& x : value) {
			if (!x.is_number()) throw OfflineError("invalid_params", field + ": wymagane liczby");
		}
		auto v = to_vec3(array3(value));
		require_finite(v, field.c_str());
		(field == "position" ? wp->position : wp->direction) = v;
	} else if (field == "water_depth") {
		if (!value.is_number_integer()) throw OfflineError("invalid_params", "water_depth musi być liczbą całkowitą");
		wp->water_depth = value.get<std::int32_t>();
	} else if (field == "under_water" || field == "in_main_list") {
		if (!value.is_boolean()) throw OfflineError("invalid_params", field + " musi być wartością logiczną");
		(field == "under_water" ? wp->under_water : wp->free_point) = value.get<bool>();
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole waypointu",
		                   {{"field", field}, {"supported", json::array({"name", "position", "direction", "water_depth", "under_water", "in_main_list"})}});
	}
	auto after_state = *wp;
	auto apply_state = [wp](const zenkit::WayPoint& st) {
		wp->name = st.name;
		wp->position = st.position;
		wp->direction = st.direction;
		wp->water_depth = st.water_depth;
		wp->under_water = st.under_water;
		wp->free_point = st.free_point;
	};
	push_op([apply_state, snapshot]() { apply_state(snapshot); },
	        [apply_state, after_state]() { apply_state(after_state); });
	json after = waypoint_json(*wp);
	record({"set_waypoint", "wp:" + name, field, before, after});
	return json {{"name", wp->name}, {"before", before}, {"after", after}};
}

json WorldSession::rename_waypoints_prefix(const std::string& from_prefix, const std::string& to_prefix) {
	require_edit("rename_waypoints_prefix");
	if (from_prefix.empty()) throw OfflineError("invalid_params", "from_prefix nie może być pusty");
	if (!world_->way_net) throw OfflineError("no_waynet", "świat nie ma WayNetu");
	std::map<std::string, std::string> plan;
	std::set<std::string> after;
	for (auto const& p : world_->way_net->points) {
		if (!p) continue;
		if (p->name.rfind(from_prefix, 0) == 0) {
			auto n = to_prefix + p->name.substr(from_prefix.size());
			plan[p->name] = n;
			after.insert(n);
		}
	}
	for (auto const& p : world_->way_net->points) {
		if (p && !plan.count(p->name) && after.count(p->name)) {
			throw OfflineError("waypoint_exists", "zmiana nazw spowodowałaby kolizję z istniejącą nazwą", {{"name", p->name}});
		}
	}
	if (after.size() != plan.size()) throw OfflineError("waypoint_exists", "zmiana nazw spowodowałaby zduplikowane nazwy");
	// Dwuetapowo przez nazwy tymczasowe, aby zamiany prefiksów nie kolidowały w trakcie.
	return atomically([&]() {
		size_t i = 0;
		std::map<std::string, std::string> tmp;
		for (auto const& [from, to] : plan) {
			auto t = "__zbtmp_" + std::to_string(i++);
			set_waypoint(from, "name", t);
			tmp[t] = to;
		}
		for (auto const& [t, to] : tmp) set_waypoint(t, "name", to);
		return json {{"renamed", plan.size()}};
	});
}

json WorldSession::merge_waypoints(const std::string& keep, const std::string& drop) {
	require_edit("merge_waypoints");
	auto pk = find_waypoint(keep);
	auto pd = find_waypoint(drop);
	if (pk == pd) throw OfflineError("invalid_params", "keep i drop to ten sam punkt");
	std::vector<std::string> neighbours;
	for (auto const& e : world_->way_net->edges) {
		if (e.first == pd && e.second) neighbours.push_back(e.second->name);
		else if (e.second == pd && e.first) neighbours.push_back(e.first->name);
	}
	return atomically([&]() {
		size_t moved = 0;
		remove_waypoint(drop, true);
		for (auto const& n : neighbours) {
			if (n == keep) continue;
			auto other = find_waypoint(n);
			if (find_edge(pk.get(), other.get()) >= 0) continue;
			connect_waypoints(keep, n);
			++moved;
		}
		return json {{"kept", keep}, {"dropped", drop}, {"edges_moved", moved}};
	});
}

json WorldSession::find_close_waypoints(float tolerance, size_t limit) const {
	json pairs = json::array();
	size_t total = 0;
	if (world_->way_net) {
		auto const& pts = world_->way_net->points;
		for (size_t i = 0; i < pts.size(); ++i) {
			for (size_t j = i + 1; j < pts.size(); ++j) {
				if (!pts[i] || !pts[j]) continue;
				float dx = pts[i]->position.x - pts[j]->position.x, dy = pts[i]->position.y - pts[j]->position.y,
				      dz = pts[i]->position.z - pts[j]->position.z;
				float dist = std::sqrt(dx * dx + dy * dy + dz * dz);
				if (dist <= tolerance) {
					++total;
					if (pairs.size() < limit) pairs.push_back({{"a", pts[i]->name}, {"b", pts[j]->name}, {"distance", dist}});
				}
			}
		}
	}
	return json {{"pairs", pairs}, {"total", total}, {"tolerance", tolerance}};
}

json WorldSession::apply_waypoint_plan(const std::vector<std::pair<std::string, std::array<float, 3>>>& points,
                                       const std::vector<std::pair<std::string, std::string>>& edges) {
	require_edit("apply_waypoint_plan");
	return atomically([&]() {
		for (auto const& [name, pos] : points) add_waypoint(name, pos, {0, 0, 1}, true);
		for (auto const& [a, b] : edges) connect_waypoints(a, b);
		return json {{"waypoints", points.size()}, {"edges", edges.size()}};
	});
}

json WorldSession::connect_waypoints(const std::string& a, const std::string& b) {
	require_edit("connect_waypoints");
	auto pa = find_waypoint(a);
	auto pb = find_waypoint(b);
	if (pa == pb) throw OfflineError("invalid_params", "nie można połączyć punktu z samym sobą", {{"name", a}});
	if (find_edge(pa.get(), pb.get()) >= 0) {
		throw OfflineError("edge_exists", "krawędź już istnieje", {{"a", a}, {"b", b}});
	}
	world_->way_net->edges.emplace_back(pa, pb);
	push_op([this]() { world_->way_net->edges.pop_back(); },
	        [this, pa, pb]() { world_->way_net->edges.emplace_back(pa, pb); });
	record({"connect_waypoints", "wp:" + a, "edge", nullptr, json::array({a, b})});
	return json {{"a", a}, {"b", b}, {"edges", world_->way_net->edges.size()}};
}

json WorldSession::disconnect_waypoints(const std::string& a, const std::string& b) {
	require_edit("disconnect_waypoints");
	auto pa = find_waypoint(a);
	auto pb = find_waypoint(b);
	auto idx = find_edge(pa.get(), pb.get());
	if (idx < 0) throw OfflineError("edge_not_found", "krawędź nie istnieje", {{"a", a}, {"b", b}});
	auto& edges = world_->way_net->edges;
	auto edge = edges[static_cast<size_t>(idx)];
	edges.erase(edges.begin() + idx);
	push_op(
	    [this, edge, idx]() {
		    auto& e = world_->way_net->edges;
		    e.insert(e.begin() + std::min<std::ptrdiff_t>(idx, static_cast<std::ptrdiff_t>(e.size())), edge);
	    },
	    [this, idx]() {
		    auto& e = world_->way_net->edges;
		    e.erase(e.begin() + idx);
	    });
	record({"disconnect_waypoints", "wp:" + a, "edge", json::array({a, b}), nullptr});
	return json {{"a", a}, {"b", b}, {"edges", edges.size()}};
}

// ---------------------------------------------------------------------------
// Zapis eksperymentalny
// ---------------------------------------------------------------------------

namespace {
// ZenKit zapisuje „Object not fully loaded” także dla pominiętych obiektów nieznanych klas, więc lista częściowych
// odczytów zawiera te klasy. Do strat liczą się tylko częściowe odczyty klas, których ZenKit nie pominął.
/// Komunikaty parsera, których nie tłumaczy nieznana klasa. „Unknown object type” rozlicza unknown_classes. Odwołanie do pominiętego
/// obiektu wolno uznać za wytłumaczone tylko wtedy, gdy pola pliku porównano niezależnie (audited): inaczej mogłoby ukryć uszkodzenie.
std::vector<std::string> unexplained_messages(const std::vector<std::string>& errors, const std::vector<std::string>& unknown, bool audited) {
	std::vector<std::string> out;
	for (auto const& m : errors) {
		if (m.find("Unknown object type: ") != std::string::npos) continue;
		if (audited && !unknown.empty() && m.find("Unresolved reference: ") != std::string::npos) continue;
		out.push_back(m);
	}
	return out;
}

std::vector<std::string> partial_without_unknown(const std::vector<std::string>& partial, const std::vector<std::string>& unknown) {
	std::vector<std::string> out;
	for (const auto& c : partial) {
		if (std::find(unknown.begin(), unknown.end(), c) == unknown.end()) out.push_back(c);
	}
	return out;
}

// G-07: obiekty klas nieznanych ZenKit przenoszone są bajt w bajt do zapisu BIN_SAFE (moduł binsafe_raw).
// Bez zgody błąd (brak zapisu); z zgodą zapis powstaje bez tych obiektów i wynik to jawnie oznacza.
json carry_unknown_objects(const std::filesystem::path& source, const std::filesystem::path& work,
                           const std::vector<std::string>& unknown, bool allow_loss,
                           const std::vector<std::string>& source_ids, const std::vector<std::string>& written_ids) {
	const std::set<std::string> classes(unknown.begin(), unknown.end());
	auto read = [](const std::filesystem::path& path) {
		std::ifstream in(path, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
	};
	try {
		auto report = preserve_unknown_objects(source, work, classes, source_ids, written_ids);
		// Drugi, niezależny czytnik (source_audit): każdy nieznany blok i każde odwołanie do niego jest w wyniku bez zmian.
		auto proof = compare_unknown_units(read(source), read(work), classes);
		if (!proof["ok"].get<bool>()) throw OfflineError("unknown_objects_not_preserved", "niezależne porównanie nieznanych bloków wykazało różnice", proof);
		report["independent_check"] = proof;
		return report;
	} catch (const OfflineError& e) {
		if (!allow_loss) {
			throw OfflineError("unknown_classes_would_be_lost",
			                   "obiektów klas nieznanych ZenKit nie da się zachować bajt w bajt; zapis zablokowany "
			                   "(set allow_class_loss=true, aby świadomie zapisać bez nich)",
			                   {{"classes", unknown}, {"cause", e.code()}, {"details", e.details()}});
		}
		return {{"preserved", false}, {"lost", true}, {"classes", unknown}, {"cause", e.code()}, {"details", e.details()}};
	}
}
} // namespace

std::set<std::string> WorldSession::unknown_class_set() const {
	std::set<std::string> out(unknown_classes_.begin(), unknown_classes_.end());
	for (auto const& op : unknown_ops_) if (op.kind == UnknownOp::Kind::Insert) out.insert(op.cls); // także obiekt później usunięty
	return out;
}

std::string WorldSession::source_with_unknown_edits() const {
	const auto classes = unknown_class_set();
	if (classes.empty()) return {};
	if (source_.empty()) throw OfflineError("unknown_objects_not_editable", "świat nie ma pliku źródłowego");
	std::ifstream in(source_, std::ios::binary);
	std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	for (size_t i = 0; i < unknown_ops_.size();) {
		auto const& op = unknown_ops_[i];
		if (op.kind == UnknownOp::Kind::Insert) {
			text = insert_unknown_unit(text, op.unit, classes, op.parent);
			++i;
		} else if (op.kind == UnknownOp::Kind::Remove) {
			text = remove_unknown_unit(text, classes, op.removed);
			++i;
		} else {
			std::vector<UnknownEdit> run; // kolejne zmiany pól razem: jeden odczyt pliku
			for (; i < unknown_ops_.size() && unknown_ops_[i].kind == UnknownOp::Kind::Edit; ++i) run.push_back(unknown_ops_[i].edit);
			text = apply_unknown_edits(text, classes, run);
		}
	}
	return text;
}

json WorldSession::unknown_objects() const {
	const auto objects = unknown_class_set().empty() ? json::array() : list_unknown_objects(source_with_unknown_edits(), unknown_class_set());
	return json {{"count", objects.size()}, {"classes", unknown_classes_}, {"objects", objects}};
}

void WorldSession::change_unknown(std::vector<UnknownOp> ops, std::vector<std::string> classes, ChangeRecord change) {
	auto state = [this](std::vector<UnknownOp> o, std::vector<std::string> c) {
		return [this, o = std::move(o), c = std::move(c)]() { unknown_ops_ = o; unknown_classes_ = c; };
	};
	auto undo = state(unknown_ops_, unknown_classes_);
	auto redo = state(std::move(ops), std::move(classes));
	redo();
	push_op(undo, redo);
	record(std::move(change));
}

json WorldSession::set_unknown_field(size_t object, const std::string& field, size_t occurrence, const json& value) {
	require_edit("set_unknown_field");
	if (unknown_classes_.empty()) throw OfflineError("unknown_object", "świat nie ma obiektów nieznanych klas");
	auto after = unknown_ops_;
	// Numery obiektów obowiązują od ostatniego dodania albo usunięcia, więc zastąpić wolno tylko późniejszą zmianę tego samego pola.
	auto last = after.size();
	while (last > 0 && after[last - 1].kind == UnknownOp::Kind::Edit) --last;
	for (auto& e : encode_unknown_edit(source_with_unknown_edits(), unknown_class_set(), object, field, occurrence, text_in_engine_bytes(value))) {
		after.erase(std::remove_if(after.begin() + static_cast<std::ptrdiff_t>(last), after.end(), [&](const UnknownOp& x) {
			return x.edit.object == e.object && x.edit.field == e.field && x.edit.occurrence == e.occurrence;
		}), after.end());
		UnknownOp op;
		op.edit = std::move(e);
		after.push_back(std::move(op));
	}
	change_unknown(std::move(after), unknown_classes_, {"set_unknown_field", "unknown:" + std::to_string(object), field, nullptr, value});
	return unknown_objects()["objects"][object];
}

json WorldSession::add_engine_object(const std::string& type, const std::string& name, const std::array<float, 3>& position, const std::optional<std::array<float, 9>>& rotation, const std::string& visual,
                                     const json& box, const std::string& parent_id, const json& fields) {
	require_edit("add_engine_object");
	auto const* cls = find_engine_class(type);
	if (!cls) {
		json names = json::array();
		for (auto const& c : engine_classes()) names.push_back(c.name());
		throw OfflineError("invalid_params", "to polecenie tworzy tylko klasy, których nie zna add_object", {{"type", type}, {"types", names}});
	}
	bool binsafe = false;
	if (!source_.empty()) { // format podaje czwarty wiersz nagłówka
		std::ifstream in(source_, std::ios::binary);
		std::string line;
		for (int i = 0; i < 4 && std::getline(in, line); ++i) {}
		binsafe = line.rfind("BIN_SAFE", 0) == 0;
	}
	if (!binsafe) {
		throw OfflineError("unknown_objects_not_editable", "obiekty tych klas da się dodać tylko do świata otwartego z pliku BIN_SAFE; zapisz świat (format binsafe) i otwórz zapis");
	}
	std::ptrdiff_t parent = -1;
	if (!parent_id.empty()) {
		(void) shared_object(parent_id);
		const auto it = std::find(source_vob_ids_.begin(), source_vob_ids_.end(), parent_id);
		if (it == source_vob_ids_.end()) {
			throw OfflineError("parent_not_in_file", "obiekt nadrzędny powstał po otwarciu pliku; zapisz świat i otwórz zapis, a potem dodaj do niego obiekt", {{"parent_id", parent_id}});
		}
		parent = it - source_vob_ids_.begin();
	}
	UnknownOp op;
	op.kind = UnknownOp::Kind::Insert;
	op.cls = cls->chain;
	op.parent = parent;
	op.unit = engine_object_archive(*cls);
	const std::set<std::string> own {op.cls};
	auto put = [&](const std::string& field, const json& value) { op.unit = apply_unknown_edits(op.unit, own, encode_unknown_edit(op.unit, own, 0, field, 0, text_in_engine_bytes(value))); };
	put("position", json(position));
	json bounds = json::array();
	for (const char* side : {"min", "max"}) {
		for (size_t i = 0; i < 3; ++i) bounds.push_back((box.is_null() ? 0.0f : box.at(side).at(i).get<float>()) + position[i]);
	}
	put("bbox3DWS", bounds);
	if (rotation) {
		std::string hex;
		zenkit::Mat3 m;
		for (size_t i = 0; i < 9; ++i) m[static_cast<unsigned>(i % 3)][static_cast<unsigned>(i / 3)] = (*rotation)[i];
		validate_rotation(m);
		for (float f : *rotation) { // archiwum ma macierz wierszami, tak jak parametr
			unsigned char bytes[4];
			std::memcpy(bytes, &f, 4);
			for (auto b : bytes) { hex += "0123456789abcdef"[b >> 4]; hex += "0123456789abcdef"[b & 15]; }
		}
		put("trafoOSToWSRot", hex);
	}
	if (!name.empty()) put("vobName", name);
	if (!visual.empty()) put("visual", visual);
	if (!fields.is_null()) {
		if (!fields.is_object()) throw OfflineError("invalid_params", "fields: obiekt {pole: wartość}");
		for (auto const& [field, value] : fields.items()) put(field, value);
	}
	const auto before = unknown_objects()["objects"];
	auto ops = unknown_ops_;
	ops.push_back(op);
	auto classes = unknown_classes_;
	if (std::find(classes.begin(), classes.end(), op.cls) == classes.end()) classes.push_back(op.cls);
	change_unknown(std::move(ops), std::move(classes), {"add_engine_object", "unknown", type, nullptr, name});
	auto after = unknown_objects()["objects"];
	auto same = [](json x, json y) {
		for (auto const* key : {"object", "parent_object"}) { x.erase(key); y.erase(key); }
		return x == y;
	};
	size_t i = 0;
	while (i < before.size() && same(before[i], after[i])) ++i;
	return after[i];
}

json WorldSession::remove_unknown_object(size_t object) {
	require_edit("remove_unknown_object");
	const auto objects = unknown_objects()["objects"];
	if (object >= objects.size()) throw OfflineError("unknown_object", "nie ma obiektu nieznanej klasy o tym numerze (numery: unknown_objects)", {{"object", object}, {"count", objects.size()}});
	if (!objects[object]["block_root"].get<bool>()) throw OfflineError("unknown_object_not_removable", "ten obiekt jest częścią innego nieznanego obiektu; usuń obiekt nadrzędny", {{"object", object}});
	UnknownOp op;
	op.kind = UnknownOp::Kind::Remove;
	for (size_t i = 0; i < object; ++i) op.removed += objects[i]["block_root"].get<bool>() ? 1 : 0;
	(void) remove_unknown_unit(source_with_unknown_edits(), unknown_class_set(), op.removed); // odmowa, zanim cokolwiek się zmieni
	auto ops = unknown_ops_;
	ops.push_back(std::move(op));
	// Klasa dodana w tej sesji znika z listy razem z ostatnim obiektem; klasy z pliku zostają, bo tłumaczą komunikaty jego odczytu.
	auto classes = unknown_classes_;
	const std::string cls = objects[object]["class"];
	const bool ours = std::any_of(unknown_ops_.begin(), unknown_ops_.end(), [&](const UnknownOp& x) { return x.kind == UnknownOp::Kind::Insert && x.cls == cls; });
	const auto count = std::count_if(objects.begin(), objects.end(), [&](const json& o) { return o["class"] == cls; });
	if (ours && count == 1 && std::none_of(reader_errors_.begin(), reader_errors_.end(), [&](const std::string& m) { return m.find(cls) != std::string::npos; })) {
		classes.erase(std::remove(classes.begin(), classes.end(), cls), classes.end());
	}
	change_unknown(std::move(ops), std::move(classes), {"remove_unknown_object", "unknown:" + std::to_string(object), "", objects[object]["class"], nullptr});
	return json {{"removed", objects[object]}, {"count", unknown_objects()["count"]}};
}

json WorldSession::carry_unknown(const std::filesystem::path& work) {
	if (unknown_ops_.empty()) return carry_unknown_objects(source_, work, unknown_classes_, allow_class_loss_, source_vob_ids_, vob_ids_preorder());
	// Zmienione pola: przenoszenie i niezależny dowód działają na kopii źródła, która już je zawiera.
	const auto edited = std::filesystem::path(work.string() + ".unknown");
	struct Remove {
		std::filesystem::path path;
		~Remove() { std::error_code ec; std::filesystem::remove(path, ec); }
	} guard {edited};
	const auto text = source_with_unknown_edits();
	if (list_unknown_objects(text, unknown_class_set()).empty()) { // wszystkie usunięto na żądanie: zapis ZenKit jest już kompletny
		return {{"units", 0}, {"unknown_objects", 0}, {"classes", json::object()}, {"changes", unknown_ops_.size()}};
	}
	{
		std::ofstream out(edited, std::ios::binary);
		out.write(text.data(), static_cast<std::streamsize>(text.size()));
		if (!out.flush()) throw OfflineError("write_failed", "nie można zapisać kopii roboczej nieznanych obiektów");
	}
	auto report = carry_unknown_objects(edited, work, unknown_classes_, allow_class_loss_, source_vob_ids_, vob_ids_preorder());
	report["changes"] = unknown_ops_.size();
	return report;
}

json WorldSession::source_integrity() const {
	json audit = nullptr;
	if (!source_.empty()) {
		if (source_audit_.is_null()) {
			try {
				source_audit_ = audit_source(source_);
			} catch (OfflineError const& e) {
				source_audit_ = {{"ok", false}, {"method", "failed"}, {"losses", json::array({{{"kind", "audit_failed"}, {"message", e.what()}}})}};
			}
		}
		audit = source_audit_;
	}
	// Zgodność wszystkich pól wszystkich odczytanych obiektów dowodzi, że niepełny obiekt i nierozwiązane odwołanie leżą w bloku nieznanej
	// klasy, który jest przenoszony w całości. Bez takiego dowodu (format BINARY, różnice, świat bez pliku) każdy komunikat jest stratą.
	const bool proven = audit.is_object() && audit.value("method", "") == "raw_fields" && audit["ok"].get<bool>() && audit.value("unknown_units_skipped", 0) > 0;
	json losses = json::array();
	if (!proven) for (auto const& c : partial_without_unknown(partial_classes_, unknown_classes_)) losses.push_back({{"kind", "partial_object"}, {"class", c}});
	for (auto const& m : unexplained_messages(reader_errors_, unknown_classes_, proven)) losses.push_back({{"kind", "parser_message"}, {"message", m}});
	if (audit.is_object()) for (auto const& l : audit["losses"]) losses.push_back(l);
	json out = {{"ok", losses.empty()}, {"losses", losses}, {"unknown_classes", unknown_classes_}, {"audit", audit}};
	if (!losses.empty()) {
		auto text = losses;
		sanitize_json_text(text);
		const auto token = sha256_hex(text.dump()).substr(0, 16);
		out["accept_loss"] = token;
		out["accepted"] = token == accepted_losses_;
	}
	return out;
}

json WorldSession::accept_source_losses(const std::string& token) {
	const auto report = source_integrity();
	if (report["ok"].get<bool>()) throw OfflineError("nothing_to_accept", "plik źródłowy odczytano bez strat; nie ma czego akceptować");
	if (token != report["accept_loss"].get<std::string>()) {
		throw OfflineError("loss_token_mismatch", "podany skrót nie odpowiada aktualnej liście strat; przeczytaj source_integrity i podaj jego accept_loss",
		                   {{"losses", report["losses"]}, {"accept_loss", report["accept_loss"]}});
	}
	accepted_losses_ = token;
	return source_integrity();
}

void WorldSession::require_source_integrity(const std::string& purpose) const {
	const auto report = source_integrity();
	if (report["ok"].get<bool>() || report["accepted"].get<bool>()) return;
	bool fields = false;
	for (auto const& l : report["losses"]) fields = fields || l["kind"] != "parser_message";
	throw OfflineError(fields ? "fields_would_be_lost" : "reader_errors_unresolved",
	                   purpose + ": plik źródłowy nie został odczytany w całości, więc wynik zgubiłby dane z listy losses. "
	                   "Napraw plik albo świadomie zaakceptuj dokładnie te straty (accept_source_losses z podanym accept_loss)",
	                   {{"losses", report["losses"]}, {"accept_loss", report["accept_loss"]}});
}

void WorldSession::require_clean_read(const std::filesystem::path& path, const std::vector<std::string>& unknown, const std::vector<std::string>& partial,
                                      const std::vector<std::string>& errors, const std::string& purpose) {
	const auto real = partial_without_unknown(partial, unknown);
	const auto messages = unexplained_messages(errors, unknown, false);
	if (real.empty() && messages.empty()) return;
	throw OfflineError("reader_errors_unresolved", purpose + ": plik nie został odczytany w całości",
	                   {{"path", path.string()}, {"partial_classes", real}, {"reader_errors", messages}});
}

namespace {
/// Odmowa, gdy świat ma więcej nazw pól, niż BIN_SAFE umie ponumerować (kBinsafeNameLimit). Taki plik miałby pomieszane pola.
void require_nameable_fields(const std::filesystem::path& file) {
	if (const auto names = binsafe_names(file); names > kBinsafeNameLimit) {
		throw OfflineError("format_limit", "świat ma za dużo obiektów na format BIN_SAFE; zapisz go w formacie ascii",
		                   {{"field_names", names}, {"limit", kBinsafeNameLimit}, {"use_format", "ascii"}});
	}
}
} // namespace

json WorldSession::export_preview(const std::filesystem::path& output) {
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik podglądu już istnieje; eksport nie nadpisuje plików", {{"output", output.string()}});
	}
	if (!source_.empty() && std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(source_, ec)) {
		throw OfflineError("output_is_source", "eksport podglądu nie może nadpisać pliku źródłowego");
	}
	// Obiekty nieznanych klas trafiają do podglądu bajt w bajt (G-07); inne straty odczytu wymagają zgody (A-02).
	require_source_integrity("podgląd");
	auto pre = validate();
	if (!pre["ok"].get<bool>()) throw OfflineError("invalid_world", "stan świata w pamięci nie przechodzi walidacji", pre);
	// Te same warunki co przy zapisie bez allow_mesh_reserialization.
	const bool raw_available = !world_->raw_mesh_and_bsp.empty();
	const bool mesh_present = raw_available || !world_->world_mesh.geometry.empty();
	const bool edited = mesh_edit_savable();
	if ((mesh_changed() && !edited) || (mesh_present && (!raw_available || (source_.empty() && !mesh_replaced())))) {
		throw OfflineError("mesh_reserialization_blocked", "stan siatki lub BSP jest nieznany albo świat nie ma skompilowanej sekcji silnika",
		                   {{"mesh_changed", mesh_changed()}, {"raw_available", raw_available}});
	}
	const auto work = std::filesystem::path(output.string() + ".zbtmp-" + unique_token());
	struct PreserveGuard {
		bool& flag;
		bool previous;
		~PreserveGuard() { flag = previous; }
	} guard {world_->preserve_raw_mesh_and_bsp, world_->preserve_raw_mesh_and_bsp};
	world_->preserve_raw_mesh_and_bsp = mesh_present && !edited;
	auto write = [&](zenkit::ArchiveFormat format) {
		auto out = zenkit::Write::to(work);
		auto ar = zenkit::WriteArchive::to(out.get(), format);
		std::shared_ptr<zenkit::Object> root(world_.get(), [](zenkit::Object*) {});
		ar->write_object(root, version_);
		ar->write_header();
	};
	bool ascii = false;
	json unknown_objects = nullptr;
	try {
		write(zenkit::ArchiveFormat::BINSAFE);
		if (binsafe_names(work) > kBinsafeNameLimit && unknown_classes_.empty() && !edited) { // ASCII nie ma tabeli nazw
			struct PackGuard {
				PackGuard() { zenkit::VirtualObject::enable_packed_save(false); }
				~PackGuard() { zenkit::VirtualObject::enable_packed_save(true); }
			} pack_guard;
			write(zenkit::ArchiveFormat::ASCII);
			ascii = true;
		}
	} catch (std::exception const& e) {
		std::filesystem::remove(work, ec);
		throw OfflineError("write_failed", std::string("eksport podglądu nie powiódł się: ") + e.what());
	}
	try {
		if (!unknown_classes_.empty()) unknown_objects = carry_unknown(work);
		require_nameable_fields(work);
	} catch (...) {
		std::filesystem::remove(work, ec);
		throw;
	}
	std::filesystem::rename(work, output, ec);
	if (ec) {
		const auto message = ec.message();
		std::filesystem::remove(work, ec);
		throw OfflineError("write_failed", "nie można zatwierdzić pliku podglądu", {{"error", message}});
	}
	return json {{"output", output.string()}, {"bytes", std::filesystem::file_size(output, ec)}, {"verified", false}, {"in_edit", edit_active_},
	             {"format", ascii ? "ascii" : "binsafe"},
	             {"unknown_objects", unknown_objects}};
}

std::vector<std::string> WorldSession::vob_ids_preorder() const {
	std::vector<std::string> ids;
	std::function<void(const VirtualObject&)> visit = [&](const VirtualObject& obj) {
		ids.push_back(id_of(&obj));
		for (auto const& ch : obj.children) visit(*ch);
	};
	for (auto const& root : world_->world_vobs) visit(*root);
	return ids;
}

json WorldSession::fingerprint() const { return world_fingerprint(*world_); }

json WorldSession::fingerprint_file(const std::filesystem::path& path) {
	zenkit::GameVersion version = zenkit::GameVersion::GOTHIC_2;
	std::vector<std::string> unknown, partial, errors;
	auto world = load_world(path, version, &unknown, &partial, &errors);
	auto out = world_fingerprint(*world);
	json issues = json::array();
	for (auto const& c : partial_without_unknown(partial, unknown)) issues.push_back("Object not fully loaded: " + c);
	// Bloki nieznanych klas i odwołania do nich zapis porównuje osobno (compare_unknown_units), zanim uruchomi ten odczyt.
	for (auto const& m : unexplained_messages(errors, unknown, true)) issues.push_back(m);
	// Klucz jest tylko przy problemach: zdrowy plik ma odcisk równy odciskowi świata w pamięci, a niepełny odczyt nigdy nie jest mu równy.
	if (!issues.empty()) out["reader_issues"] = issues;
	return out;
}

namespace {
// FNV-1a 64: tania suma kontrolna do wykrywania przypadkowych uszkodzeń kopii (nie zabezpiecza przed celowym podrobieniem).
bool fnv1a64_file(const std::filesystem::path& path, std::uint64_t& out, std::uintmax_t& size) {
	std::ifstream in(path, std::ios::binary);
	if (!in) return false;
	std::uint64_t h = 1469598103934665603ULL;
	size = 0;
	std::vector<char> buf(1 << 16);
	while (in) {
		in.read(buf.data(), static_cast<std::streamsize>(buf.size()));
		auto n = in.gcount();
		for (std::streamsize i = 0; i < n; ++i) {
			h ^= static_cast<unsigned char>(buf[static_cast<std::size_t>(i)]);
			h *= 1099511628211ULL;
		}
		size += static_cast<std::uintmax_t>(n);
	}
	out = h;
	return true;
}
} // namespace


json WorldSession::save_experimental(const std::filesystem::path& output, std::filesystem::path backup_dir, bool ascii, bool keep_failed, bool binsafe,
                                     bool allow_mesh_reserialization, bool uncompiled, bool during_edit) {
	if (edit_active_ && !during_edit) {
		throw OfflineError("edit_active", "zapis wymaga zatwierdzenia lub wycofania sesji edycji (commit_edit / rollback_edit)");
	}
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik wynikowy już istnieje; zapis nie nadpisuje plików",
		                   {{"output", output.string()}});
	}
	if (std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(source_, ec)) {
		throw OfflineError("output_is_source", "zapis nie może nadpisać pliku źródłowego");
	}
	// Weryfikacja odbywa się w osobnym procesie; bez niej nie zapisujemy.
	if (verifier_.empty() || !std::filesystem::exists(verifier_, ec)) {
		throw OfflineError("verifier_unavailable",
		                   "brak programu weryfikującego (zenbridge-offline); zapis wymaga izolowanej weryfikacji",
		                   {{"verifier", verifier_.string()}});
	}
	// A-02: każda strata odczytu (błąd parsera, częściowy obiekt, pole wykryte tylko w surowych danych) blokuje zapis.
	require_source_integrity("zapis");
	// G-07: obiekty klas nieznanych ZenKit przenoszone są bajt w bajt tylko w BIN_SAFE z pliku źródłowego.
	if (!unknown_classes_.empty() && !allow_class_loss_ && (!binsafe || source_.empty())) {
		throw OfflineError("unknown_classes_would_be_lost",
		                   "plik zawierał obiekty klas nieznanych ZenKit; ten format albo świat bez pliku źródłowego nie zachowa ich "
		                   "bajt w bajt (set allow_class_loss=true, aby świadomie zapisać bez nich)",
		                   {{"classes", unknown_classes_}});
	}
	// Nie zapisujemy stanu, który sam łamie niezmienniki.
	auto pre = validate();
	if (!pre["ok"].get<bool>()) {
		throw OfflineError("invalid_world", "stan świata w pamięci nie przechodzi walidacji", pre);
	}

	// Kopia zapasowa pliku źródłowego jest obowiązkowa; bez wskazanego katalogu trafia do
	// "zenbridge_backups" obok pliku wynikowego.
	json backup_info = nullptr;
	if (!source_.empty()) { // świat utworzony w pamięci nie ma pliku źródłowego do skopiowania
		std::error_code bec;
		if (backup_dir.empty()) backup_dir = output.parent_path() / "zenbridge_backups";
		std::filesystem::create_directories(backup_dir, bec);
		if (bec) throw OfflineError("backup_failed", "nie można utworzyć katalogu kopii zapasowej", {{"dir", backup_dir.string()}, {"error", bec.message()}});
		std::uint64_t h1 = 0, h2 = 0;
		std::uintmax_t sz1 = 0, sz2 = 0;
		if (!fnv1a64_file(source_, h1, sz1)) {
			throw OfflineError("backup_failed", "nie można odczytać pliku źródłowego do kopii zapasowej", {{"source", source_.string()}});
		}
		char hex[17];
		std::snprintf(hex, sizeof hex, "%016llx", static_cast<unsigned long long>(h1));
		auto bak = backup_dir / (source_.filename().string() + "." + hex + ".bak");
		if (!std::filesystem::exists(bak, bec)) {
			std::filesystem::copy_file(source_, bak, std::filesystem::copy_options::none, bec);
			if (bec) throw OfflineError("backup_failed", "kopia zapasowa nie powiodła się", {{"error", bec.message()}});
		}
		if (!fnv1a64_file(bak, h2, sz2) || h1 != h2 || sz1 != sz2) {
			std::filesystem::remove(bak, bec);
			throw OfflineError("backup_failed", "suma kontrolna kopii zapasowej nie zgadza się; zapis przerwany");
		}
		backup_info = {{"path", bak.string()}, {"bytes", sz1}, {"fnv1a64", hex}};
	}

	// Zachowanie oryginalnych bajtów MeshAndBsp (eksperyment): tylko gdy siatka i BSP nie były zmieniane w tej
	// sesji (flaga mesh_dirty_ ustawiana przez każdą operację mutującą siatkę) i bufor oryginału jest dostępny.
	// Porównanie serializacji ZenKit nie jest podstawą decyzji: serializacja po odczycie nie jest deterministyczna
	// (dane niezainicjalizowane; dwa odczyty tego samego pliku dają różne bajty).
	// Stan siatki (MeshAndBsp) decyduje, czy zapis wymaga zgody allow_mesh_reserialization:
	//  - "absent":       świat bez MeshAndBsp (np. zapis nieskompilowany przez silnik). Nie ma siatki do
	//                    zserializowania, a ZenKit (łatka 0012) nie zapisuje bloku. Zgoda niepotrzebna.
	//  - "preserved":    siatka niezmieniona w tej sesji, oryginalne bajty zachowane. Zgoda niepotrzebna.
	//  - "modified":     materiały lub UV zmienione w sesji. ZenKit zapisuje sekcję od nowa; od łatek 0008-0011 silnik ją wczytuje
	//                    (scenario_mesh_edits.py), więc BIN_SAFE nie wymaga zgody. Zgoda jest potrzebna dla ASCII i BINARY,
	//                    dla świata bez skompilowanej sekcji silnika i po przerwanej zmianie.
	//  - "reserialized": siatka obecna, niezmieniona, bez bajtów oryginału. Wymaga zgody.
	// A05 (SAVE_ZEN_UC): zapis „samych VObów” ze świata skompilowanego. Siatka, BSP i surowy blok są na czas zapisu
	// (i porównania z odciskiem) odkładane na bok, więc ZenKit (łatka 0012) nie zapisuje bloku MeshAndBsp, a odcisk
	// stanu w pamięci liczy się bez siatki, tak jak odcisk odczytanego pliku. Stan sesji wraca po wyjściu z funkcji
	// (także przy błędzie). Obiekty zCVobLevelCompo zostają w drzewie VObów, jak w nieskompilowanym ZEN Spacera.
	struct MeshStash {
		zenkit::World& world;
		zenkit::Mesh mesh;
		zenkit::BspTree bsp;
		std::vector<std::byte> raw;
		bool active;
		MeshStash(zenkit::World& w, bool on) : world(w), active(on) {
			if (!active) return;
			std::swap(mesh, world.world_mesh);
			std::swap(bsp, world.world_bsp_tree);
			std::swap(raw, world.raw_mesh_and_bsp);
		}
		~MeshStash() {
			if (!active) return;
			std::swap(mesh, world.world_mesh);
			std::swap(bsp, world.world_bsp_tree);
			std::swap(raw, world.raw_mesh_and_bsp);
		}
	} mesh_stash(*world_, uncompiled);
	const bool raw_available = !world_->raw_mesh_and_bsp.empty();
	const bool mesh_present = raw_available || !world_->world_mesh.geometry.empty();
	if (uncompiled) mesh_state_ = "uncompiled";
	else if (mesh_changed()) mesh_state_ = "modified";
	else if (!mesh_present) mesh_state_ = "absent";
	else if (raw_available && mesh_replaced()) mesh_state_ = "replaced";
	else if (raw_available && !source_.empty()) mesh_state_ = "preserved";
	else mesh_state_ = "reserialized";
	mesh_preserved_ = mesh_state_ == "preserved" || mesh_state_ == "replaced";
	const bool needs_consent = !uncompiled && (mesh_state_ == "reserialized" || (mesh_state_ == "modified" && !(binsafe && mesh_edit_savable())));
	if (needs_consent && !allow_mesh_reserialization) {
		throw OfflineError("mesh_reserialization_blocked",
		                   "siatka lub BSP zostałyby zapisane w postaci niesprawdzonej w grze; zapis zablokowany domyślnie (zmienioną siatkę zapisuj w formacie binsafe)",
		                   {{"mesh_state", mesh_state_}, {"mesh_changed", mesh_changed()}, {"raw_available", raw_available}});
	}
	world_->preserve_raw_mesh_and_bsp = mesh_preserved_;
	auto work = std::filesystem::path(output.string() + ".zbtmp-" + unique_token()); // ZB-16: zapis i weryfikacja na własnym pliku tymczasowym
	std::filesystem::remove(work, ec);
	try {
		// Plik ASCII Spacera ma VObe niespakowane (pack=0). Przełącznik ZenKit jest globalny, więc przywracamy go po zapisie.
		struct PackGuard {
			bool restore;
			explicit PackGuard(bool unpack) : restore(unpack) { if (restore) zenkit::VirtualObject::enable_packed_save(false); }
			~PackGuard() { if (restore) zenkit::VirtualObject::enable_packed_save(true); }
		} pack_guard(ascii);
		auto out = zenkit::Write::to(work);
		auto ar = zenkit::WriteArchive::to(out.get(), ascii ? zenkit::ArchiveFormat::ASCII : (binsafe ? zenkit::ArchiveFormat::BINSAFE : zenkit::ArchiveFormat::BINARY));
		// Nie-właścicielski shared_ptr: świat pozostaje własnością sesji.
		std::shared_ptr<zenkit::Object> root(world_.get(), [](zenkit::Object*) {});
		ar->write_object(root, version_);
		// BIN_SAFE: tabela skrótów i liczba obiektów są zapisywane dopiero w write_header() (jak w zkprobe);
		// bez tego plik kończy się przed tabelą i nie daje się odczytać.
		if (binsafe) ar->write_header();
	} catch (std::exception const& e) {
		std::filesystem::remove(work, ec);
		throw OfflineError("write_failed", std::string("zapis nie powiódł się: ") + e.what());
	}

	// G-07: obiekty nieznanych klas wstawiane są do pliku zapisanego przez ZenKit, zanim plik zostanie zweryfikowany.
	json unknown_objects = nullptr;
	if (!unknown_classes_.empty()) {
		try {
			unknown_objects = carry_unknown(work);
		} catch (...) {
			std::filesystem::remove(work, ec);
			throw;
		}
	}

	try {
		require_nameable_fields(work);
	} catch (...) {
		std::filesystem::remove(work, ec);
		throw;
	}

	// Odcisk stanu w pamięci liczy się równolegle z weryfikacją w procesie potomnym: oba tylko czytają.
	// Destruktor future czeka na wątek, więc każde wcześniejsze wyjście (błąd weryfikacji) jest bezpieczne.
	auto expected_future = std::async(std::launch::async, [this]() { return world_fingerprint(*world_); });
	// Ponowny odczyt w procesie potomnym: awaria odczytu nie zabija procesu ZenBridge.
	auto tmp = std::filesystem::path(work.string() + ".fingerprint.tmp");
	auto verifier_args = verifier_args_;
	verifier_args.push_back(work.string());
	auto proc = run_process(verifier_, verifier_args, tmp, scaled_timeout_ms(verify_timeout_ms_, work), std::uint64_t(child_memory_mb_) << 20);
	auto cleanup = [&]() {
		std::filesystem::remove(tmp, ec);
	};
	auto fail = [&](const char* code, const char* message, json details) {
		cleanup();
		std::filesystem::remove(work, ec);
		throw OfflineError(code, message, std::move(details));
	};
	if (!proc.started) {
		fail("verifier_unavailable", "nie udało się uruchomić weryfikatora; plik usunięto", {{"error", proc.error}});
	}
	if (proc.timed_out) {
		fail("verification_crashed", "weryfikator przekroczył limit czasu; plik usunięto",
		     {{"timeout_ms", verify_timeout_ms_}});
	}
	if (proc.crashed) {
		fail("verification_crashed", "odczyt zapisanego pliku zakończył się awarią procesu potomnego; plik usunięto",
		     {{"signal", proc.signal}, {"exit_code", proc.exit_code}});
	}
	if (proc.exit_code != 0) {
		if (keep_failed) { // diagnoza: zachowaj nieczytelny plik zamiast go usuwać
			auto kept = std::filesystem::path(output.string() + ".verification_failed.unreadable");
			std::filesystem::rename(work, kept, ec);
			cleanup();
			throw OfflineError("verification_failed", "weryfikator nie odczytał zapisanego pliku; plik zachowano do diagnozy",
			                   {{"exit_code", proc.exit_code}, {"kept_file", kept.string()}});
		}
		fail("verification_failed", "weryfikator nie odczytał zapisanego pliku; plik usunięto",
		     {{"exit_code", proc.exit_code}});
	}

	json actual;
	try {
		std::ifstream in(tmp, std::ios::binary);
		actual = json::parse(in);
	} catch (std::exception const& e) {
		fail("verification_failed", "nie udało się odczytać odcisku świata; plik usunięto", {{"detail", e.what()}});
	}
	cleanup();
	// A-02: zapisany plik musi się odczytać bez błędów. Nieznane klasy przeniesione bajt w bajt są rozliczone osobno.
	if (const auto issues = actual.value("reader_issues", json::array()); !issues.empty()) {
		fail("verification_failed", "ponowny odczyt zapisanego pliku zgłosił błędy; plik usunięto", {{"reader_errors", issues}});
	}

	json expected;
	try {
		expected = expected_future.get();
	} catch (std::exception const& e) {
		fail("verification_failed", "nie udało się policzyć odcisku świata w pamięci; plik usunięto", {{"detail", e.what()}});
	}
	// ZB-14: odcisk z pliku przychodzi jako UTF-8 (weryfikator sanityzuje wyjście), więc i stan z pamięci sprowadzamy do tej postaci.
	sanitize_json_text(expected);
	if (!ascii) {
		keep_stored_bits(expected);
		keep_stored_bits(actual);
	}
	json all_diffs = diff_fingerprints(expected, actual, 100000, ascii ? 1e-5 : 0.0);
	json diffs = json::array();
	for (size_t i = 0; i < all_diffs.size() && i < 50; ++i) diffs.push_back(all_diffs[i]);
	json summary = {{"vob_count", actual["vobs"].size()},
	                {"waypoints", actual["waypoints"].size()},
	                {"edges", actual["edges"].size()},
	                {"vertices", actual["mesh"]["vertices"]},
	                {"bsp_nodes", actual["bsp"]["nodes"]},
	                {"differences", diffs.size()}};
	if (!all_diffs.empty()) {
		// Histogram różnic po polu (np. "vobs.rot0", "vobs.raw", "waypoints.count") ułatwia ustalenie przyczyny na prawdziwych światach.
		std::map<std::string, size_t> by_field;
		for (auto const& d : all_diffs) {
			std::string w = d["where"].get<std::string>();
			auto br = w.find('[');
			auto dot = w.find("].");
			by_field[br == std::string::npos ? w : (dot == std::string::npos ? w.substr(0, br) : w.substr(0, br) + "." + w.substr(dot + 2))]++;
		}
		json details = {{"summary", summary}, {"total_differences", all_diffs.size()}, {"differences_by_field", by_field}, {"differences", diffs}};
		std::string note = "plik usunięto";
		if (keep_failed) {
			auto kept = std::filesystem::path(output.string() + ".verification_failed");
			std::error_code ec2;
			if (std::filesystem::exists(kept, ec2)) kept = std::filesystem::path(output.string() + ".verification_failed." + std::to_string(std::time(nullptr)));
			std::filesystem::rename(work, kept, ec2);
			if (!ec2) { details["kept_file"] = kept.string(); note = "plik zachowano do diagnozy (nie jest zatwierdzonym wynikiem)"; }
			else std::filesystem::remove(work, ec);
		} else {
			std::filesystem::remove(work, ec);
		}
		throw OfflineError("verification_failed", "zapisany świat różni się od stanu w pamięci; " + note, std::move(details));
	}
	// Tabela identyfikatorów powstaje obok pliku wynikowego (ta sama nazwa + .zbids.json).
	const auto table_work = id_table_path(work);
	{
		std::ofstream out(table_work, std::ios::binary);
		if (out) {
			// ZB-14: plik JSON musi być w UTF-8; nazwy z CP1250 są tu zamieniane, a przy odczycie wracają do bajtów świata.
			json table = id_table();
			// ZB-15: tabela opisuje dokladnie te bajty swiata, ktore za chwile zostana zatwierdzone.
			table["world_sha256"] = sha256_file_hex(work);
			sanitize_json_text(table);
			out << table.dump(2);
		}
		if (!out) {
			std::filesystem::remove(work, ec);
			throw OfflineError("write_failed", "nie udało się zapisać tabeli identyfikatorów", {{"path", table_work.string()}});
		}
	}
	// Zatwierdzenie w dwóch krokach, z wycofaniem. Najpierw tabela identyfikatorów, potem plik świata.
	// Plik świata (rename) jest punktem zatwierdzenia: pojawia się wyłącznie po udanych obu krokach, więc
	// błąd nigdy nie zostawia zapisanego świata bez tabeli. Awaria kroku 2 usuwa już przeniesioną tabelę.
	// Osierocona tabela bez świata (zerwany proces) jest nieszkodliwa i zostanie nadpisana przy kolejnym zapisie.
	const auto table_final = id_table_path(output);
	// ZB-16: poprzednia tabela identyfikatorów (jeśli jest) zostaje odłożona na bok; wycofanie ją przywraca, a nie kasuje.
	const auto table_prev = std::filesystem::path(table_final.string() + ".prev-" + unique_token());
	std::error_code step_ec;
	bool had_prev = false;
	if (std::filesystem::exists(table_final, step_ec)) {
		std::filesystem::rename(table_final, table_prev, step_ec);
		if (step_ec) {
			std::filesystem::remove(work, ec);
			std::filesystem::remove(table_work, ec);
			throw OfflineError("write_failed", "nie udało się odłożyć poprzedniej tabeli identyfikatorów; nic nie zapisano",
			                   {{"step", 0}, {"error", step_ec.message()}});
		}
		had_prev = true;
	}
	step_ec.clear();
	commit_rename(table_work, table_final, step_ec);
	if (step_ec) {
		if (had_prev) {
			std::error_code restore_ec;
			std::filesystem::rename(table_prev, table_final, restore_ec);
		}
		std::filesystem::remove(work, ec);
		std::filesystem::remove(table_work, ec);
		throw OfflineError("write_failed", "zatwierdzenie zapisu nie powiodło się (krok 1: tabela identyfikatorów); nic nie zapisano",
		                   {{"step", 1}, {"output", output.string()}, {"error", step_ec.message()}});
	}
	commit_rename(work, output, step_ec);
	if (step_ec) {
		std::error_code rollback_ec, restore_ec;
		std::filesystem::remove(table_final, rollback_ec);
		if (had_prev) std::filesystem::rename(table_prev, table_final, restore_ec);
		std::filesystem::remove(work, ec);
		json details = {{"step", 2}, {"output", output.string()}, {"error", step_ec.message()}, {"rolled_back", !rollback_ec && !restore_ec}};
		if (rollback_ec || restore_ec) details["leftover_table"] = table_final.string();
		throw OfflineError("write_failed", "zatwierdzenie zapisu nie powiodło się (krok 2: plik świata); tabelę wycofano",
		                   std::move(details));
	}
	if (had_prev) std::filesystem::remove(table_prev, ec);
	return json {
	    {"output", output.string()},
	    {"experimental", true},
	    {"format", ascii ? "ascii" : (binsafe ? "binsafe" : "binary")},
	    {"mesh_preserved", mesh_preserved_},
	    {"mesh_state", mesh_state_},
	    {"integrity",
	     "po ponownym odczycie (osobny proces) zgodne: każdy VOb (typ, nazwa, transformacja, wizualizacja, flagi, "
	     "właściwości klas), WayNet, siatka (w tym materiały) i BSP. NIE sprawdzono: dataRaw, zgodność bajtowa, odczyt w grze."},
	    {"verification", summary},
	    {"backup", backup_info},
	    {"unknown_objects", unknown_objects},
	    {"visual_class_mismatches", std::count_if(pre["issues"].begin(), pre["issues"].end(), [](const json& i) { return i.value("code", "") == "visual_class_mismatch"; })},
	};
}

// ---------------------------------------------------------------------------
// Porównanie światów (tylko odczyt)
// ---------------------------------------------------------------------------

json WorldSession::compare(const std::filesystem::path& a, const std::filesystem::path& b) {
	zenkit::GameVersion va_version = zenkit::GameVersion::GOTHIC_2;
	zenkit::GameVersion vb_version = zenkit::GameVersion::GOTHIC_2;
	std::vector<std::string> unknown[2], partial[2], errors[2];
	auto wa = load_world(a, va_version, &unknown[0], &partial[0], &errors[0]);
	auto wb = load_world(b, vb_version, &unknown[1], &partial[1], &errors[1]);

	auto signatures = [](const zenkit::World& w) -> std::map<std::string, int> {
		std::map<std::string, int> sig;
		std::function<void(const VirtualObject&)> rec = [&](const VirtualObject& o) {
			sig[format_key(o)]++;
			for (auto const& c : o.children) if (c) rec(*c);
		};
		for (auto const& r : w.world_vobs) if (r) rec(*r);
		// ZB-08: węzły WayNet z pełnym stanem (pozycja, kierunek, flagi) i krawędzie; zmiana współrzędnej to inna sygnatura.
		if (w.way_net) {
			for (auto const& pt : w.way_net->points) {
				if (!pt) continue;
				std::ostringstream os;
				os.precision(9);
				os << "WP|" << pt->name << '|' << pt->position.x << ',' << pt->position.y << ',' << pt->position.z << '|'
				   << pt->direction.x << ',' << pt->direction.y << ',' << pt->direction.z << '|' << pt->water_depth << '|'
				   << pt->under_water << '|' << pt->free_point;
				sig[os.str()]++;
			}
			for (auto const& e : w.way_net->edges) {
				if (!e.first || !e.second) {
					sig["EDGE|<niepełna>"]++;
					continue;
				}
				auto x = e.first->name, y = e.second->name;
				sig["EDGE|" + (x < y ? x + "|" + y : y + "|" + x)]++;
			}
		}
		return sig;
	};
	auto sa = signatures(*wa);
	auto sb = signatures(*wb);

	json only_a = json::array(), only_b = json::array();
	for (auto const& [key, n] : sa) {
		int other = sb.count(key) ? sb.at(key) : 0;
		if (n > other) only_a.push_back({{"key", key}, {"count", n - other}});
	}
	for (auto const& [key, n] : sb) {
		int other = sa.count(key) ? sa.at(key) : 0;
		if (n > other) only_b.push_back({{"key", key}, {"count", n - other}});
	}

	size_t pa = wa->way_net ? wa->way_net->points.size() : 0;
	size_t pb = wb->way_net ? wb->way_net->points.size() : 0;
	size_t va = wa->world_mesh.vertices.size(), vb = wb->world_mesh.vertices.size();
	size_t ga = wa->world_mesh.geometry.size(), gb = wb->world_mesh.geometry.size();
	size_t ma = wa->world_mesh.materials.size(), mb = wb->world_mesh.materials.size();

	size_t na = count_vobs(wa->world_vobs), nb = count_vobs(wb->world_vobs);
	json incomplete = json::object(); // plik odczytany ze stratami: "identyczne" dotyczyłoby tylko tego, co ZenKit zrozumiał
	for (int i = 0; i < 2; ++i) {
		json issues = json::array();
		for (auto const& c : unknown[i]) issues.push_back("Unknown object type: " + c);
		for (auto const& c : partial_without_unknown(partial[i], unknown[i])) issues.push_back("Object not fully loaded: " + c);
		for (auto const& m : errors[i]) if (m.find("Unknown object type: ") == std::string::npos) issues.push_back(m);
		if (!issues.empty()) incomplete[i == 0 ? "a" : "b"] = issues;
	}
	bool identical = incomplete.empty() && only_a.empty() && only_b.empty() && pa == pb && va == vb && ga == gb && ma == mb;
	return json {
	    {"a", a.string()},
	    {"b", b.string()},
	    {"identical", identical},
	    {"incomplete_read", incomplete},
	    {"vob_count", {{"a", na}, {"b", nb}}},
	    {"waypoints", {{"a", pa}, {"b", pb}}},
	    {"vertices", {{"a", va}, {"b", vb}}},
	    {"polygons", {{"a", ga}, {"b", gb}}},
	    {"materials", {{"a", ma}, {"b", mb}}},
	    {"only_in_a", only_a},
	    {"only_in_b", only_b},
	    {"note", "porównanie po typie, nazwie i pozycji (pełna precyzja), węzłach WayNet (pozycja, kierunek, flagi) i krawędziach; kolejność i dane pomocnicze nie są porównywane"},
	};
}

// ---------------------------------------------------------------------------
// Prefaby: poddrzewo VOb zapisane jako osobny świat ZEN (bez geometrii)
// ---------------------------------------------------------------------------

json WorldSession::export_prefab(const std::string& id, const std::filesystem::path& output, bool recenter) {
	return export_prefab(std::vector<std::string> {id}, output, recenter);
}

json WorldSession::export_prefab(const std::vector<std::string>& ids, const std::filesystem::path& output, bool recenter) {
	if (ids.empty()) throw OfflineError("invalid_params", "brak obiektów do eksportu");
	std::vector<std::shared_ptr<VirtualObject>> srcs;
	std::set<const VirtualObject*> chosen;
	for (auto const& id : ids) {
		auto o = shared_object(id);
		if (chosen.insert(o.get()).second) srcs.push_back(o);
	}
	// Obiekty, których przodek też jest wybrany, wchodzą wraz z przodkiem (bez duplikatów).
	std::vector<std::shared_ptr<VirtualObject>> roots;
	for (auto const& o : srcs) {
		bool nested = false;
		for (auto it = parent_of_.find(o.get()); it != parent_of_.end() && it->second; it = parent_of_.find(it->second)) {
			if (chosen.count(it->second)) { nested = true; break; }
		}
		if (!nested) roots.push_back(o);
	}
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik prefabu już istnieje; eksport nie nadpisuje plików",
		                   {{"output", output.string()}});
	}
	if (std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(source_, ec)) {
		throw OfflineError("output_is_source", "eksport nie może nadpisać pliku źródłowego");
	}
	std::vector<std::shared_ptr<VirtualObject>> clones;
	for (auto const& r : roots) clones.push_back(deep_clone(*r));
	if (recenter) {
		// Jeden korzeń: jego pozycja; wiele: środek XZ korzeni i najniższe Y.
		zenkit::Vec3 o = roots.front()->position;
		if (roots.size() > 1) {
			double sx = 0, sz = 0;
			float miny = roots.front()->position.y;
			for (auto const& r : roots) { sx += r->position.x; sz += r->position.z; miny = std::min(miny, r->position.y); }
			o = zenkit::Vec3(static_cast<float>(sx / roots.size()), miny, static_cast<float>(sz / roots.size()));
		}
		std::function<void(VirtualObject&)> sub = [&](VirtualObject& v) {
			v.position = zenkit::Vec3(v.position.x - o.x, v.position.y - o.y, v.position.z - o.z);
			shift_mover_keyframes(v, -o.x, -o.y, -o.z);
			for (auto const& ch : v.children) sub(*ch);
		};
		for (auto const& c : clones) sub(*c);
	}
	zenkit::World prefab;
	for (auto const& c : clones) prefab.world_vobs.push_back(c);
	json expected;
	try {
		expected = world_fingerprint(prefab);
		auto out = zenkit::Write::to(output);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		std::shared_ptr<zenkit::Object> root(&prefab, [](zenkit::Object*) {});
		ar->write_object(root, version_);
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", std::string("eksport prefabu nie powiódł się: ") + e.what());
	}
	// Weryfikacja odczytem w tym samym procesie (świat bez geometrii; poprawka BSP chroni przed awarią).
	json actual;
	try {
		zenkit::GameVersion v = version_;
		actual = world_fingerprint(*load_world(output, v));
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("verification_failed", std::string("nie udało się odczytać eksportu: ") + e.what());
	}
	keep_stored_bits(expected);
	keep_stored_bits(actual);
	if (actual["vobs"] != expected["vobs"]) {
		std::filesystem::remove(output, ec);
		throw OfflineError("verification_failed", "odczytany prefab różni się od eksportowanego; plik usunięto",
		                   {{"differences", diff_fingerprints(expected, actual, 10)}});
	}
	size_t count = 0;
	std::function<void(const VirtualObject&)> cnt = [&](const VirtualObject& v) {
		++count;
		for (auto const& ch : v.children) cnt(*ch);
	};
	for (auto const& c : clones) cnt(*c);
	return json {{"output", output.string()}, {"object_count", count}, {"root_count", clones.size()}, {"recentered", recenter},
	             {"status", "eksperymentalne: zweryfikowano tylko odczytem własnym (bez gry)"}};
}

json WorldSession::import_prefab(const std::filesystem::path& path, std::optional<std::string> parent_id,
                                 const std::array<float, 3>& offset, const std::string& name_prefix, const std::string& name_conflict) {
	if (name_conflict != "keep" && name_conflict != "rename" && name_conflict != "error") {
		throw OfflineError("invalid_params", "name_conflict: keep | rename | error", {{"name_conflict", name_conflict}});
	}
	if (name_prefix.size() > 60) throw OfflineError("invalid_params", "name_prefix: najwyżej 60 znaków");
	require_edit("import_prefab");
	zenkit::Vec3 off = to_vec3(offset);
	require_finite(off, "offset");
	std::shared_ptr<VirtualObject> parent;
	if (parent_id) parent = shared_object(*parent_id);
	zenkit::GameVersion v = version_;
	std::vector<std::string> prefab_unknown;
	std::vector<std::string> prefab_partial;
	std::vector<std::string> prefab_errors;
	auto prefab = load_world(path, v, &prefab_unknown, &prefab_partial, &prefab_errors);
	require_clean_read(path, prefab_unknown, prefab_partial, prefab_errors, "import prefabu");
	if (const auto audit = audit_source(path); !audit["ok"].get<bool>()) {
		throw OfflineError("fields_would_be_lost", "import prefabu: plik zawiera dane, których nie da się odczytać bez strat", {{"path", path.string()}, {"losses", audit["losses"]}});
	}
	// ZB-12: prefab z klasami nieznanymi ZenKit to niepełna hierarchia; bez zgody nie wolno jej dołączyć po cichu.
	if ((!prefab_unknown.empty() || !prefab_partial.empty()) && !allow_class_loss_) {
		throw OfflineError("unknown_classes_would_be_lost",
		                   "prefab zawiera obiekty klas nieznanych ZenKit; import wstawiłby niepełną hierarchię (set_allow_class_loss=true, aby świadomie zaimportować bez nich)",
		                   {{"classes", prefab_unknown}});
	}
	if (prefab->world_vobs.empty()) throw OfflineError("empty_prefab", "plik nie zawiera obiektów VOb");
	std::vector<std::shared_ptr<VirtualObject>> roots;
	for (auto const& r : prefab->world_vobs) {
		if (r) roots.push_back(r);
	}
	// Nazwy: prefiks, konflikty z istniejącymi obiektami (keep = bez zmian, rename = kolejne wolne nazwy, error = odmowa)
	// oraz przepisanie odwołań wewnątrz prefabu (target itp.), aby wyzwalacze nadal wskazywały swoje obiekty.
	std::map<std::string, std::string> renames;
	json conflicts = json::array();
	{
		std::set<std::string> taken;
		visit([&](const VirtualObject& o, const VirtualObject*, int) { if (!o.vob_name.empty()) taken.insert(o.vob_name); });
		std::vector<VirtualObject*> all;
		std::function<void(VirtualObject&)> collect = [&](VirtualObject& o) { all.push_back(&o); for (auto const& ch : o.children) if (ch) collect(*ch); };
		for (auto const& r : roots) collect(*r);
		for (auto* o : all) {
			if (o->vob_name.empty() || renames.count(o->vob_name)) continue;
			std::string candidate = name_prefix + o->vob_name;
			bool clash = taken.count(candidate) > 0;
			if (clash) {
				conflicts.push_back({{"name", candidate}, {"original", o->vob_name}});
				if (name_conflict == "error") throw OfflineError("name_conflict", "nazwa z prefabu koliduje z istniejącym obiektem", {{"name", candidate}});
				if (name_conflict == "rename") {
					for (int k = 2;; ++k) {
						auto alt = candidate + "_" + std::to_string(k);
						if (!taken.count(alt)) { candidate = alt; break; }
					}
				}
			}
			if (!clash || name_conflict != "keep") taken.insert(candidate);
			renames[o->vob_name] = candidate;
		}
		for (auto* o : all) {
			for (auto const* cp : class_properties_for(*o)) {
				if (cp->kind != PropKind::String) continue;
				auto v = cp->get(*o);
				if (v.is_string()) if (auto it = renames.find(v.get<std::string>()); it != renames.end() && it->second != it->first) cp->set(*o, json(it->second));
			}
		}
		for (auto* o : all) if (auto it = renames.find(o->vob_name); it != renames.end()) o->vob_name = it->second;
	}
	return atomically([&]() {
		json ids = json::array();
		size_t total = 0;
		for (auto const& root : roots) {
			std::function<void(const std::shared_ptr<VirtualObject>&)> prep = [&](const std::shared_ptr<VirtualObject>& o) {
				o->position = zenkit::Vec3(o->position.x + off.x, o->position.y + off.y, o->position.z + off.z);
				shift_mover_keyframes(*o, off.x, off.y, off.z);
				require_finite(o->position, "import_prefab position");
				retained_.push_back(o);
				id_of_[o.get()] = allocate_id();
				++total;
				for (auto const& ch : o->children) {
					if (ch) prep(ch);
				}
			};
			prep(root);
			auto& list = parent ? parent->children : world_->world_vobs;
			list.push_back(root);
			index_subtree(root, parent.get());
			auto slot = slot_of(root);
			push_op([this, root]() { detach(root); }, [this, root, slot]() { attach(root, slot); });
			ids.push_back(id_of(root.get()));
			record({"import_prefab", id_of(root.get()), "", nullptr, vob_json(*root, false)});
		}
		return json {{"root_ids", ids}, {"object_count", total}, {"name_conflicts", conflicts}, {"renamed", name_conflict == "rename" || !name_prefix.empty()},
		             {"skipped_unknown_classes", prefab_unknown}};
	});
}

// ---------------------------------------------------------------------------
// Kolizje, promienie i rozmieszczanie
// ---------------------------------------------------------------------------

namespace {
struct RayHit {
	double t = 0;
	size_t polygon = 0;
	std::array<double, 3> normal {};
};

// Möller–Trumbore, obustronny.
bool ray_triangle(const double o[3], const double d[3], const zenkit::Vec3& a, const zenkit::Vec3& b,
                  const zenkit::Vec3& c, double& t_out, std::array<double, 3>& n_out) {
	double e1[3] = {b.x - double(a.x), b.y - double(a.y), b.z - double(a.z)};
	double e2[3] = {c.x - double(a.x), c.y - double(a.y), c.z - double(a.z)};
	double p[3] = {d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]};
	double det = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2];
	if (std::fabs(det) < 1e-12) return false;
	double inv = 1.0 / det;
	double tv[3] = {o[0] - a.x, o[1] - a.y, o[2] - a.z};
	double u = (tv[0] * p[0] + tv[1] * p[1] + tv[2] * p[2]) * inv;
	if (u < 0.0 || u > 1.0) return false;
	double q[3] = {tv[1] * e1[2] - tv[2] * e1[1], tv[2] * e1[0] - tv[0] * e1[2], tv[0] * e1[1] - tv[1] * e1[0]};
	double v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) * inv;
	if (v < 0.0 || u + v > 1.0) return false;
	double t = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) * inv;
	if (t < 0.0) return false;
	t_out = t;
	double nx = e1[1] * e2[2] - e1[2] * e2[1], ny = e1[2] * e2[0] - e1[0] * e2[2], nz = e1[0] * e2[1] - e1[1] * e2[0];
	double len = std::sqrt(nx * nx + ny * ny + nz * nz);
	if (len > 0) {
		nx /= len;
		ny /= len;
		nz /= len;
	}
	n_out = {nx, ny, nz};
	return true;
}

// Wywołuje fn(polygon_index, a, b, c) dla każdego trójkąta wachlarza poprawnych wielokątów.
template <class Fn> void for_each_triangle(const zenkit::Mesh& mesh, Fn&& fn) {
	for (size_t pi = 0; pi < mesh.geometry.size(); ++pi) {
		auto const& p = mesh.geometry[pi];
		if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_vertex_indices.size()) continue;
		bool ok = true;
		for (size_t i = 0; i < p.index_count; ++i) {
			if (mesh.polygon_vertex_indices[p.index_offset + i] >= mesh.vertices.size()) ok = false;
		}
		if (!ok) continue;
		auto v = [&](size_t i) -> const zenkit::Vec3& {
			return mesh.vertices[mesh.polygon_vertex_indices[p.index_offset + i]];
		};
		for (size_t i = 1; i + 1 < p.index_count; ++i) fn(pi, v(0), v(i), v(i + 1));
	}
}

bool aabb_overlap(const zenkit::AxisAlignedBoundingBox& a, const zenkit::AxisAlignedBoundingBox& b, float margin) {
	return a.min.x - margin <= b.max.x && a.max.x + margin >= b.min.x && a.min.y - margin <= b.max.y &&
	       a.max.y + margin >= b.min.y && a.min.z - margin <= b.max.z && a.max.z + margin >= b.min.z;
}
bool bbox_valid(const zenkit::AxisAlignedBoundingBox& b) {
	return std::isfinite(b.min.x) && std::isfinite(b.max.x) && std::isfinite(b.min.y) && std::isfinite(b.max.y) &&
	       std::isfinite(b.min.z) && std::isfinite(b.max.z) && b.min.x <= b.max.x && b.min.y <= b.max.y &&
	       b.min.z <= b.max.z && !(b.min.x == 0 && b.max.x == 0 && b.min.y == 0 && b.max.y == 0 && b.min.z == 0 && b.max.z == 0);
}
} // namespace

struct WorldSession::TriGrid {
	struct Tri { std::uint32_t poly, a, b, c; };
	std::vector<Tri> tris;
	float min_x = 0, min_z = 0, cell = 1;
	int nx = 1, nz = 1;
	std::vector<std::uint32_t> start;  // nx*nz+1, CSR
	std::vector<std::uint32_t> items;  // indeksy w tris
};

namespace {
// Używany tylko dla dużych siatek; mała siatka jest szybciej przeszukiwana wprost.
constexpr size_t kGridThreshold = 4000;
} // namespace

std::shared_ptr<WorldSession::TriGrid> WorldSession::build_grid() const {
	auto g = std::make_shared<TriGrid>();
	const auto& mesh = world_->world_mesh;
	for (size_t pi = 0; pi < mesh.geometry.size(); ++pi) {
		auto const& p = mesh.geometry[pi];
		if (p.index_count < 3 || p.index_offset + p.index_count > mesh.polygon_vertex_indices.size()) continue;
		bool ok = true;
		for (size_t i = 0; i < p.index_count; ++i) if (mesh.polygon_vertex_indices[p.index_offset + i] >= mesh.vertices.size()) ok = false;
		if (!ok) continue;
		auto vi = [&](size_t i) { return static_cast<std::uint32_t>(mesh.polygon_vertex_indices[p.index_offset + i]); };
		for (size_t i = 1; i + 1 < p.index_count; ++i) g->tris.push_back({static_cast<std::uint32_t>(pi), vi(0), vi(i), vi(i + 1)});
	}
	if (g->tris.empty()) return g;
	float lx = 1e30f, lz = 1e30f, hx = -1e30f, hz = -1e30f;
	for (auto const& v : mesh.vertices) {
		if (!std::isfinite(v.x) || !std::isfinite(v.z)) continue;
		lx = std::min(lx, v.x); hx = std::max(hx, v.x);
		lz = std::min(lz, v.z); hz = std::max(hz, v.z);
	}
	double w = std::max(1.0, double(hx) - lx), h = std::max(1.0, double(hz) - lz);
	double cells = std::clamp(double(g->tris.size()) / 2.0, 1.0, 4.0e6);
	double cell = std::sqrt(w * h / cells);
	cell = std::max(cell, std::max(w, h) / 2000.0);
	g->cell = static_cast<float>(cell);
	g->min_x = lx;
	g->min_z = lz;
	g->nx = std::max(1, static_cast<int>(w / cell) + 1);
	g->nz = std::max(1, static_cast<int>(h / cell) + 1);
	auto cell_range = [&](const TriGrid::Tri& t, int& x0, int& x1, int& z0, int& z1) {
		const auto &a = mesh.vertices[t.a], &b = mesh.vertices[t.b], &c = mesh.vertices[t.c];
		auto cx = [&](float x) { return std::clamp(static_cast<int>((double(x) - g->min_x) / g->cell), 0, g->nx - 1); };
		auto cz = [&](float z) { return std::clamp(static_cast<int>((double(z) - g->min_z) / g->cell), 0, g->nz - 1); };
		x0 = cx(std::min({a.x, b.x, c.x})); x1 = cx(std::max({a.x, b.x, c.x}));
		z0 = cz(std::min({a.z, b.z, c.z})); z1 = cz(std::max({a.z, b.z, c.z}));
	};
	size_t ncell = static_cast<size_t>(g->nx) * static_cast<size_t>(g->nz);
	g->start.assign(ncell + 1, 0);
	for (auto const& t : g->tris) {
		int x0, x1, z0, z1;
		cell_range(t, x0, x1, z0, z1);
		for (int z = z0; z <= z1; ++z) for (int x = x0; x <= x1; ++x) ++g->start[static_cast<size_t>(z) * g->nx + x + 1];
	}
	for (size_t i = 0; i < ncell; ++i) g->start[i + 1] += g->start[i];
	g->items.resize(g->start.back());
	std::vector<std::uint32_t> fill(g->start.begin(), g->start.end() - 1);
	for (size_t ti = 0; ti < g->tris.size(); ++ti) {
		int x0, x1, z0, z1;
		cell_range(g->tris[ti], x0, x1, z0, z1);
		for (int z = z0; z <= z1; ++z) for (int x = x0; x <= x1; ++x) g->items[fill[static_cast<size_t>(z) * g->nx + x]++] = static_cast<std::uint32_t>(ti);
	}
	return g;
}

json WorldSession::raycast(const std::array<float, 3>& origin, const std::array<float, 3>& direction,
                           float max_distance, bool solid_only) const {
	require_finite(to_vec3(origin), "origin");
	double len = std::sqrt(double(direction[0]) * direction[0] + double(direction[1]) * direction[1] +
	                       double(direction[2]) * direction[2]);
	if (!(len > 1e-9) || !std::isfinite(len)) throw OfflineError("invalid_params", "direction musi być niezerowym wektorem");
	if (!(max_distance > 0) || !std::isfinite(max_distance)) throw OfflineError("invalid_params", "max_distance musi być > 0");
	double o[3] = {origin[0], origin[1], origin[2]};
	double d[3] = {direction[0] / len, direction[1] / len, direction[2] / len};
	const auto& mesh = world_->world_mesh;
	bool hit = false;
	RayHit best;
	best.t = max_distance;
	auto consider = [&](size_t pi, const zenkit::Vec3& a, const zenkit::Vec3& b, const zenkit::Vec3& c) {
		if (solid_only) {
			auto m = mesh.geometry[pi].material;
			if (m < mesh.materials.size() && mesh.materials[m].disable_collision) return;
		}
		double t;
		std::array<double, 3> n;
		if (ray_triangle(o, d, a, b, c, t, n) && t <= best.t) {
			if (!hit || t < best.t || (t == best.t && pi < best.polygon)) {
				best.t = t;
				best.polygon = pi;
				best.normal = n;
				hit = true;
			}
		}
	};
	if (!use_grid_ || mesh.geometry.size() < kGridThreshold) {
		for_each_triangle(mesh, consider);
	} else {
		if (!grid_) grid_ = build_grid();
		auto const& g = *grid_;
		if (!g.tris.empty()) {
			// Przejście przez komórki XZ (Amanatides–Woo) wzdłuż odcinka o długości max_distance.
			double gx0 = g.min_x, gz0 = g.min_z, gx1 = g.min_x + double(g.nx) * g.cell, gz1 = g.min_z + double(g.nz) * g.cell;
			double s_in = 0.0, s_out = 1.0;
			double px = o[0], pz = o[2], dx = d[0] * max_distance, dz = d[2] * max_distance;
			bool inside = true;
			auto clip = [&](double p, double dd, double lo, double hi) {
				if (std::fabs(dd) < 1e-12) {
					if (p < lo || p > hi) inside = false;
					return;
				}
				double s0 = (lo - p) / dd, s1 = (hi - p) / dd;
				if (s0 > s1) std::swap(s0, s1);
				s_in = std::max(s_in, s0);
				s_out = std::min(s_out, s1);
			};
			clip(px, dx, gx0, gx1);
			clip(pz, dz, gz0, gz1);
			if (inside && s_in <= s_out) {
				double sx = px + dx * s_in, sz = pz + dz * s_in;
				int cx = std::clamp(static_cast<int>((sx - gx0) / g.cell), 0, g.nx - 1);
				int cz = std::clamp(static_cast<int>((sz - gz0) / g.cell), 0, g.nz - 1);
				int stepx = dx > 0 ? 1 : -1, stepz = dz > 0 ? 1 : -1;
				const double inf = 1e300;
				double tmx = std::fabs(dx) < 1e-12 ? inf : (gx0 + (cx + (stepx > 0 ? 1 : 0)) * g.cell - px) / dx;
				double tmz = std::fabs(dz) < 1e-12 ? inf : (gz0 + (cz + (stepz > 0 ? 1 : 0)) * g.cell - pz) / dz;
				double tdx = std::fabs(dx) < 1e-12 ? inf : g.cell / std::fabs(dx);
				double tdz = std::fabs(dz) < 1e-12 ? inf : g.cell / std::fabs(dz);
				for (;;) {
					size_t ci = static_cast<size_t>(cz) * g.nx + cx;
					for (auto k = g.start[ci]; k < g.start[ci + 1]; ++k) {
						auto const& t = g.tris[g.items[k]];
						consider(t.poly, mesh.vertices[t.a], mesh.vertices[t.b], mesh.vertices[t.c]);
					}
					double next = std::min(tmx, tmz);
					if (next > s_out || (hit && next * max_distance > best.t)) break;
					if (tmx < tmz) {
						cx += stepx;
						tmx += tdx;
						if (cx < 0 || cx >= g.nx) break;
					} else {
						cz += stepz;
						tmz += tdz;
						if (cz < 0 || cz >= g.nz) break;
					}
				}
			}
		}
	}
	if (!hit) return json {{"hit", false}, {"polygons_tested", mesh.geometry.size()}};
	auto const& poly = mesh.geometry[best.polygon];
	std::string mat = poly.material < mesh.materials.size() ? mesh.materials[poly.material].name : "?";
	// normal zwracamy zwróconą ku promieniowi (dla terenu widzianego z góry wskazuje w górę); surowa normalna wielokąta z danych świata
	// jest w polygon_normal, a front_face mówi, czy promień trafił stronę, ku której ta normalna wskazuje.
	const double facing = double(best.normal[0]) * d[0] + double(best.normal[1]) * d[1] + double(best.normal[2]) * d[2];
	const double sign = facing > 0 ? -1.0 : 1.0;
	return json {{"hit", true}, {"distance", best.t},
	             {"point", json::array({o[0] + d[0] * best.t, o[1] + d[1] * best.t, o[2] + d[2] * best.t})},
	             {"normal", json::array({sign * best.normal[0], sign * best.normal[1], sign * best.normal[2]})},
	             {"polygon_normal", json::array({best.normal[0], best.normal[1], best.normal[2]})}, {"front_face", facing <= 0},
	             {"polygon", best.polygon}, {"material", mat}};
}

json WorldSession::find_overlaps(std::optional<std::string> type, float margin, size_t limit,
                                 std::optional<std::array<float, 3>> area_min,
                                 std::optional<std::array<float, 3>> area_max) const {
	if (!(margin >= 0) || !std::isfinite(margin)) throw OfflineError("invalid_params", "margin musi być >= 0");
	if (type && !vob_type_from_name(*type)) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", *type}});
	if (area_min.has_value() != area_max.has_value()) throw OfflineError("invalid_params", "area_min i area_max trzeba podać razem");
	zenkit::AxisAlignedBoundingBox area {};
	if (area_min) {
		for (size_t k = 0; k < 3; ++k) {
			if (!std::isfinite((*area_min)[k]) || !std::isfinite((*area_max)[k]) || (*area_min)[k] > (*area_max)[k]) {
				throw OfflineError("invalid_params", "area: area_min musi być <= area_max i skończone");
			}
		}
		area.min = {(*area_min)[0], (*area_min)[1], (*area_min)[2]};
		area.max = {(*area_max)[0], (*area_max)[1], (*area_max)[2]};
	}
	struct Item {
		const VirtualObject* obj;
		zenkit::AxisAlignedBoundingBox box;
		bool in_area;
	};
	std::vector<Item> items;
	size_t without_bbox = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (type && vob_type_name(vob_type_of(o)) != *type) return;
		if (!bbox_valid(o.bbox)) {
			++without_bbox;
			return;
		}
		items.push_back({&o, o.bbox, !area_min || aabb_overlap(o.bbox, area, 0)});
	});
	std::sort(items.begin(), items.end(), [](Item const& a, Item const& b) { return a.box.min.x < b.box.min.x; });
	auto is_ancestor = [&](const VirtualObject* anc, const VirtualObject* node) {
		for (auto it = parent_of_.find(node); it != parent_of_.end(); it = parent_of_.find(it->second)) {
			if (it->second == anc) return true;
		}
		return false;
	};
	json pairs = json::array();
	size_t total = 0;
	for (size_t i = 0; i < items.size(); ++i) {
		for (size_t j = i + 1; j < items.size(); ++j) {
			if (items[j].box.min.x - margin > items[i].box.max.x) break; // sweep po osi X
			// Filtr obszaru: co najmniej jeden z pary musi przecinać area (gdy area podano).
			if (!items[i].in_area && !items[j].in_area) continue;
			if (!aabb_overlap(items[i].box, items[j].box, margin)) continue;
			if (is_ancestor(items[i].obj, items[j].obj) || is_ancestor(items[j].obj, items[i].obj)) continue;
			++total;
			if (pairs.size() < limit) {
				pairs.push_back(json {{"a", id_of(items[i].obj)}, {"b", id_of(items[j].obj)},
				                      {"a_name", items[i].obj->vob_name}, {"b_name", items[j].obj->vob_name}});
			}
		}
	}
	return json {{"total_pairs", total}, {"returned", pairs.size()}, {"pairs", pairs},
	             {"objects_without_bbox", without_bbox}, {"area_filter", area_min.has_value()},
	             {"note", "bboxy pochodzą z pliku; obiekty dodane w sesji nie mają bboxa i są pomijane"}};
}

// Dokladny test trojkat-prostopadloscian (osie rozdzielajace, Akenine-Moller): true gdy sie przecinaja.
bool tri_box_overlap(const zenkit::Vec3& A, const zenkit::Vec3& B, const zenkit::Vec3& C, const zenkit::AxisAlignedBoundingBox& bx) {
	double c[3] = {(double(bx.min.x) + double(bx.max.x)) * 0.5, (double(bx.min.y) + double(bx.max.y)) * 0.5, (double(bx.min.z) + double(bx.max.z)) * 0.5};
	double e[3] = {(double(bx.max.x) - double(bx.min.x)) * 0.5, (double(bx.max.y) - double(bx.min.y)) * 0.5, (double(bx.max.z) - double(bx.min.z)) * 0.5};
	double v[3][3] = {{double(A.x) - c[0], double(A.y) - c[1], double(A.z) - c[2]},
	                  {double(B.x) - c[0], double(B.y) - c[1], double(B.z) - c[2]},
	                  {double(C.x) - c[0], double(C.y) - c[1], double(C.z) - c[2]}};
	auto separated = [&](const double ax[3]) {
		double p[3];
		for (int k = 0; k < 3; ++k) p[k] = v[k][0] * ax[0] + v[k][1] * ax[1] + v[k][2] * ax[2];
		double r = e[0] * std::fabs(ax[0]) + e[1] * std::fabs(ax[1]) + e[2] * std::fabs(ax[2]);
		double mn = (std::min)(p[0], (std::min)(p[1], p[2]));
		double mx = (std::max)(p[0], (std::max)(p[1], p[2]));
		return mn > r || mx < -r;
	};
	double f[3][3];
	for (int k = 0; k < 3; ++k) for (int d = 0; d < 3; ++d) f[k][d] = v[(k + 1) % 3][d] - v[k][d];
	for (int k = 0; k < 3; ++k) {
		for (int u = 0; u < 3; ++u) {
			double ux[3] = {0, 0, 0};
			ux[u] = 1.0;
			double ax[3] = {ux[1] * f[k][2] - ux[2] * f[k][1], ux[2] * f[k][0] - ux[0] * f[k][2], ux[0] * f[k][1] - ux[1] * f[k][0]};
			if (separated(ax)) return false;
		}
	}
	for (int u = 0; u < 3; ++u) {
		double ax[3] = {0, 0, 0};
		ax[u] = 1.0;
		if (separated(ax)) return false;
	}
	double n[3] = {f[0][1] * f[1][2] - f[0][2] * f[1][1], f[0][2] * f[1][0] - f[0][0] * f[1][2], f[0][0] * f[1][1] - f[0][1] * f[1][0]};
	return !separated(n);
}

// Czy VOb fizycznie zajmuje miejsce. Obiekt poziomu (zCVobLevelCompo) ma bbox całej mapy i bywa zapisany z cd_static (OLDWORLD),
// a jego geometrią jest siatka świata sprawdzana osobno; dźwięki, światła i strefy mają bbox zasięgu, bez kolizji.
static bool vob_takes_space(const VirtualObject& o) {
	return vob_type_of(o) != zenkit::VirtualObjectType::zCVobLevelCompo && (o.cd_static || o.cd_dynamic);
}

json WorldSession::placement_check(const std::array<float, 3>& c, const std::array<float, 3>& h) const {
	zenkit::Vec3 cv = to_vec3(c);
	require_finite(cv, "center");
	for (float x : h) {
		if (!(x >= 0) || !std::isfinite(x)) throw OfflineError("invalid_params", "half_extents muszą być >= 0");
	}
	zenkit::AxisAlignedBoundingBox box;
	box.min = zenkit::Vec3(c[0] - h[0], c[1] - h[1], c[2] - h[2]);
	box.max = zenkit::Vec3(c[0] + h[0], c[1] + h[1], c[2] + h[2]);
	json vobs = json::array();
	size_t vob_hits = 0, colliding_hits = 0;
	// Kolizja fizyczna tylko dla VObow z wlaczona detekcja (cd_static / cd_dynamic). Dzwieki i czesci poziomu (bez kolizji, duze bboxy) sa liczone osobno.
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (!bbox_valid(o.bbox) || !aabb_overlap(o.bbox, box, 0)) return;
		++vob_hits;
		bool collides = vob_takes_space(o);
		if (collides) ++colliding_hits;
		if (vobs.size() < 50) vobs.push_back(json {{"id", id_of(&o)}, {"name", o.vob_name}, {"collides", collides}});
	});
	std::set<size_t> polys;
	for_each_triangle(world_->world_mesh, [&](size_t pi, const zenkit::Vec3& a, const zenkit::Vec3& b, const zenkit::Vec3& cc) {
		zenkit::AxisAlignedBoundingBox t;
		t.min = zenkit::Vec3(std::min({a.x, b.x, cc.x}), std::min({a.y, b.y, cc.y}), std::min({a.z, b.z, cc.z}));
		t.max = zenkit::Vec3(std::max({a.x, b.x, cc.x}), std::max({a.y, b.y, cc.y}), std::max({a.z, b.z, cc.z}));
		if (aabb_overlap(t, box, 0) && tri_box_overlap(a, b, cc, box)) polys.insert(pi);
	});
	auto ground = raycast({c[0], c[1], c[2]}, {0, -1, 0}, 1.0e6f, true);
	json out {{"overlapping_vobs", vob_hits}, {"colliding_vobs", colliding_hits}, {"vobs", vobs}, {"overlapping_polygons", polys.size()}, {"ground", ground},
	          {"note", "wielokąty: dokładny test trójkąt-prostopadłościan (osie rozdzielające)"}};
	out["free"] = colliding_hits == 0 && polys.empty();
	return out;
}

json WorldSession::scatter_objects(const ScatterParams& sp) {
	if (!sp.dry_run) require_edit("scatter_objects");
	if (sp.count == 0 || sp.count > 20000) throw OfflineError("invalid_params", "count: 1..20000");
	if (sp.name_prefix.empty() || sp.name_prefix.size() > 100) throw OfflineError("invalid_params", "name_prefix: 1..100 znaków");
	{
		// klasa jest sprawdzana także przy dry_run: plan dla nieistniejącej klasy nie powinien udawać, że da się go wykonać
		auto vtype = vob_type_from_name(sp.type);
		if (!vtype) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", sp.type}});
		if (!vob_type_is_creatable(*vtype)) throw OfflineError("unsupported_type", "tego typu nie można jeszcze utworzyć w interfejsie", {{"type", sp.type}, {"creatable", creatable_types()}});
	}
	for (float f : {sp.min_spacing, sp.max_slope_deg, sp.offset_y, sp.area_a[0], sp.area_a[1], sp.area_b[0], sp.area_b[1]}) {
		if (!std::isfinite(f)) throw OfflineError("invalid_params", "wartości liczbowe muszą być skończone");
	}
	if (sp.min_spacing < 0 || sp.max_slope_deg < 0 || sp.max_slope_deg > 90) throw OfflineError("invalid_params", "min_spacing >= 0, max_slope_deg 0..90");
	for (float x : sp.half_extents) if (!(x >= 0) || !std::isfinite(x)) throw OfflineError("invalid_params", "half_extents >= 0");
	if (sp.circle && !(sp.area_b[0] > 0)) throw OfflineError("invalid_params", "promień obszaru musi być > 0");
	if (!(sp.min_radius >= 0) || !std::isfinite(sp.min_radius) || (sp.circle && sp.min_radius >= sp.area_b[0])) throw OfflineError("invalid_params", "min_radius: 0 <= min_radius < promień");
	for (auto const& d : sp.avoid_discs) for (float f : d) if (!std::isfinite(f)) throw OfflineError("invalid_params", "avoid_discs musi być skończone");
	if (!sp.circle && (sp.area_b[0] <= sp.area_a[0] || sp.area_b[1] <= sp.area_a[1])) throw OfflineError("invalid_params", "prostokąt: max musi być > min");
	if (world_->world_mesh.vertices.empty()) throw OfflineError("no_geometry", "świat nie ma geometrii siatki");
	float top = -1e30f;
	for (auto const& v : world_->world_mesh.vertices) top = std::max(top, v.y);
	top += 10.0f;

	std::mt19937 rng(sp.seed);
	auto uni = [&](float lo, float hi) { return lo + (hi - lo) * (static_cast<float>(rng() % 1000001u) / 1000000.0f); };
	struct Placed { std::array<float, 3> pos; std::array<float, 9> rot; float slope; };
	std::vector<Placed> plan;
	std::vector<zenkit::AxisAlignedBoundingBox> boxes; // istniejące oraz planowane (kolizje)
	const bool test_boxes = sp.half_extents[0] > 0 || sp.half_extents[1] > 0 || sp.half_extents[2] > 0;
	if (test_boxes) {
		// Przedmioty (oCItem) nie kolidują fizycznie, ale nie wolno ich przykryć.
		visit([&](const VirtualObject& o, const VirtualObject*, int) {
			if (bbox_valid(o.bbox) && (vob_takes_space(o) || vob_type_of(o) == zenkit::VirtualObjectType::oCItem)) boxes.push_back(o.bbox);
		});
	}
	const float max_slope_cos = std::cos(sp.max_slope_deg * 3.14159265f / 180.0f);
	size_t attempts = 0, rejected_slope = 0, rejected_spacing = 0, rejected_collision = 0, no_ground = 0;
	const size_t max_attempts = sp.count * 40 + 100;
	while (plan.size() < sp.count && attempts < max_attempts) {
		++attempts;
		float x, z;
		if (sp.circle) {
			float ang = uni(0, 6.2831853f), r = std::sqrt(sp.min_radius * sp.min_radius + (sp.area_b[0] * sp.area_b[0] - sp.min_radius * sp.min_radius) * uni(0, 1));
			x = sp.area_a[0] + r * std::cos(ang);
			z = sp.area_a[1] + r * std::sin(ang);
		} else {
			x = uni(sp.area_a[0], sp.area_b[0]);
			z = uni(sp.area_a[1], sp.area_b[1]);
		}
		auto hit = raycast({x, top, z}, {0, -1, 0}, 1.0e7f, true);
		if (!hit["hit"].get<bool>()) { ++no_ground; continue; }
		std::array<float, 3> n {static_cast<float>(hit["normal"][0].get<double>()), static_cast<float>(hit["normal"][1].get<double>()),
		                        static_cast<float>(hit["normal"][2].get<double>())};
		float nl = std::sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
		if (nl < 1e-6f) { ++no_ground; continue; }
		for (auto& c : n) c /= nl;
		if (n[1] < 0) for (auto& c : n) c = -c; // powierzchnia oglądana od góry
		if (n[1] < max_slope_cos) { ++rejected_slope; continue; }
		float y = static_cast<float>(hit["point"][1].get<double>()) + sp.offset_y;
		bool spaced = true;
		for (auto const& p : plan) {
			float dx = p.pos[0] - x, dz = p.pos[2] - z;
			if (dx * dx + dz * dz < sp.min_spacing * sp.min_spacing) { spaced = false; break; }
		}
		for (auto const& d : sp.avoid_discs) {
			float dx = d[0] - x, dz = d[1] - z;
			if (dx * dx + dz * dz < d[2] * d[2]) { spaced = false; break; }
		}
		if (!spaced) { ++rejected_spacing; continue; }
		if (test_boxes) {
			zenkit::AxisAlignedBoundingBox cand;
			cand.min = zenkit::Vec3(x - sp.half_extents[0], y - sp.half_extents[1], z - sp.half_extents[2]);
			cand.max = zenkit::Vec3(x + sp.half_extents[0], y + sp.half_extents[1], z + sp.half_extents[2]);
			bool clash = false;
			for (auto const& b : boxes) if (aabb_overlap(b, cand, 0)) { clash = true; break; }
			if (clash) { ++rejected_collision; continue; }
			boxes.push_back(cand);
		}
		// Baza obrotu: oś Y (up) = normalna albo (0,1,0); oś "at" = kierunek obrotu wokół Y (losowy lub +Z) rzutowany na płaszczyznę.
		std::array<float, 3> up = sp.align_to_normal ? n : std::array<float, 3> {0, 1, 0};
		float yaw = sp.random_yaw ? uni(0, 6.2831853f) : 0.0f;
		if (sp.face_center && sp.circle) yaw = std::atan2(sp.area_a[0] - x, sp.area_a[1] - z);
		std::array<float, 3> at {std::sin(yaw), 0, std::cos(yaw)};
		float d = at[0] * up[0] + at[1] * up[1] + at[2] * up[2];
		for (int i = 0; i < 3; ++i) at[static_cast<size_t>(i)] -= d * up[static_cast<size_t>(i)];
		float al = std::sqrt(at[0] * at[0] + at[1] * at[1] + at[2] * at[2]);
		if (al < 1e-6f) at = {0, 0, 1}; else for (auto& c : at) c /= al;
		std::array<float, 3> right {up[1] * at[2] - up[2] * at[1], up[2] * at[0] - up[0] * at[2], up[0] * at[1] - up[1] * at[0]};
		// Macierz wierszami: kolumny to osie (right, up, at) — konwencja ZenGin (hipoteza, zgodna z odczytem rotation w ZenKit).
		std::array<float, 9> rot {right[0], up[0], at[0], right[1], up[1], at[1], right[2], up[2], at[2]};
		plan.push_back({{x, y, z}, rot, static_cast<float>(std::acos(std::min(1.0f, n[1])) * 180.0f / 3.14159265f)});
	}
	json items = json::array();
	for (auto const& p : plan) items.push_back({{"position", p.pos}, {"rotation", p.rot}, {"slope_deg", p.slope}});
	json stats {{"requested", sp.count}, {"placed", plan.size()}, {"attempts", attempts}, {"rejected_slope", rejected_slope},
	            {"rejected_spacing", rejected_spacing}, {"rejected_collision", rejected_collision}, {"no_ground", no_ground}};
	if (sp.dry_run) return json {{"dry_run", true}, {"stats", stats}, {"planned", items}};
	json ids = json::array();
	atomically([&]() {
		size_t i = 0;
		for (auto const& p : plan) {
			auto r = add_object(sp.type, sp.name_prefix + "_" + std::to_string(i++), p.pos, p.rot, sp.visual.empty() ? std::nullopt : std::optional<std::string>(sp.visual),
			                    sp.parent_id, sp.properties);
			ids.push_back(r["id"]);
		}
		return json::object();
	});
	return json {{"stats", stats}, {"ids", ids}};
}

json WorldSession::populate_region(const json& spec) {
	auto bad = [](const std::string& m, json d = json::object()) { return OfflineError("invalid_params", m, std::move(d)); };
	if (!spec.is_object()) throw bad("spec musi być obiektem");
	bool dry = spec.value("dry_run", false);
	if (!dry) require_edit("populate_region");
	if (!spec.contains("area") || !spec["area"].is_object()) throw bad("spec.area jest wymagane");
	if (!spec.contains("layers") || !spec["layers"].is_array() || spec["layers"].empty() || spec["layers"].size() > 20) throw bad("spec.layers: 1..20 warstw");
	auto const& area = spec["area"];
	auto num = [&](const json& j, const char* k, float def) -> float {
		if (!j.contains(k)) return def;
		if (!j[k].is_number()) throw bad(std::string(k) + " musi być liczbą");
		return j[k].get<float>();
	};
	auto pair2 = [&](const json& j, const char* k) -> std::array<float, 2> {
		if (!j.contains(k) || !j[k].is_array() || j[k].size() != 2 || !j[k][0].is_number() || !j[k][1].is_number()) throw bad(std::string("area.") + k + " musi być [x,z]");
		return {j[k][0].get<float>(), j[k][1].get<float>()};
	};
	std::array<float, 2> a {}, b {};
	bool circle = area.contains("center");
	float area_min_radius = num(area, "min_radius", 0);
	if (circle) { a = pair2(area, "center"); b = {num(area, "radius", 0), 0}; }
	else { a = pair2(area, "min"); b = pair2(area, "max"); }
	unsigned base_seed = static_cast<unsigned>(spec.value("seed", 1));
	struct Item { std::string type, visual, parent; json props; std::array<float, 3> pos; std::array<float, 9> rot; std::string name; };
	std::vector<Item> items;
	std::map<std::string, std::vector<std::array<float, 2>>> placed_by_layer;
	std::set<std::string> layer_names;
	json report = json::array();
	size_t total_requested = 0;
	size_t li = 0;
	for (auto const& L : spec["layers"]) {
		if (!L.is_object() || !L.contains("name") || !L["name"].is_string()) throw bad("każda warstwa wymaga pola name");
		std::string lname = L["name"].get<std::string>();
		if (lname.empty() || lname.size() > 60 || !layer_names.insert(lname).second) throw bad("nazwa warstwy: 1..60 znaków, unikalna", {{"layer", lname}});
		if (!L.contains("assets") || !L["assets"].is_array() || L["assets"].empty() || L["assets"].size() > 50) throw bad("warstwa wymaga assets (1..50)", {{"layer", lname}});
		int64_t count = L.contains("count") && L["count"].is_number_integer() ? L["count"].get<int64_t>() : 0;
		if (count < 1 || count > 20000) throw bad("warstwa: count 1..20000", {{"layer", lname}});
		total_requested += static_cast<size_t>(count);
		if (total_requested > 50000) throw bad("łącznie najwyżej 50000 obiektów");
		std::string type = L.value("type", std::string("zCVob"));
		float min_spacing = num(L, "min_spacing", 0);
		std::vector<std::array<float, 3>> discs;
		if (L.contains("avoid")) {
			if (!L["avoid"].is_array()) throw bad("avoid musi być tablicą {layer, distance}", {{"layer", lname}});
			for (auto const& av : L["avoid"]) {
				if (!av.is_object() || !av.contains("layer") || !av["layer"].is_string() || !av.contains("distance") || !av["distance"].is_number())
					throw bad("avoid: {layer, distance}", {{"layer", lname}});
				auto it = placed_by_layer.find(av["layer"].get<std::string>());
				if (it == placed_by_layer.end()) throw OfflineError("unknown_layer", "avoid wskazuje warstwę, która nie występuje wcześniej", {{"layer", lname}, {"avoid", av["layer"]}});
				float dist = av["distance"].get<float>();
				for (auto const& pt : it->second) discs.push_back({pt[0], pt[1], dist});
			}
		}
		// Podział liczby obiektów na zasoby wg wag (metoda największej reszty; deterministyczny).
		auto const& assets = L["assets"];
		std::vector<double> w;
		double wsum = 0;
		for (auto const& as : assets) {
			double wt = as.is_object() && as.contains("weight") && as["weight"].is_number() ? as["weight"].get<double>() : 1.0;
			if (!(wt > 0) || !std::isfinite(wt)) throw bad("waga zasobu musi być > 0", {{"layer", lname}});
			w.push_back(wt);
			wsum += wt;
		}
		std::vector<size_t> alloc(w.size(), 0);
		std::vector<std::pair<double, size_t>> rem;
		size_t given = 0;
		for (size_t i = 0; i < w.size(); ++i) {
			double exact = static_cast<double>(count) * w[i] / wsum;
			alloc[i] = static_cast<size_t>(std::floor(exact));
			given += alloc[i];
			rem.push_back({exact - std::floor(exact), i});
		}
		std::stable_sort(rem.begin(), rem.end(), [](auto const& x, auto const& y) { return x.first > y.first; });
		for (size_t k = 0; given < static_cast<size_t>(count); ++k, ++given) ++alloc[rem[k % rem.size()].second];
		json asset_report = json::array();
		size_t layer_placed = 0;
		for (size_t ai = 0; ai < assets.size(); ++ai) {
			auto const& as = assets[ai];
			if (!as.is_object()) throw bad("zasób musi być obiektem {visual, weight, properties}", {{"layer", lname}});
			if (alloc[ai] == 0) { asset_report.push_back({{"visual", as.value("visual", "")}, {"requested", 0}, {"placed", 0}}); continue; }
			ScatterParams sp;
			sp.type = type;
			sp.name_prefix = lname;
			sp.count = alloc[ai];
			sp.seed = base_seed * 7919u + static_cast<unsigned>(li) * 131u + static_cast<unsigned>(ai);
			sp.circle = circle;
			sp.area_a = a;
			sp.area_b = b;
			sp.min_radius = L.contains("min_radius") ? num(L, "min_radius", 0) : area_min_radius;
			sp.min_spacing = min_spacing;
			sp.max_slope_deg = num(L, "max_slope_deg", 35);
			sp.offset_y = num(L, "offset_y", 0);
			if (L.contains("half_extents")) {
				auto const& he = L["half_extents"];
				if (!he.is_array() || he.size() != 3) throw bad("half_extents musi być [x,y,z]", {{"layer", lname}});
				for (size_t k = 0; k < 3; ++k) sp.half_extents[k] = he[k].get<float>();
			}
			sp.align_to_normal = L.value("align_to_normal", false);
			sp.random_yaw = L.value("random_yaw", true);
			sp.face_center = L.value("face_center", false);
			sp.dry_run = true;
			sp.avoid_discs = discs;
			if (min_spacing > 0) for (auto const& pt : placed_by_layer[lname]) sp.avoid_discs.push_back({pt[0], pt[1], min_spacing});
			sp.properties = as.contains("properties") ? as["properties"] : (L.contains("properties") ? L["properties"] : json::object());
			auto plan = scatter_objects(sp);
			size_t n = 0;
			for (auto const& it : plan["planned"]) {
				Item item;
				item.type = type;
				item.visual = as.value("visual", std::string());
				item.parent = L.value("parent_id", std::string());
				item.props = sp.properties;
				for (size_t k = 0; k < 3; ++k) item.pos[k] = it["position"][k].get<float>();
				for (size_t k = 0; k < 9; ++k) item.rot[k] = it["rotation"][k].get<float>();
				item.name = lname + "_" + std::to_string(layer_placed + n);
				placed_by_layer[lname].push_back({item.pos[0], item.pos[2]});
				items.push_back(std::move(item));
				++n;
			}
			layer_placed += n;
			asset_report.push_back({{"visual", as.value("visual", "")}, {"requested", alloc[ai]}, {"placed", n}, {"stats", plan["stats"]}});
		}
		placed_by_layer[lname]; // warstwa istnieje także bez obiektów
		report.push_back({{"name", lname}, {"requested", count}, {"placed", layer_placed}, {"assets", asset_report}});
		++li;
	}
	json ids = json::array();
	if (!dry) {
		atomically([&]() {
			for (auto const& it : items) {
				auto r = add_object(it.type, it.name, it.pos, it.rot, it.visual.empty() ? std::nullopt : std::optional<std::string>(it.visual),
				                    it.parent.empty() ? std::nullopt : std::optional<std::string>(it.parent), it.props);
				ids.push_back(r["id"]);
			}
			return json::object();
		});
	}
	return json {{"dry_run", dry}, {"layers", report}, {"total_placed", items.size()}, {"total_requested", total_requested}, {"ids", ids},
	             {"note", "rotacja i wyrównanie do powierzchni to hipoteza (konwencja ZenGin); obiekty nie mają skali; kolizje z VObami liczone tylko gdy half_extents > 0"}};
}

json WorldSession::diagnose(bool check_ground, float waypoint_tolerance, size_t limit) const {
	json findings = json::array();
	size_t total = 0;
	auto add = [&](const char* severity, const char* code, const std::string& id, const std::string& message, json fix = nullptr) {
		++total;
		if (findings.size() < limit) findings.push_back({{"severity", severity}, {"code", code}, {"id", id}, {"message", message}, {"fix", fix}});
	};
	// 1) Niezmienniki (walidacja) — bez automatycznej naprawy.
	const json validation = validate();
	for (auto const& i : validation["issues"]) {
		json fix = nullptr;
		if (i.value("code", "") == "waynet_self_edge") {
			auto name = i["id"].get<std::string>().substr(3); // "wp:<nazwa>"
			fix = json {{"command", "disconnect_waypoints"}, {"params", {{"a", name}, {"b", name}}}, {"safe", false}};
		} else if (i.value("code", "") == "visual_class_mismatch") { // ta sama nazwa ustawiona od nowa dostaje właściwą klasę
			fix = json {{"command", "set_property"}, {"params", {{"id", i["id"]}, {"field", "visual"}, {"value", get_object(i["id"].get<std::string>())["visual"]}}}, {"safe", true}};
		}
		add(i["severity"].get<std::string>() == "error" ? "error" : "warning", i.value("code", "invariant").c_str(), i["id"].get<std::string>(), i["message"].get<std::string>(), fix);
	}
	// 2) Zduplikowane VOby (ten sam typ, nazwa, wizualizacja i pozycja), odwrócony bbox, światła o zerowym zasięgu.
	std::map<std::string, std::string> seen;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		auto id = id_of(&o);
		char pos[96];
		std::snprintf(pos, sizeof pos, "%.3f,%.3f,%.3f", o.position.x, o.position.y, o.position.z);
		std::string key = std::string(vob_type_name(vob_type_of(o))) + "|" + o.vob_name + "|" + (o.visual ? o.visual->name : "") + "|" + pos;
		if (!o.vob_name.empty()) {
			auto it = seen.find(key);
			if (it == seen.end()) seen[key] = id;
			else add("warning", "duplicate_vob", id, "obiekt identyczny z " + it->second + " (typ, nazwa, wizualizacja, pozycja)",
			         json {{"command", "remove_object"}, {"params", {{"id", id}, {"recursive", false}}}, {"safe", o.children.empty()}});
		}
		const auto& b = o.bbox;
		bool finite = std::isfinite(b.min.x) && std::isfinite(b.max.x) && std::isfinite(b.min.y) && std::isfinite(b.max.y) && std::isfinite(b.min.z) && std::isfinite(b.max.z);
		if (finite && (b.min.x > b.max.x || b.min.y > b.max.y || b.min.z > b.max.z)) {
			auto lo = zenkit::Vec3(std::min(b.min.x, b.max.x), std::min(b.min.y, b.max.y), std::min(b.min.z, b.max.z));
			auto hi = zenkit::Vec3(std::max(b.min.x, b.max.x), std::max(b.min.y, b.max.y), std::max(b.min.z, b.max.z));
			add("warning", "inverted_bbox", id, "bbox odwrócony (min > max)",
			    json {{"command", "set_property"}, {"params", {{"id", id}, {"field", "bbox"}, {"value", {{"min", {lo.x, lo.y, lo.z}}, {"max", {hi.x, hi.y, hi.z}}}}}}, {"safe", true}});
		}
		if (auto const* l = dynamic_cast<const zenkit::VLight*>(&o); l && l->range == 0.0f) {
			add("warning", "light_zero_range", id, "światło o zasięgu 0 nic nie oświetla",
			    json {{"command", "set_property"}, {"params", {{"id", id}, {"field", "range"}, {"value", 1000}}}, {"safe", false}});
		}
	});
	// 3) Brak podłoża pod obiektem (opcjonalnie: wymaga raycast dla każdego obiektu).
	if (check_ground && !world_->world_mesh.vertices.empty()) {
		visit([&](const VirtualObject& o, const VirtualObject*, int) {
			if (!o.show_visual && o.children.empty() && o.vob_name.empty()) return;
			auto hit = raycast({o.position.x, o.position.y + 50.0f, o.position.z}, {0, -1, 0}, 1.0e6f, true);
			if (!hit["hit"].get<bool>()) add("info", "no_ground", id_of(&o), "pod obiektem nie ma geometrii (obiekt poza światem lub w powietrzu)");
		});
	}
	// 4) WayNet: bliskie punkty (scalenie), punkty izolowane.
	if (world_->way_net) {
		const json close = find_close_waypoints(waypoint_tolerance, limit);
		for (auto const& p : close["pairs"]) {
			add("warning", "close_waypoints", "wp:" + p["a"].get<std::string>(), "waypointy " + p["a"].get<std::string>() + " i " + p["b"].get<std::string>() + " leżą bliżej niż tolerancja",
			    json {{"command", "merge_waypoints"}, {"params", {{"keep", p["a"]}, {"drop", p["b"]}}}, {"safe", false}});
		}
		std::map<const zenkit::WayPoint*, int> degree;
		for (auto const& e : world_->way_net->edges) {
			if (e.first) degree[e.first.get()]++;
			if (e.second) degree[e.second.get()]++;
		}
		for (auto const& p : world_->way_net->points) {
			if (p && degree[p.get()] == 0) add("info", "isolated_waypoint", "wp:" + p->name, "waypoint bez krawędzi");
		}
	}
	return json {{"total", total}, {"findings", findings}, {"truncated", total > findings.size()}};
}

json WorldSession::place_on_ground(const std::string& id, float offset_y, bool with_children, bool align_to_normal) {
	require_edit("place_on_ground");
	auto obj = shared_object(id);
	if (!std::isfinite(offset_y)) throw OfflineError("invalid_params", "offset_y musi być skończone");
	// Start nieco ponad obiektem, aby nie przebić się przez podłogę, gdy obiekt już leży na niej.
	auto hit = raycast({obj->position.x, obj->position.y + 50.0f, obj->position.z}, {0, -1, 0}, 1.0e6f, true);
	if (!hit["hit"].get<bool>()) throw OfflineError("no_ground", "pod obiektem nie ma geometrii", {{"id", id}});
	float y = static_cast<float>(hit["point"][1].get<double>()) + offset_y;
	if (align_to_normal && with_children) {
		throw OfflineError("invalid_params", "align_to_normal obraca tylko sam obiekt; nie łącz go z with_children", {{"id", id}});
	}
	return atomically([&]() -> json {
		auto res = move_object(id, {obj->position.x, y, obj->position.z}, false, with_children);
		res["ground"] = hit;
		if (align_to_normal) {
			// Oś góry obiektu na normalną podłoża najkrótszym obrotem: kierunek, w który obiekt patrzy, zostaje zachowany.
			double n[3] = {hit["normal"][0].get<double>(), hit["normal"][1].get<double>(), hit["normal"][2].get<double>()};
			const double length = std::sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
			if (!(length > 1e-9)) throw OfflineError("no_ground", "podłoże nie ma normalnej", {{"id", id}});
			const double sign = (n[1] < 0 ? -1.0 : 1.0) / length; // siatka bywa jednostronna: normalna podłoża ma patrzeć w górę
			for (auto& v : n) v *= sign;
			const auto up = obj->rotation.columns[1];
			const double u[3] = {up.x, up.y, up.z};
			std::array<float, 3> axis {static_cast<float>(u[1] * n[2] - u[2] * n[1]), static_cast<float>(u[2] * n[0] - u[0] * n[2]),
			                           static_cast<float>(u[0] * n[1] - u[1] * n[0])};
			const double sine = std::sqrt(double(axis[0]) * axis[0] + double(axis[1]) * axis[1] + double(axis[2]) * axis[2]);
			const double cosine = u[0] * n[0] + u[1] * n[1] + u[2] * n[2];
			const double degrees = std::atan2(sine, cosine) * 180.0 / 3.14159265358979323846;
			if (sine < 1e-6 && cosine < 0) axis = {1, 0, 0}; // dokładnie do góry nogami: dowolna oś pozioma
			if (degrees > 1e-3) rotate_object(id, axis, degrees);
			res["aligned_degrees"] = degrees;
		}
		return res;
	});
}

// ---------------------------------------------------------------------------
// Analiza i import WayNet
// ---------------------------------------------------------------------------

namespace {
const zenkit::WayNet& require_net(const zenkit::World& w) {
	if (!w.way_net) throw OfflineError("no_waynet", "świat nie ma WayNet");
	return *w.way_net;
}
} // namespace

json WorldSession::waynet_analysis(size_t limit) const { return analyze_waynet(require_net(*world_), limit); }
json WorldSession::resolve_spawn_points(const std::vector<std::string>& names) const {
	auto up = [](std::string s) {
		for (auto& c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
		return s;
	};
	std::map<std::string, json> found;
	std::set<std::string> wanted;
	for (auto const& n : names) wanted.insert(up(n));
	if (world_->way_net) {
		for (auto const& p : world_->way_net->points) {
			if (!p) continue;
			auto key = up(p->name);
			if (wanted.count(key) && !found.count(key)) {
				found[key] = {{"kind", "waypoint"}, {"position", {p->position.x, p->position.y, p->position.z}}, {"free_point", p->free_point}};
			}
		}
	}
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		auto key = up(o.vob_name);
		if (key.empty() || !wanted.count(key) || found.count(key)) return;
		auto j = vob_json(o, false);
		found[key] = {{"kind", "vob"}, {"id", j["id"]}, {"type", j["type"]}, {"position", j["position"]}};
	});
	json out = json::array();
	for (auto const& n : names) {
		auto key = up(n);
		json e = {{"point", n}, {"found", found.count(key) > 0}};
		if (found.count(key)) for (auto const& [k, v] : found[key].items()) e[k] = v;
		out.push_back(e);
	}
	return out;
}

json WorldSession::nearest_waypoints(const std::array<float, 3>& pos, size_t k, float max_distance) const {
	return zenbridge::offline::nearest_waypoints(require_net(*world_), pos, k, max_distance);
}
json WorldSession::waypoint_path(const std::string& from, const std::string& to) const {
	return zenbridge::offline::waypoint_path(require_net(*world_), from, to);
}
json WorldSession::waypoint_reachable(const std::string& from, size_t limit) const {
	return zenbridge::offline::waypoint_reachable(require_net(*world_), from, limit);
}
json WorldSession::waynet_export() const { return export_waynet(require_net(*world_)); }

json WorldSession::waynet_import(const json& data, bool skip_existing) {
	require_edit("waynet_import");
	if (!data.is_object() || !data.contains("nodes") || !data["nodes"].is_array() || !data.contains("edges") ||
	    !data["edges"].is_array()) {
		throw OfflineError("invalid_params", "data musi mieć format zenbridge-waynet-1 (nodes, edges)");
	}
	if (data.contains("format") && (!data["format"].is_string() || data["format"].get<std::string>() != "zenbridge-waynet-1")) {
		throw OfflineError("invalid_params", "nieobsługiwany format danych WayNet (oczekiwano zenbridge-waynet-1)", {{"format", data["format"]}});
	}
	return atomically([&]() {
		size_t added = 0, skipped = 0, edges = 0, edges_skipped = 0;
		for (auto const& n : data["nodes"]) {
			if (!n.is_object() || !n.contains("name") || !n["name"].is_string() || !n.contains("position") ||
			    !n["position"].is_array() || n["position"].size() != 3) {
				throw OfflineError("invalid_params", "węzeł wymaga name (tekst) i position [x,y,z]");
			}
			auto name = n["name"].get<std::string>();
			bool exists = false;
			if (world_->way_net) {
				for (auto const& p : world_->way_net->points) exists = exists || (p && p->name == name);
			}
			if (exists) {
				if (!skip_existing) throw OfflineError("waypoint_exists", "waypoint o tej nazwie już istnieje", {{"name", name}});
				++skipped;
				continue;
			}
			std::array<float, 3> pos, dir {0, 0, 1};
			for (size_t i = 0; i < 3; ++i) {
				if (!n["position"][i].is_number()) throw OfflineError("invalid_params", "position: wymagane liczby");
				pos[i] = n["position"][i].get<float>();
			}
			if (n.contains("direction") && n["direction"].is_array() && n["direction"].size() == 3) {
				for (size_t i = 0; i < 3; ++i) dir[i] = n["direction"][i].get<float>();
			}
			bool in_main = n.value("in_main_list", true);
			add_waypoint(name, pos, dir, in_main);
			++added;
		}
		for (auto const& e : data["edges"]) {
			if (!e.is_object() || !e.contains("a") || !e.contains("b") || !e["a"].is_string() || !e["b"].is_string()) {
				throw OfflineError("invalid_params", "krawędź wymaga a i b (nazwy)");
			}
			auto a = e["a"].get<std::string>(), b = e["b"].get<std::string>();
			auto pa = find_waypoint(a), pb = find_waypoint(b);
			if (find_edge(pa.get(), pb.get()) >= 0) {
				++edges_skipped;
				continue;
			}
			connect_waypoints(a, b);
			++edges;
		}
		return json {{"added_waypoints", added}, {"skipped_waypoints", skipped}, {"added_edges", edges}, {"skipped_edges", edges_skipped}};
	});
}

// ---------------------------------------------------------------------------
// Relacje, grupy i operacje między światami
// ---------------------------------------------------------------------------

namespace {
bool is_descendant_of(const std::unordered_map<const VirtualObject*, const VirtualObject*>& parent_of,
                      const VirtualObject* node, const VirtualObject* ancestor) {
	for (auto it = parent_of.find(node); it != parent_of.end(); it = parent_of.find(it->second)) {
		if (it->second == ancestor) return true;
	}
	return false;
}
} // namespace

json WorldSession::reparent_object(const std::string& id, const std::optional<std::string>& new_parent_id) {
	require_edit("reparent_object");
	auto obj = shared_object(id);
	std::shared_ptr<VirtualObject> parent;
	if (new_parent_id) {
		parent = shared_object(*new_parent_id);
		if (parent.get() == obj.get() || is_descendant_of(parent_of_, parent.get(), obj.get())) {
			throw OfflineError("invalid_params", "nie można przenieść obiektu pod samego siebie ani pod własnego potomka",
			                   {{"id", id}, {"parent", *new_parent_id}});
		}
	}
	const VirtualObject* old_parent = nullptr;
	if (auto it = parent_of_.find(obj.get()); it != parent_of_.end()) old_parent = it->second;
	std::string old_parent_id = old_parent ? id_of(old_parent) : std::string();
	auto old_slot = detach(obj);
	auto& list = parent ? parent->children : world_->world_vobs;
	list.push_back(obj);
	index_subtree(obj, parent.get());
	auto new_slot = slot_of(obj);
	push_op([this, obj, old_slot]() { detach(obj); attach(obj, old_slot); },
	        [this, obj, new_slot]() { detach(obj); attach(obj, new_slot); });
	record({"reparent_object", id, "parent", old_parent_id.empty() ? json(nullptr) : json(old_parent_id),
	        parent ? json(*new_parent_id) : json(nullptr)});
	return json {{"id", id}, {"old_parent", old_parent_id.empty() ? json(nullptr) : json(old_parent_id)},
	             {"new_parent", parent ? json(*new_parent_id) : json(nullptr)}};
}

json WorldSession::dependency_graph(const std::optional<std::string>& root, const std::string& direction, size_t max_depth, size_t limit) const {
	if (direction != "both" && direction != "down" && direction != "up") {
		throw OfflineError("invalid_params", "direction musi być: both, down albo up", {{"direction", direction}});
	}
	struct Edge { std::string from, to, property; bool ambiguous; };
	std::map<std::string, std::vector<std::string>> by_name; // nazwa -> identyfikatory
	std::map<std::string, std::string> klass;
	std::map<std::string, std::string> names;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		auto id = id_of(&o);
		klass[id] = vob_type_name(vob_type_of(o));
		names[id] = o.vob_name;
		if (!o.vob_name.empty()) by_name[o.vob_name].push_back(id);
	});
	auto is_link = [](const ClassProperty& cp) {
		return cp.name.find("target") != std::string::npos || cp.name == "slaves";
	};
	std::vector<Edge> edges;
	json dangling = json::array();
	json script_refs = json::array();
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		auto from = id_of(&o);
		for (auto const* cp : class_properties_for(o)) {
			if (!is_link(*cp)) continue;
			auto v = cp->get(o);
			std::vector<std::string> values;
			if (v.is_string()) values.push_back(v.get<std::string>());
			else if (v.is_array()) for (auto const& x : v) if (x.is_string()) values.push_back(x.get<std::string>());
			for (auto const& name : values) {
				if (name.empty()) continue;
				auto it = by_name.find(name);
				if (it == by_name.end()) {
					dangling.push_back({{"from", from}, {"property", cp->name}, {"target_name", name}});
					continue;
				}
				for (auto const& to : it->second) {
					if (to != from) edges.push_back({from, to, cp->name, it->second.size() > 1});
				}
			}
		}
	});
	for (auto const& r : script_references()) script_refs.push_back(r);
	// Zakres: cały świat albo przecięcie z osiągalnymi od korzenia.
	std::set<std::string> keep;
	if (root) {
		(void)object(*root);
		std::set<std::string> seen {*root};
		std::vector<std::pair<std::string, size_t>> queue {{*root, 0}};
		for (size_t qi = 0; qi < queue.size(); ++qi) {
			auto [cur, depth] = queue[qi];
			if (depth >= max_depth) continue;
			for (auto const& e : edges) {
				if (direction != "up" && e.from == cur && seen.insert(e.to).second) queue.push_back({e.to, depth + 1});
				if (direction != "down" && e.to == cur && seen.insert(e.from).second) queue.push_back({e.from, depth + 1});
			}
		}
		keep = std::move(seen);
	}
	json out_edges = json::array();
	std::set<std::string> node_ids;
	std::map<std::string, std::vector<std::string>> adj;
	bool truncated = false;
	for (auto const& e : edges) {
		if (root && (!keep.count(e.from) || !keep.count(e.to))) continue;
		adj[e.from].push_back(e.to);
		if (out_edges.size() >= limit) { truncated = true; continue; }
		out_edges.push_back({{"from", e.from}, {"to", e.to}, {"property", e.property}, {"ambiguous_name", e.ambiguous}});
		node_ids.insert(e.from);
		node_ids.insert(e.to);
	}
	json nodes = json::array();
	for (auto const& id : node_ids) nodes.push_back({{"id", id}, {"name", names[id]}, {"class", klass[id]}});
	// Cykle (DFS po krawędziach; zgłaszamy najwyżej kilka): pętla wyzwalaczy może zapętlić grę w czasie rzeczywistym (hipoteza).
	json cycles = json::array();
	std::map<std::string, int> color;
	std::vector<std::string> stack;
	std::function<void(const std::string&)> dfs = [&](const std::string& n) {
		color[n] = 1;
		stack.push_back(n);
		for (auto const& m : adj[n]) {
			if (cycles.size() >= 20) break;
			if (color[m] == 1) {
				json c = json::array();
				bool on = false;
				for (auto const& x : stack) { if (x == m) on = true; if (on) c.push_back(x); }
				cycles.push_back(c);
			} else if (color[m] == 0) dfs(m);
		}
		stack.pop_back();
		color[n] = 2;
	};
	for (auto const& [n, _] : adj) if (color[n] == 0 && cycles.size() < 20) dfs(n);
	json scripts_out = json::array();
	for (auto const& r : script_refs) if (!root || keep.count(r["id"].get<std::string>())) scripts_out.push_back(r);
	return json {{"root", root ? json(*root) : json(nullptr)}, {"direction", direction}, {"nodes", nodes}, {"edges", out_edges},
	             {"edge_count", out_edges.size()}, {"truncated", truncated}, {"cycles", cycles},
	             {"dangling_targets", dangling}, {"script_references", scripts_out},
	             {"note", "krawędzie z tekstowych pól typu target/slaves równych nazwie obiektu (hipoteza: tak ZenGin łączy wyzwalacze); "
	                      "cel o nazwie spoza świata (np. NPC, waypoint, funkcja skryptu) trafia do dangling_targets i nie jest błędem sam w sobie; "
	                      "wyzwalanie przez skrypty, dotyk gracza czy kamery sekwencji fabularnych nie jest widoczne w analizie offline"}};
}

namespace {
// ZB-04: tylko te właściwości tekstowe wskazują VOba. Identyczny tekst w innych polach (np. sound_name, instance)
// nazywa zasób albo skrypt i nie jest odwołaniem do obiektu, więc nie wolno go przepisywać przy zmianie nazwy.
const std::set<std::string>& vob_reference_properties() {
	static const std::set<std::string> refs = {
	    "VMessageFilter.target",       "VCodeMaster.target",         "VCodeMaster.failure_target", "VTrigger.target",
	    "VTrigger.vob_target",         "VTriggerChangeLevel.start_vob", "VTriggerWorldStart.target", "VTriggerUntouch.target",
	    "VMoverController.target",     "VCutsceneCamera.auto_focus_vob"};
	return refs;
}
} // namespace

json WorldSession::find_references(const std::string& id) const {
	const auto& target = object(id);
	json refs = json::array();
	json texts = json::array();
	if (target.vob_name.empty()) {
		return json {{"id", id}, {"name", ""}, {"references", refs}, {"text_matches", texts}, {"note", "obiekt bez nazwy nie ma odwołań"}};
	}
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (&o == &target) return;
		for (auto const* p : class_properties_for(o)) {
			if (p->kind != PropKind::String) continue;
			auto v = p->get(o);
			if (!v.is_string() || v.get<std::string>() != target.vob_name) continue;
			json hit {{"id", id_of(&o)}, {"name", o.vob_name}, {"property", p->name}, {"class", p->owner_class}};
			if (vob_reference_properties().count(p->owner_class + "." + p->name)) {
				hit["relation"] = "vob_reference";
				refs.push_back(hit);
			} else {
				hit["relation"] = "text";
				texts.push_back(hit);
			}
		}
	});
	return json {{"id", id}, {"name", target.vob_name}, {"references", refs}, {"count", refs.size()}, {"text_matches", texts},
	             {"note", "references: właściwości wskazujące VOba (znana lista). text_matches: ten sam tekst bez relacji VOba; zmiana nazwy ich nie rusza"}};
}

json WorldSession::rename_object(const std::string& id, const std::string& new_name, bool update_references) {
	require_edit("rename_object");
	auto obj = shared_object(id);
	std::string old_name = obj->vob_name;
	return atomically([&]() {
		json updated = json::array();
		json unchanged = json::array();
		if (update_references && !old_name.empty()) {
			size_t same = 0;
			visit([&](const VirtualObject& o, const VirtualObject*, int) { same += o.vob_name == old_name ? 1 : 0; });
			if (same > 1) {
				throw OfflineError("ambiguous_name", "nazwa nie jest unikalna, więc odwołań nie da się jednoznacznie zaktualizować",
				                   {{"name", old_name}, {"objects_with_name", same}});
			}
			auto found = find_references(id);
			for (auto const& r : found["references"]) {
				set_property(r["id"].get<std::string>(), r["property"].get<std::string>(), json(new_name));
				updated.push_back(r);
			}
			unchanged = found["text_matches"];
		}
		set_property(id, "name", json(new_name));
		return json {{"id", id}, {"old_name", old_name}, {"new_name", new_name}, {"updated_references", updated},
		             {"unchanged_text_matches", unchanged}};
	});
}

json WorldSession::group_objects(const json& targets, const std::string& name) {
	require_edit("group_objects");
	checked_name(json(name), "name");
	if (name.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
	auto ids = resolve_targets(targets);
	if (ids.empty()) throw OfflineError("invalid_params", "brak obiektów do zgrupowania");
	return atomically([&]() {
		double cx = 0, cy = 0, cz = 0;
		for (auto const& id : ids) {
			auto const& o = object(id);
			cx += o.position.x;
			cy += o.position.y;
			cz += o.position.z;
		}
		auto n = static_cast<double>(ids.size());
		auto added = add_object("zCVob", name, {static_cast<float>(cx / n), static_cast<float>(cy / n), static_cast<float>(cz / n)},
		                        std::nullopt, std::nullopt, std::nullopt);
		auto gid = added["id"].get<std::string>();
		for (auto const& id : ids) reparent_object(id, gid);
		return json {{"group_id", gid}, {"members", ids}};
	});
}

json WorldSession::rotate_group(const json& targets, const std::array<float, 3>& pivot, const std::array<float, 3>& axis,
                                double degrees) {
	require_edit("rotate_group");
	if (!std::isfinite(degrees) || std::fabs(degrees) > 360000.0) throw OfflineError("invalid_params", "degrees: wartość poza zakresem");
	require_finite(to_vec3(pivot), "pivot");
	double len = std::sqrt(double(axis[0]) * axis[0] + double(axis[1]) * axis[1] + double(axis[2]) * axis[2]);
	if (!(len > 1e-9)) throw OfflineError("invalid_params", "oś obrotu nie może być zerowa");
	double x = axis[0] / len, y = axis[1] / len, z = axis[2] / len;
	double rad = degrees * 3.14159265358979323846 / 180.0;
	double c = std::cos(rad), sn = std::sin(rad), t = 1.0 - c;
	double ra[3][3] = {{t * x * x + c, t * x * y - sn * z, t * x * z + sn * y},
	                   {t * x * y + sn * z, t * y * y + c, t * y * z - sn * x},
	                   {t * x * z - sn * y, t * y * z + sn * x, t * z * z + c}};
	auto ids = resolve_targets(targets);
	return atomically([&]() {
		std::set<const VirtualObject*> in_set;
		for (auto const& id : ids) in_set.insert(&object(id));
		size_t count = 0;
		std::function<void(const std::shared_ptr<VirtualObject>&)> apply = [&](const std::shared_ptr<VirtualObject>& o) {
			auto before = capture_fields(*o);
			double p[3] = {o->position.x - double(pivot[0]), o->position.y - double(pivot[1]), o->position.z - double(pivot[2])};
			double q[3] = {};
			for (int i = 0; i < 3; ++i) q[i] = ra[i][0] * p[0] + ra[i][1] * p[1] + ra[i][2] * p[2];
			zenkit::Vec3 np(static_cast<float>(q[0] + pivot[0]), static_cast<float>(q[1] + pivot[1]), static_cast<float>(q[2] + pivot[2]));
			require_finite(np, "rotate_group position");
			zenkit::Mat3 next {};
			for (int i = 0; i < 3; ++i) {
				for (int j = 0; j < 3; ++j) {
					double acc = 0;
					for (int k = 0; k < 3; ++k) acc += ra[i][k] * double(o->rotation.columns[j][static_cast<unsigned>(k)]);
					next.columns[j][static_cast<unsigned>(i)] = static_cast<float>(acc);
				}
			}
			validate_rotation_edit(next, o->rotation, rotation_baseline_[o.get()]);
			json b = json {{"position", vec_json(o->position)}, {"rotation", rotation_json(o->rotation)}};
			o->position = np;
			o->rotation = next;
			retarget_mover_keyframes(*o, before.position, before.rotation);
			push_field_op(o, before);
			record({"rotate_group", id_of(o.get()), "transform", b, json {{"position", vec_json(np)}, {"rotation", rotation_json(next)}}});
			++count;
			for (auto const& ch : o->children) {
				if (ch) apply(ch);
			}
		};
		for (auto const& id : ids) {
			auto o = shared_object(id);
			bool covered = false;
			for (auto const* other : in_set) covered = covered || (other != o.get() && is_descendant_of(parent_of_, o.get(), other));
			if (!covered) apply(o); // potomek zaznaczonego rodzica jest obracany razem z nim
		}
		return json {{"objects_transformed", count}, {"pivot", vec_json(to_vec3(pivot))}, {"degrees", degrees}};
	});
}

json WorldSession::replace_in_property(const json& targets, const std::string& field, const std::string& find_utf8,
                                       const std::string& replacement_utf8, bool dry_run) {
	const auto find = text_in_engine_bytes(json(find_utf8)).get<std::string>(), replacement = text_in_engine_bytes(json(replacement_utf8)).get<std::string>();
	if (find.empty()) throw OfflineError("invalid_params", "find nie może być puste");
	auto ids = resolve_targets(targets);
	json planned = json::array();
	bool known = ids.empty();
	for (auto const& id : ids) {
		auto const& o = object(id);
		json cur;
		if (field == "name") {
			cur = o.vob_name;
		} else if (const auto* p = find_class_property(o, field); p && p->kind == PropKind::String) {
			cur = p->get(o);
		} else {
			continue;
		}
		known = true;
		auto text = cur.get<std::string>();
		auto pos = text.find(find);
		if (pos == std::string::npos) continue;
		std::string out;
		size_t last = 0;
		while (pos != std::string::npos) {
			out += text.substr(last, pos - last) + replacement;
			last = pos + find.size();
			pos = text.find(find, last);
		}
		out += text.substr(last);
		planned.push_back({{"id", id}, {"before", text}, {"after", out}});
	}
	// Żaden cel nie ma takiego pola tekstowego: to pomyłka w nazwie, a nie „nic do zamiany”.
	if (!known) throw OfflineError("unknown_field", "żaden z wybranych obiektów nie ma takiego pola tekstowego", {{"field", field}, {"objects", ids.size()}});
	if (dry_run) return json {{"dry_run", true}, {"would_change", planned.size()}, {"changes", planned}};
	require_edit("replace_in_property");
	return atomically([&]() {
		for (auto const& ch : planned) set_property(ch["id"].get<std::string>(), field, json(ch["after"]));
		return json {{"dry_run", false}, {"changed", planned.size()}, {"changes", planned}};
	});
}

json WorldSession::copy_objects_from(const WorldSession& source, const std::vector<std::string>& ids,
                                     const std::optional<std::string>& parent_id, const std::array<float, 3>& offset) {
	require_edit("copy_objects_from");
	source.require_source_integrity("kopiowanie z innego świata");
	if (&source == this) throw OfflineError("invalid_params", "źródło i cel to ta sama sesja; użyj duplicate_object");
	zenkit::Vec3 off = to_vec3(offset);
	require_finite(off, "offset");
	std::shared_ptr<VirtualObject> parent;
	if (parent_id) parent = shared_object(*parent_id);
	std::vector<std::shared_ptr<VirtualObject>> copies;
	for (auto const& id : ids) {
		auto src = source.shared_object(id);
		copies.push_back(const_cast<WorldSession*>(this)->deep_clone(*src));
	}
	return atomically([&]() {
		json out = json::array();
		for (auto const& root : copies) {
			std::function<void(const std::shared_ptr<VirtualObject>&)> prep = [&](const std::shared_ptr<VirtualObject>& o) {
				o->position = zenkit::Vec3(o->position.x + off.x, o->position.y + off.y, o->position.z + off.z);
				shift_mover_keyframes(*o, off.x, off.y, off.z);
				require_finite(o->position, "copy position");
				retained_.push_back(o);
				id_of_[o.get()] = allocate_id();
				for (auto const& ch : o->children) {
					if (ch) prep(ch);
				}
			};
			prep(root);
			(parent ? parent->children : world_->world_vobs).push_back(root);
			index_subtree(root, parent.get());
			auto slot = slot_of(root);
			push_op([this, root]() { detach(root); }, [this, root, slot]() { attach(root, slot); });
			out.push_back(id_of(root.get()));
			record({"copy_objects_from", id_of(root.get()), "", nullptr, vob_json(*root, false)});
		}
		return json {{"new_ids", out}, {"source_session", source.id()}};
	});
}

} // namespace zenbridge::offline
