// ZenBridge offline – niezależna kontrola, czy plik źródłowy ZEN został odczytany bez strat (audyt A-02).
#include "offline/source_audit.hh"

#include "offline/errors.hh"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <string_view>
#include <tuple>

namespace zenbridge::offline {
namespace {

using json = nlohmann::json;
constexpr std::size_t npos = static_cast<std::size_t>(-1);

[[noreturn]] void malformed(const std::string& why) {
	throw OfflineError("source_audit_failed", "nie udało się niezależnie odczytać archiwum ZEN: " + why, {{"detail", why}});
}

enum class Format { Ascii, Binsafe, Binary };

struct Token {
	enum class Kind : std::uint8_t { Open, Close, Entry };
	Kind kind = Kind::Entry;
	std::string_view name; // Open: nazwa obiektu, Entry: klucz
	std::string_view type; // Open: klasa, Entry: typ
	std::string_view value;
	std::uint32_t version = 0;
	std::uint32_t index = 0;
};

struct Archive {
	Format format = Format::Binsafe;
	std::vector<Token> tokens;
};

std::uint32_t u32(std::string_view b, std::size_t p) {
	if (p + 4 > b.size()) malformed("odczyt poza końcem pliku");
	std::uint32_t v = 0;
	for (int i = 3; i >= 0; --i) v = (v << 8) | static_cast<std::uint8_t>(b[p + static_cast<std::size_t>(i)]);
	return v;
}

std::uint16_t u16(std::string_view b, std::size_t p) {
	if (p + 2 > b.size()) malformed("odczyt poza końcem pliku");
	return static_cast<std::uint16_t>(static_cast<std::uint8_t>(b[p]) | (static_cast<std::uint8_t>(b[p + 1]) << 8));
}

std::string_view next_line(std::string_view b, std::size_t& pos) {
	const auto nl = b.find('\n', pos);
	if (nl == std::string_view::npos) malformed("nieoczekiwany koniec pliku");
	auto line = b.substr(pos, nl - pos);
	pos = nl + 1;
	while (!line.empty() && (line.front() == ' ' || line.front() == '\t')) line.remove_prefix(1);
	if (!line.empty() && line.back() == '\r') line.remove_suffix(1);
	return line;
}

// "[nazwa klasa wersja indeks]"
bool parse_marker(std::string_view s, Token& t) {
	if (s.size() < 3 || s.front() != '[' || s.back() != ']') return false;
	s = s.substr(1, s.size() - 2);
	std::string_view f[4];
	std::size_t n = 0, p = 0;
	while (p < s.size()) {
		while (p < s.size() && s[p] == ' ') ++p;
		if (p >= s.size()) break;
		auto e = s.find(' ', p);
		if (e == std::string_view::npos) e = s.size();
		if (n == 4) return false;
		f[n++] = s.substr(p, e - p);
		p = e;
	}
	if (n != 4) return false;
	auto number = [](std::string_view v, std::uint32_t& out) {
		if (v.empty() || v.size() > 10) return false;
		std::uint64_t x = 0;
		for (char c : v) {
			if (c < '0' || c > '9') return false;
			x = x * 10 + static_cast<std::uint64_t>(c - '0');
		}
		out = static_cast<std::uint32_t>(x);
		return x <= 0xFFFFFFFFull;
	};
	t.kind = Token::Kind::Open;
	t.name = f[0];
	t.type = f[1];
	return number(f[2], t.version) && number(f[3], t.index);
}

constexpr std::string_view kTypeNames[] = {"", "string", "int", "float", "byte", "word", "bool", "vec3", "color", "raw"};

std::string_view type_name(std::uint8_t t) {
	if (t >= 1 && t <= 9) return kTypeNames[t];
	if (t == 0x10) return "rawFloat";
	if (t == 0x11) return "enum";
	malformed("nieznany typ wartości " + std::to_string(t));
}

std::size_t payload_size(std::string_view b, std::size_t p, std::uint8_t type) {
	switch (type) {
	case 0x01: case 0x09: case 0x10: return 2 + static_cast<std::size_t>(u16(b, p));
	case 0x04: return 1;
	case 0x05: return 2;
	case 0x07: return 12;
	default: return 4;
	}
}

Archive parse(std::string_view b) {
	Archive a;
	std::size_t pos = 0;
	if (next_line(b, pos) != "ZenGin Archive") malformed("brak nagłówka ZenGin Archive");
	(void) next_line(b, pos);
	(void) next_line(b, pos);
	const auto format = next_line(b, pos);
	if (format == "ASCII") a.format = Format::Ascii;
	else if (format == "BIN_SAFE") a.format = Format::Binsafe;
	else if (format == "BINARY") { a.format = Format::Binary; return a; }
	else malformed("nieznany format archiwum");
	while (next_line(b, pos) != "END") {}

	if (a.format == Format::Ascii) {
		while (next_line(b, pos) != "END") {}
		while (pos < b.size()) {
			if (b.find('\n', pos) == std::string_view::npos) {
				for (auto p = pos; p < b.size(); ++p) {
					if (b[p] != ' ' && b[p] != '\t' && b[p] != '\r' && b[p] != '\0') malformed("plik kończy się w środku wiersza");
				}
				break;
			}
			const auto line = next_line(b, pos);
			if (line.empty()) continue;
			Token t;
			if (line == "[]") {
				t.kind = Token::Kind::Close;
			} else if (parse_marker(line, t)) {
				if (t.name == "MeshAndBsp") {
					const auto size = static_cast<std::size_t>(u32(b, pos + 4));
					if (pos + 8 + size > b.size()) malformed("blok MeshAndBsp poza plikiem");
					pos += 8 + size;
				}
			} else {
				const auto eq = line.find('=');
				const auto colon = eq == std::string_view::npos ? eq : line.find(':', eq);
				if (colon == std::string_view::npos) malformed("wiersz nie jest wpisem ani znacznikiem: " + std::string(line.substr(0, 60)));
				t.name = line.substr(0, eq);
				t.type = line.substr(eq + 1, colon - eq - 1);
				t.value = line.substr(colon + 1);
			}
			a.tokens.push_back(t);
		}
		return a;
	}

	const std::size_t start = pos + 12;
	const std::size_t table = u32(b, pos + 8);
	if (table < start || table > b.size()) malformed("tabela kluczy poza plikiem");
	std::vector<std::string_view> keys;
	{
		std::size_t p = table;
		const auto count = u32(b, p);
		p += 4;
		if (count > b.size() / 8) malformed("liczba kluczy");
		keys.resize(count);
		for (std::uint32_t i = 0; i < count; ++i) {
			const auto len = u16(b, p);
			const auto id = u16(b, p + 2);
			p += 8;
			if (id >= count || p + len > b.size()) malformed("uszkodzona tabela kluczy");
			if (keys[id].data() != nullptr) malformed("numer nazwy pola powtarza się w tabeli kluczy");
			keys[id] = b.substr(p, len);
			p += len;
		}
	}
	std::size_t p = start;
	while (p < table) {
		Token t;
		const auto tag = static_cast<std::uint8_t>(b[p]);
		if (tag == 0x12) {
			const auto key = u32(b, p + 1);
			if (key >= keys.size() || p + 6 > table) malformed("wpis poza tabelą kluczy");
			const auto type = static_cast<std::uint8_t>(b[p + 5]);
			t.name = keys[key];
			t.type = type_name(type);
			const auto size = payload_size(b, p + 6, type);
			if (p + 6 + size > table) malformed("wartość poza strumieniem");
			t.value = b.substr(p + 6, size);
			p += 6 + size;
		} else if (tag == 0x01) {
			const auto len = u16(b, p + 1);
			if (p + 3 + len > table) malformed("znacznik poza strumieniem");
			const auto s = b.substr(p + 3, len);
			p += 3 + len;
			if (s == "[]") t.kind = Token::Kind::Close;
			else if (!parse_marker(s, t)) malformed("ciąg w strumieniu nie jest znacznikiem");
			if (t.kind == Token::Kind::Open && t.name == "MeshAndBsp") {
				const auto size = static_cast<std::size_t>(u32(b, p + 4));
				if (p + 8 + size > table) malformed("blok MeshAndBsp poza strumieniem");
				p += 8 + size;
			}
		} else {
			malformed("nieoczekiwany bajt w strumieniu");
		}
		a.tokens.push_back(t);
	}
	return a;
}

// BINARY: ZenKit uznaje koniec pliku za koniec obiektu, więc ucięty plik czyta bez komunikatu. Obiekt główny podaje swój rozmiar.
json audit_binary(std::string_view b) {
	std::size_t pos = 0;
	while (next_line(b, pos) != "END") {}
	while (next_line(b, pos) != "END") {}
	if (pos < b.size() && b[pos] == '\n') ++pos;
	json losses = json::array();
	const auto available = b.size() - pos;
	const auto size = static_cast<std::size_t>(u32(b, pos));
	if (size != available) {
		losses.push_back({{"kind", size > available ? "truncated_file" : "trailing_data"}, {"class", "oCWorld"}, {"field", ""}, {"count", 1},
		                  {"example", {{"object", ""}, {"source", std::to_string(size)}, {"written", std::to_string(available)}}}});
	}
	return {{"format", "binary"}, {"method", "object_sizes"}, {"ok", losses.empty()}, {"differences", losses.size()}, {"losses", losses}};
}

bool is_child_counter(std::string_view key) {
	return key.size() > 6 && key.substr(0, 6) == "childs" && key.find_first_not_of("0123456789", 6) == std::string_view::npos;
}

struct Object {
	std::string_view name;
	std::string_view cls;
	std::uint32_t version = 0;
	std::size_t depth = 0;
	std::size_t target = npos; // referencja: numer kolejny wskazanego obiektu
	std::int64_t children = -1; // VobTree i VOby: liczba zachowanych dzieci
	std::vector<const Token*> entries;
};

// Lista obiektów w kolejności pliku, bez jednostek nieznanych klas i bez sekcji MeshAndBsp. `counters`: czy zostawić wpisy childsN.
// `units`: postać kanoniczna każdej pominiętej jednostki i każdego odwołania do niej.
std::vector<Object> objects_of(const Archive& a, const std::set<std::string>& unknown, std::size_t& skipped, bool counters, std::vector<std::string>* units = nullptr,
                               std::vector<std::pair<std::size_t, std::size_t>>* unit_ranges = nullptr) {
	const auto& t = a.tokens;
	std::vector<std::size_t> close(t.size(), npos), stack;
	for (std::size_t i = 0; i < t.size(); ++i) {
		if (t[i].kind == Token::Kind::Open) stack.push_back(i);
		else if (t[i].kind == Token::Kind::Close) {
			if (stack.empty()) malformed("zamknięcie bez otwarcia");
			close[stack.back()] = i;
			stack.pop_back();
		}
	}
	if (!stack.empty()) malformed("obiekt bez zamknięcia");

	std::vector<bool> drop(t.size(), false);
	auto drop_range = [&](std::size_t first, std::size_t last) {
		for (std::size_t i = first; i <= last; ++i) drop[i] = true;
	};
	auto is_unknown = [&](const Token& x) { return !unknown.empty() && x.type != "%" && x.type != "\xA7" && unknown.count(std::string(x.type)) > 0; };
	auto count_of = [&](const Token& x) -> std::int64_t {
		if (a.format == Format::Ascii) return std::strtoll(std::string(x.value).c_str(), nullptr, 10);
		return x.value.size() == 4 ? static_cast<std::int32_t>(u32(x.value, 0)) : -1;
	};
	std::vector<std::pair<std::size_t, std::size_t>> ranges; // jednostki: pierwszy i ostatni token
	std::map<std::size_t, std::int64_t> kept;                // token obiektu -> liczba zachowanych dzieci
	// Węzeł VobTree: obiekt, wpis childsN z liczbą dzieci, dzieci. ZenKit pomija nieznany obiekt razem z dziećmi.
	std::function<std::size_t(std::size_t, bool)> walk = [&](std::size_t j, bool inside) -> std::size_t {
		if (j >= t.size() || t[j].kind != Token::Kind::Open) malformed("węzeł VobTree nie zaczyna się obiektem");
		const bool top = !inside && is_unknown(t[j]);
		auto k = close[j] + 1;
		if (k >= t.size() || t[k].kind != Token::Kind::Entry || !is_child_counter(t[k].name)) malformed("brak licznika dzieci po obiekcie VobTree");
		const auto n = count_of(t[k]);
		if (n < 0 || n > static_cast<std::int64_t>(t.size())) malformed("niepoprawna liczba dzieci");
		++k;
		std::int64_t known = 0;
		for (std::int64_t c = 0; c < n; ++c) {
			if (k < t.size() && !is_unknown(t[k])) ++known;
			k = walk(k, inside || top);
		}
		kept[j] = known;
		if (top) { drop_range(j, k - 1); ranges.emplace_back(j, k - 1); ++skipped; }
		return k;
	};
	for (std::size_t i = 0; i < t.size(); ++i) {
		if (t[i].kind != Token::Kind::Open) continue;
		if (t[i].name == "MeshAndBsp") drop_range(i, close[i]);
		if (t[i].name != "VobTree" || t[i].type != "%") continue;
		auto k = i + 1;
		if (k >= close[i] || t[k].kind != Token::Kind::Entry || !is_child_counter(t[k].name)) malformed("VobTree bez licznika");
		const auto n = count_of(t[k]);
		if (n < 0 || n > static_cast<std::int64_t>(t.size())) malformed("niepoprawna liczba korzeni");
		++k;
		std::int64_t known = 0;
		for (std::int64_t c = 0; c < n; ++c) {
			if (k < t.size() && !is_unknown(t[k])) ++known;
			k = walk(k, false);
		}
		kept[i] = known;
		if (k != close[i]) malformed("VobTree zawiera dane za ostatnim korzeniem");
	}
	std::set<std::uint32_t> dropped;
	for (std::size_t i = 0; i < t.size(); ++i) {
		if (!drop[i] && t[i].kind == Token::Kind::Open && is_unknown(t[i])) { drop_range(i, close[i]); ranges.emplace_back(i, close[i]); ++skipped; }
		if (drop[i] && t[i].kind == Token::Kind::Open && t[i].type != "%" && t[i].type != "\xA7" && t[i].name != "MeshAndBsp") dropped.insert(t[i].index);
	}
	for (std::size_t i = 0; i < t.size(); ++i) { // referencje do pominiętych obiektów pomija też ZenKit, razem z wpisem przed nimi
		if (drop[i] || t[i].kind != Token::Kind::Open || t[i].type != "\xA7" || !dropped.count(t[i].index)) continue;
		ranges.emplace_back(i > 0 && !drop[i - 1] && t[i - 1].kind == Token::Kind::Entry ? i - 1 : i, close[i]);
		drop_range(i > 0 && !drop[i - 1] && t[i - 1].kind == Token::Kind::Entry ? i - 1 : i, close[i]);
	}

	if (unit_ranges) *unit_ranges = ranges;
	if (units) {
		std::map<std::uint32_t, std::string> identity; // numer obiektu -> klasa i nazwa: numery zmienia każdy zapis
		for (std::size_t i = 0; i < t.size(); ++i) {
			if (t[i].kind != Token::Kind::Open || t[i].type == "%" || t[i].type == "\xA7") continue;
			std::string name;
			for (std::size_t e = i + 1; e < close[i] && t[e].kind == Token::Kind::Entry; ++e) {
				if (t[e].name == "vobName" || t[e].name == "wpName" || t[e].name == "name") { name = std::string(t[e].value); break; }
			}
			identity[t[i].index] = std::string(t[i].type) + '\x1f' + name;
		}
		auto put = [](std::string& s, std::string_view v) { s += std::to_string(v.size()); s += ':'; s += v; };
		for (auto const& [first, last] : ranges) {
			std::string s;
			for (std::size_t i = first; i <= last; ++i) {
				auto const& x = t[i];
				s += x.kind == Token::Kind::Open ? 'O' : x.kind == Token::Kind::Close ? 'C' : 'E';
				if (x.kind == Token::Kind::Close) continue;
				put(s, is_child_counter(x.name) ? std::string_view("childs") : x.name);
				put(s, x.type);
				put(s, x.value);
				if (x.kind != Token::Kind::Open) continue;
				put(s, std::to_string(x.version));
				if (x.type == "\xA7") {
					auto it = identity.find(x.index);
					put(s, it == identity.end() ? std::string("brak celu") : it->second);
				}
			}
			units->push_back(std::move(s));
		}
	}

	std::vector<Object> out;
	std::map<std::uint32_t, std::size_t> ordinal;
	std::vector<std::size_t> open;
	for (std::size_t i = 0; i < t.size(); ++i) {
		if (drop[i]) continue;
		if (t[i].kind == Token::Kind::Open) {
			Object o;
			o.name = t[i].name;
			o.cls = t[i].type;
			o.version = t[i].version;
			o.depth = open.size();
			if (auto it = kept.find(i); it != kept.end()) o.children = it->second;
			if (o.cls == "\xA7") {
				auto it = ordinal.find(t[i].index);
				o.target = it == ordinal.end() ? npos - 1 : it->second;
			} else if (o.cls != "%") {
				ordinal[t[i].index] = out.size();
			}
			open.push_back(out.size());
			out.push_back(std::move(o));
		} else if (t[i].kind == Token::Kind::Close) {
			open.pop_back();
		} else if (open.empty()) {
			malformed("wpis poza obiektem");
		} else if (counters || !is_child_counter(t[i].name)) { // bez liczników hierarchię porównuje Object::children
			out[open.back()].entries.push_back(&t[i]);
		}
	}
	return out;
}

bool same_numbers(std::string_view a, std::string_view b) {
	const std::string sa(a), sb(b);
	const char *pa = sa.c_str(), *pb = sb.c_str();
	for (;;) {
		char *ea = nullptr, *eb = nullptr;
		const double x = std::strtod(pa, &ea), y = std::strtod(pb, &eb);
		const bool na = ea != pa, nb = eb != pb;
		if (na != nb) return false;
		if (!na) return true;
		if (!(x == y) && !(std::fabs(x - y) <= 1.0e-6 + 1.0e-6 * std::max(std::fabs(x), std::fabs(y)))) return false;
		pa = ea;
		pb = eb;
	}
}

bool is_true(Format format, const Token& t) {
	if (format == Format::Ascii) return std::strtol(std::string(t.value).c_str(), nullptr, 10) != 0;
	return t.value.find_first_not_of('\0') != std::string_view::npos;
}

// Lista kolorów światła: silnik zapisuje szary skrótem "192", ZenKit pełnym "(192 192 192)". To ta sama wartość.
std::string expand_colours(std::string_view s) {
	std::string out;
	for (std::size_t i = 0; i < s.size();) {
		if (s[i] == ' ') { ++i; continue; }
		const auto end = s[i] == '(' ? s.find(')', i) : s.find(' ', i);
		if (s[i] == '(') {
			if (end == std::string_view::npos) return std::string(s);
			out += s.substr(i, end + 1 - i);
			i = end + 1;
		} else {
			const auto v = std::string(s.substr(i, end == std::string_view::npos ? end : end - i));
			out += "(" + v + " " + v + " " + v + ")";
			i = end == std::string_view::npos ? s.size() : end;
		}
	}
	return out;
}

bool same_value(Format format, const Token& a, const Token& b) {
	if (a.value == b.value) return true;
	if (a.type == "bool") return is_true(format, a) == is_true(format, b); // silnik zapisuje prawdę jako 1 albo -1
	if (a.type == "string" && a.name == "colorAniList") {
		const std::size_t skip = format == Format::Ascii ? 0 : 2; // BIN_SAFE: długość przed tekstem
		return expand_colours(a.value.substr(std::min(skip, a.value.size()))) == expand_colours(b.value.substr(std::min(skip, b.value.size())));
	}
	if (format != Format::Ascii) return false;
	if (a.type == "float" || a.type == "vec3" || a.type == "rawFloat" || a.type == "int" || a.type == "color" || a.type == "enum") {
		return same_numbers(a.value, b.value);
	}
	if (a.type == "raw") {
		return a.value.size() == b.value.size() && std::equal(a.value.begin(), a.value.end(), b.value.begin(), [](char x, char y) {
			return std::tolower(static_cast<unsigned char>(x)) == std::tolower(static_cast<unsigned char>(y));
		});
	}
	return false;
}

std::string readable(Format format, const Token& t) {
	std::string out;
	if (format == Format::Ascii || t.type == "string") {
		out = std::string(format == Format::Ascii ? t.value : t.value.substr(std::min<std::size_t>(2, t.value.size())));
	} else {
		static const char* hex = "0123456789abcdef";
		for (char c : t.value.substr(0, 48)) {
			out.push_back(hex[static_cast<unsigned char>(c) >> 4]);
			out.push_back(hex[static_cast<unsigned char>(c) & 15]);
		}
	}
	if (out.size() > 120) out.resize(120);
	return out;
}

struct Difference {
	std::string kind, field, source, written;
};

std::vector<Difference> compare_object(Format format, const Object& a, const Object& b) {
	std::vector<Difference> out;
	if (a.version != b.version) out.push_back({"changed_version", "", std::to_string(a.version), std::to_string(b.version)});
	if (a.children != b.children) out.push_back({"changed_children", "childs", std::to_string(a.children), std::to_string(b.children)});
	if (a.target != b.target) out.push_back({"changed_reference", std::string(a.name), std::to_string(a.target), std::to_string(b.target)});
	const bool same_keys = a.entries.size() == b.entries.size() && std::equal(a.entries.begin(), a.entries.end(), b.entries.begin(), [](const Token* x, const Token* y) {
		return x->type == y->type && (x->name == y->name || (is_child_counter(x->name) && is_child_counter(y->name)));
	});
	const std::size_t structural = out.size(); // różnice wersji, dzieci i referencji nie zastępują rozliczenia pól
	if (same_keys) {
		for (std::size_t i = 0; i < a.entries.size(); ++i) {
			if (!same_value(format, *a.entries[i], *b.entries[i])) {
				out.push_back({"changed_value", std::string(a.entries[i]->name), readable(format, *a.entries[i]), readable(format, *b.entries[i])});
			}
		}
		return out;
	}
	std::map<std::pair<std::string_view, std::string_view>, int> count;
	for (auto const* e : b.entries) ++count[{e->name, e->type}];
	for (auto const* e : a.entries) {
		if (--count[{e->name, e->type}] < 0) out.push_back({"lost_field", std::string(e->name), readable(format, *e), ""});
	}
	if (out.size() == structural) {
		for (auto const& [key, n] : count) {
			if (n > 0) out.push_back({"added_field", std::string(key.first), "", ""});
		}
	}
	if (out.size() == structural) out.push_back({"reordered_fields", "", "", ""});
	return out;
}

} // namespace

std::size_t binsafe_names(const std::filesystem::path& path) {
	std::ifstream in(path, std::ios::binary);
	std::string head(512, '\0');
	in.read(head.data(), static_cast<std::streamsize>(head.size()));
	head.resize(static_cast<std::size_t>(in.gcount()));
	const auto end = head.find("\nEND\n");
	if (head.find("\nBIN_SAFE\n") == std::string::npos || end == std::string::npos) return 0;
	in.clear();
	in.seekg(u32(head, end + 5 + 8)); // po nagłówku: wersja, liczba obiektów, położenie tabeli
	std::string count(4, '\0');
	if (!in.read(count.data(), 4)) malformed("tabela kluczy poza plikiem");
	return u32(count, 0);
}

void require_readable_archive(const std::string& archive) {
	const Archive a = parse(archive);
	if (a.format == Format::Binary) return;
	std::size_t skipped = 0;
	(void) objects_of(a, {}, skipped, true);
}

json compare_archives(const std::string& source, const std::vector<std::string>& written, const std::set<std::string>& unknown_classes) {
	const Archive a = parse(source);
	if (a.format == Format::Binary) return audit_binary(source);
	std::size_t skipped = 0, ignored = 0;
	const bool counters = unknown_classes.empty();
	const auto left = objects_of(a, unknown_classes, skipped, counters);

	std::vector<Archive> archives; // Token wskazuje w `written`, więc archiwa muszą żyć do końca funkcji
	archives.reserve(written.size());
	std::vector<std::vector<Object>> right;
	for (auto const& w : written) {
		archives.push_back(parse(w));
		if (archives.back().format != a.format) malformed("zapis kontrolny ma inny format niż źródło");
		right.push_back(objects_of(archives.back(), {}, ignored, counters));
		// Prefab Spacera nie ma sekcji WayNet, a ZenKit zapisuje wtedy pustą. Dopisana pusta sekcja niczego nie gubi.
		const auto is_waynet = [](const Object& o) { return o.name == "WayNet" && o.cls == "%"; };
		auto& objects = right.back();
		auto it = std::find_if(objects.begin(), objects.end(), is_waynet);
		if (it != objects.end() && std::none_of(left.begin(), left.end(), is_waynet) && it + 1 != objects.end() && (it + 1)->cls == "%" && (it + 1)->depth == it->depth + 1) {
			objects.erase(it, it + 2);
		}
	}

	struct Group {
		std::size_t count = 0;
		std::string object, source, written;
	};
	std::map<std::tuple<std::string, std::string, std::string>, Group> groups; // (rodzaj, klasa, pole)
	auto add = [&](const std::string& kind, std::string_view cls, const std::string& field, const std::string& object, const std::string& src, const std::string& dst) {
		auto& g = groups[{kind, std::string(cls), field}];
		if (g.count++ == 0) g = {1, object, src, dst};
	};
	auto label = [&](const Object& o) {
		for (auto const* e : o.entries) {
			if (e->name == "vobName" || e->name == "wpName" || e->name == "name") return readable(a.format, *e);
		}
		return std::string(o.name);
	};

	std::size_t fields = 0;
	bool aligned = false;
	for (auto const& r : right) {
		aligned = left.size() == r.size() && std::equal(left.begin(), left.end(), r.begin(), [](const Object& x, const Object& y) {
			return x.cls == y.cls && x.name == y.name && x.depth == y.depth;
		});
		if (aligned) break;
	}
	if (!aligned) {
		// Zgubione albo przestawione obiekty: rozliczenie liczby obiektów każdej klasy.
		std::map<std::string_view, std::int64_t> balance;
		for (auto const& o : left) ++balance[o.cls == "%" ? o.name : o.cls];
		for (auto const& o : right.front()) --balance[o.cls == "%" ? o.name : o.cls];
		for (auto const& [cls, n] : balance) {
			if (n != 0) groups[{n > 0 ? "lost_object" : "added_object", std::string(cls), ""}].count = static_cast<std::size_t>(std::llabs(n));
		}
		if (groups.empty()) add("reordered_objects", "", "", "", "", "");
	} else {
		for (std::size_t i = 0; i < left.size(); ++i) {
			fields += left[i].entries.size();
			std::vector<Difference> best;
			bool first = true;
			for (auto const& r : right) {
				if (i >= r.size() || r[i].cls != left[i].cls) continue;
				auto d = compare_object(a.format, left[i], r[i]);
				if (first || d.size() < best.size()) best = std::move(d);
				first = false;
				if (best.empty()) break;
			}
			for (auto const& d : best) add(d.kind, left[i].cls == "%" ? left[i].name : left[i].cls, d.field, label(left[i]), d.source, d.written);
		}
	}

	json losses = json::array();
	std::size_t total = 0;
	for (auto const& [key, g] : groups) {
		total += g.count;
		if (losses.size() < 200) {
			losses.push_back({{"kind", std::get<0>(key)}, {"class", std::get<1>(key)}, {"field", std::get<2>(key)}, {"count", g.count},
			                  {"example", {{"object", g.object}, {"source", g.source}, {"written", g.written}}}});
		}
	}
	return {{"format", a.format == Format::Ascii ? "ascii" : "binsafe"}, {"method", "raw_fields"}, {"ok", total == 0}, {"objects", left.size()}, {"fields", fields},
	        {"unknown_units_skipped", skipped}, {"differences", total}, {"groups", groups.size()}, {"losses", losses}};
}

json compare_unknown_units(const std::string& source, const std::string& written, const std::set<std::string>& unknown_classes) {
	std::map<std::string, std::int64_t> balance;
	std::size_t count = 0;
	for (const bool original : {true, false}) { // strona, a nie adres: oba argumenty mogą być tym samym tekstem
		const Archive a = parse(original ? source : written);
		if (a.format == Format::Binary) malformed("format BINARY nie ma nazw pól, więc nieznanych bloków nie da się porównać");
		std::size_t skipped = 0;
		std::vector<std::string> units;
		(void) objects_of(a, unknown_classes, skipped, false, &units);
		if (original) count = units.size();
		for (auto& u : units) balance[std::move(u)] += original ? 1 : -1;
	}
	std::size_t missing = 0, extra = 0;
	for (auto const& [unit, n] : balance) {
		if (n > 0) missing += static_cast<std::size_t>(n);
		if (n < 0) extra += static_cast<std::size_t>(-n);
	}
	return {{"ok", missing == 0 && extra == 0 && count > 0}, {"units", count}, {"source_only", missing}, {"written_only", extra}};
}

namespace {
// Obiekt w nieznanym bloku: token znacznika, obiekt nadrzędny w tym samym bloku i własne wpisy (bez wpisów obiektów zagnieżdżonych).
struct UnknownObject {
	std::size_t token = 0;
	std::size_t parent = npos;
	bool unit = false;
	std::vector<std::size_t> entries;
};

std::vector<UnknownObject> unknown_objects_of(const Archive& a, const std::set<std::string>& unknown) {
	if (a.format != Format::Binsafe) throw OfflineError("unknown_objects_not_editable", "pola nieznanych klas da się czytać i zmieniać tylko w pliku BIN_SAFE");
	std::size_t skipped = 0;
	std::vector<std::pair<std::size_t, std::size_t>> ranges;
	(void) objects_of(a, unknown, skipped, false, nullptr, &ranges);
	std::sort(ranges.begin(), ranges.end());
	std::vector<UnknownObject> out;
	for (auto const& [first, last] : ranges) {
		if (a.tokens[first].kind != Token::Kind::Open) continue; // odwołanie do nieznanego obiektu, a nie sam obiekt
		std::vector<std::size_t> open;
		bool unit = true;
		for (std::size_t i = first; i <= last; ++i) {
			auto const& t = a.tokens[i];
			if (t.kind == Token::Kind::Close) { open.pop_back(); continue; }
			if (t.kind == Token::Kind::Entry) {
				if (!open.empty() && open.back() != npos) out[open.back()].entries.push_back(i);
				continue;
			}
			if (t.type == "%" || t.type == "\xA7") { open.push_back(npos); continue; }
			UnknownObject o;
			o.token = i;
			for (auto it = open.rbegin(); it != open.rend() && o.parent == npos; ++it) o.parent = *it;
			o.unit = unit;
			unit = false;
			open.push_back(out.size());
			out.push_back(std::move(o));
		}
	}
	return out;
}

float f32(std::string_view b, std::size_t p) {
	const auto bits = u32(b, p);
	float f = 0;
	std::memcpy(&f, &bits, 4);
	return f;
}

std::string bytes_of(std::uint64_t v, std::size_t n) {
	std::string out;
	for (std::size_t i = 0; i < n; ++i) out.push_back(static_cast<char>(v >> (8 * i) & 0xFF));
	return out;
}

std::string float_bytes(double v) {
	const auto f = static_cast<float>(v);
	std::uint32_t bits = 0;
	std::memcpy(&bits, &f, 4);
	return bytes_of(bits, 4);
}

json value_of(const Token& t) {
	auto const v = t.value;
	if (t.type == "string") return std::string(v.substr(2));
	if (t.type == "int" || t.type == "enum") return static_cast<std::int32_t>(u32(v, 0));
	if (t.type == "bool") return u32(v, 0) != 0;
	if (t.type == "float") return f32(v, 0);
	if (t.type == "byte") return static_cast<int>(static_cast<std::uint8_t>(v[0]));
	if (t.type == "word") return static_cast<int>(u16(v, 0));
	if (t.type == "vec3") return json::array({f32(v, 0), f32(v, 4), f32(v, 8)});
	if (t.type == "color") return json::array({static_cast<std::uint8_t>(v[2]), static_cast<std::uint8_t>(v[1]), static_cast<std::uint8_t>(v[0]), static_cast<std::uint8_t>(v[3])});
	if (t.type == "rawFloat") {
		json out = json::array();
		for (std::size_t p = 2; p + 4 <= v.size(); p += 4) out.push_back(f32(v, p));
		return out;
	}
	static const char* hex = "0123456789abcdef";
	std::string out;
	for (char c : v.substr(2)) { out.push_back(hex[static_cast<unsigned char>(c) >> 4]); out.push_back(hex[static_cast<unsigned char>(c) & 15]); }
	return out;
}

const Token* entry_of(const Archive& a, const UnknownObject& o, std::string_view field, std::size_t occurrence) {
	for (auto i : o.entries) {
		if (a.tokens[i].name == field && occurrence-- == 0) return &a.tokens[i];
	}
	return nullptr;
}

// Spakowany VOb: dataRaw zaczyna się od bryły (6 liczb) i pozycji (3 liczby).
constexpr std::size_t kPackedPosition = 2 + 24;
bool packed(const Token* t) { return t && t->type == "raw" && t->value.size() >= kPackedPosition + 12; }

json position_of(const Archive& a, const UnknownObject& o) {
	if (auto const* t = entry_of(a, o, "trafoOSToWSPos", 0); t && t->type == "vec3") return value_of(*t);
	if (auto const* t = entry_of(a, o, "dataRaw", 0); packed(t)) {
		return json::array({f32(t->value, kPackedPosition), f32(t->value, kPackedPosition + 4), f32(t->value, kPackedPosition + 8)});
	}
	return nullptr;
}

std::string encode_value(const Token& t, const json& v) {
	auto refuse = [&](const std::string& expected) {
		throw OfflineError("invalid_params", "wartość nie pasuje do typu pola zapisanego w pliku", {{"field", t.name}, {"type", t.type}, {"expected", expected}});
	};
	auto integer = [&](std::int64_t lo, std::int64_t hi) {
		if (!v.is_number_integer() || v.get<std::int64_t>() < lo || v.get<std::int64_t>() > hi) refuse("liczba całkowita " + std::to_string(lo) + ".." + std::to_string(hi));
		return static_cast<std::uint64_t>(v.get<std::int64_t>());
	};
	auto number = [&](const json& x) {
		if (!x.is_number() || !std::isfinite(x.get<double>()) || std::fabs(x.get<double>()) > 3.0e38) refuse("liczba skończona");
		return float_bytes(x.get<double>());
	};
	auto list = [&](std::size_t n) {
		if (!v.is_array() || v.size() != n) refuse("tablica " + std::to_string(n) + " liczb");
		std::string out;
		for (auto const& x : v) out += number(x);
		return out;
	};
	if (t.type == "string") {
		if (!v.is_string() || v.get_ref<const std::string&>().size() > 65000 || v.get_ref<const std::string&>().find('\0') != std::string::npos) refuse("tekst do 65000 znaków");
		auto const& s = v.get_ref<const std::string&>();
		return bytes_of(s.size(), 2) + s;
	}
	if (t.type == "int" || t.type == "enum") return bytes_of(integer(INT32_MIN, INT32_MAX), 4);
	if (t.type == "bool") {
		if (!v.is_boolean()) refuse("true albo false");
		return bytes_of(v.get<bool>() ? 1 : 0, 4);
	}
	if (t.type == "float") return number(v);
	if (t.type == "byte") return bytes_of(integer(0, 255), 1);
	if (t.type == "word") return bytes_of(integer(0, 65535), 2);
	if (t.type == "vec3") return list(3);
	if (t.type == "rawFloat") return std::string(t.value.substr(0, 2)) + list((t.value.size() - 2) / 4);
	if (t.type == "color") {
		if (!v.is_array() || v.size() != 4) refuse("[r, g, b, a]");
		std::string rgba;
		for (auto const& c : v) {
			if (!c.is_number_integer() || c.get<int>() < 0 || c.get<int>() > 255) refuse("[r, g, b, a] 0..255");
			rgba.push_back(static_cast<char>(c.get<int>()));
		}
		return {rgba[2], rgba[1], rgba[0], rgba[3]};
	}
	// Dane surowe: ich znaczenie zna tylko klasa, więc długość nie może się zmienić.
	const auto n = t.value.size() - 2;
	if (!v.is_string() || v.get_ref<const std::string&>().size() != 2 * n || v.get_ref<const std::string&>().find_first_not_of("0123456789abcdefABCDEF") != std::string::npos) {
		refuse("tekst szesnastkowy, " + std::to_string(2 * n) + " znaków");
	}
	auto const& s = v.get_ref<const std::string&>();
	std::string out(t.value.substr(0, 2));
	for (std::size_t i = 0; i < n; ++i) out.push_back(static_cast<char>(std::stoi(s.substr(2 * i, 2), nullptr, 16)));
	return out;
}
} // namespace

json list_unknown_objects(const std::string& archive, const std::set<std::string>& unknown_classes) {
	const Archive a = parse(archive);
	json out = json::array();
	const auto objects = unknown_objects_of(a, unknown_classes);
	for (std::size_t i = 0; i < objects.size(); ++i) {
		auto const& o = objects[i];
		json fields = json::array();
		std::map<std::string_view, std::size_t> seen;
		for (auto e : o.entries) {
			auto const& t = a.tokens[e];
			if (is_child_counter(t.name)) continue;
			fields.push_back({{"field", t.name}, {"occurrence", seen[t.name]++}, {"type", t.type}, {"value", value_of(t)}});
		}
		auto const* name = entry_of(a, o, "vobName", 0);
		out.push_back({{"object", i}, {"class", a.tokens[o.token].type}, {"name", name ? value_of(*name) : json(nullptr)}, {"position", position_of(a, o)},
		               {"parent_object", o.parent == npos ? json(nullptr) : json(o.parent)}, {"block_root", o.unit}, {"fields", fields}});
	}
	return out;
}

std::vector<UnknownEdit> encode_unknown_edit(const std::string& archive, const std::set<std::string>& unknown_classes, std::size_t object, const std::string& field,
                                             std::size_t occurrence, const json& value) {
	const Archive a = parse(archive);
	const auto objects = unknown_objects_of(a, unknown_classes);
	if (object >= objects.size()) throw OfflineError("unknown_object", "nie ma obiektu nieznanej klasy o tym numerze (numery: unknown_objects)", {{"object", object}, {"count", objects.size()}});
	auto const& o = objects[object];
	if (field == "position") {
		const auto now = position_of(a, o);
		if (now.is_null()) throw OfflineError("unknown_field", "ten obiekt nie ma pozycji", {{"object", object}});
		if (!value.is_array() || value.size() != 3) throw OfflineError("invalid_params", "position: [x, y, z]");
		float shift[3];
		for (std::size_t i = 0; i < 3; ++i) {
			if (!value[i].is_number() || !std::isfinite(value[i].get<double>()) || std::fabs(value[i].get<double>()) > 1.0e9) throw OfflineError("invalid_params", "position: liczby skończone");
			shift[i] = value[i].get<float>() - now[i].get<float>();
		}
		auto moved_box = [&](std::string raw) { // raw: długość i 6 liczb bryły na początku
			for (std::size_t i = 0; i < 6; ++i) raw.replace(2 + 4 * i, 4, float_bytes(f32(raw, 2 + 4 * i) + shift[i % 3]));
			return raw;
		};
		std::string point;
		for (auto const& v : value) point += float_bytes(v.get<double>());
		std::vector<UnknownEdit> out;
		if (auto const* t = entry_of(a, o, "trafoOSToWSPos", 0); t && t->type == "vec3") {
			out.push_back({object, "trafoOSToWSPos", 0, point});
			if (auto const* box = entry_of(a, o, "bbox3DWS", 0); box && box->type == "rawFloat" && box->value.size() == 26) out.push_back({object, "bbox3DWS", 0, moved_box(std::string(box->value))});
		} else {
			auto raw = moved_box(std::string(entry_of(a, o, "dataRaw", 0)->value));
			raw.replace(kPackedPosition, 12, point);
			out.push_back({object, "dataRaw", 0, raw});
		}
		return out;
	}
	auto const* t = is_child_counter(field) ? nullptr : entry_of(a, o, field, occurrence);
	if (!t) throw OfflineError("unknown_field", "ten obiekt nie ma takiego pola", {{"object", object}, {"field", field}, {"occurrence", occurrence}});
	return {{object, field, occurrence, encode_value(*t, value)}};
}

std::string apply_unknown_edits(const std::string& archive, const std::set<std::string>& unknown_classes, const std::vector<UnknownEdit>& edits) {
	if (edits.empty()) return archive;
	const Archive a = parse(archive);
	const auto objects = unknown_objects_of(a, unknown_classes);
	std::map<std::size_t, std::pair<std::size_t, const std::string*>> changes; // początek wartości w pliku -> (długość, nowe bajty); późniejsza zmiana wygrywa
	for (auto const& e : edits) {
		auto const* t = e.object < objects.size() ? entry_of(a, objects[e.object], e.field, e.occurrence) : nullptr;
		if (!t) malformed("zmieniane pole nieznanego obiektu zniknęło");
		changes[static_cast<std::size_t>(t->value.data() - archive.data())] = {t->value.size(), &e.value};
	}
	std::string out;
	std::size_t at = 0;
	for (auto const& [offset, change] : changes) {
		out.append(archive, at, offset - at);
		out += *change.second;
		at = offset + change.first;
	}
	out.append(archive, at, std::string::npos);
	std::size_t head = 0;
	while (next_line(archive, head) != "END") {}
	const auto table = u32(archive, head + 8) + out.size() - archive.size();
	out.replace(head + 8, 4, bytes_of(table, 4));
	(void) parse(out);
	return out;
}

} // namespace zenbridge::offline
