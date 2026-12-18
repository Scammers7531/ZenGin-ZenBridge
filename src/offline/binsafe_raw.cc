// ZenBridge offline – zachowanie obiektów klas nieznanych ZenKit przy zapisie BIN_SAFE (G-07).
//
// Format BIN_SAFE to strumień znaczników: obiekt otwiera łańcuch "[nazwa klasa wersja indeks]",
// zamyka "[]"; wpis to bajt HASH + uint klucza (indeks w tabeli skrótów) + bajt typu + wartość.
// Blok MeshAndBsp po znaczniku otwarcia ma postać: uint wersja BSP, uint rozmiar, dane rozmiaru.
// Wszystko to czytamy generycznie, bez znajomości pól klas, co pozwala przenosić bajty nieznanych
// obiektów bez ich rozumienia.
#include "offline/binsafe_raw.hh"

#include "offline/errors.hh"

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <sstream>
#include <string>
#include <vector>

namespace zenbridge::offline {
namespace {

using json = nlohmann::json;

constexpr std::size_t npos = static_cast<std::size_t>(-1);
constexpr std::uint8_t kTypeString = 0x01;
constexpr std::uint8_t kTypeInt = 0x02;
constexpr std::uint8_t kTypeRaw = 0x09;
constexpr std::uint8_t kTypeRawFloat = 0x10;
constexpr std::uint8_t kTypeHash = 0x12;
constexpr char kRefClass[] = "\xA7"; // ZenKit: klasa referencji do obiektu o już zapisanym indeksie

[[noreturn]] void malformed(const std::string& why) {
	throw OfflineError("unknown_objects_not_preserved", "plik BIN_SAFE ma nieoczekiwany układ: " + why,
	                   {{"reason", "malformed_binsafe"}, {"detail", why}});
}

[[noreturn]] void not_preserved(const std::string& reason, const std::string& message, json details = json::object()) {
	details["reason"] = reason;
	throw OfflineError("unknown_objects_not_preserved", message, std::move(details));
}

std::uint8_t rd8(const std::string& b, std::size_t p) {
	if (p + 1 > b.size()) malformed("odczyt poza końcem pliku");
	return static_cast<std::uint8_t>(b[p]);
}

std::uint16_t rd16(const std::string& b, std::size_t p) {
	if (p + 2 > b.size()) malformed("odczyt poza końcem pliku");
	return static_cast<std::uint16_t>(static_cast<std::uint8_t>(b[p]) | (static_cast<std::uint8_t>(b[p + 1]) << 8));
}

std::uint32_t rd32(const std::string& b, std::size_t p) {
	if (p + 4 > b.size()) malformed("odczyt poza końcem pliku");
	std::uint32_t v = 0;
	for (int i = 3; i >= 0; --i) v = (v << 8) | static_cast<std::uint8_t>(b[p + static_cast<std::size_t>(i)]);
	return v;
}

void put16(std::string& out, std::uint16_t v) {
	out.push_back(static_cast<char>(v & 0xFF));
	out.push_back(static_cast<char>((v >> 8) & 0xFF));
}

void put32(std::string& out, std::uint32_t v) {
	for (int i = 0; i < 4; ++i) out.push_back(static_cast<char>((v >> (8 * i)) & 0xFF));
}

void put32_at(std::string& out, std::size_t p, std::uint32_t v) {
	for (int i = 0; i < 4; ++i) out[p + static_cast<std::size_t>(i)] = static_cast<char>((v >> (8 * i)) & 0xFF);
}

// Wartość stała typów wpisów (ZenKit: type_sizes w ArchiveBinsafe.hh).
std::size_t fixed_payload(std::uint8_t type) {
	switch (type) {
	case 0x02: // INTEGER
	case 0x03: // FLOAT
	case 0x06: // BOOL
	case 0x08: // COLOR
	case 0x11: // ENUM
		return 4;
	case 0x04: // BYTE
		return 1;
	case 0x05: // WORD
		return 2;
	case 0x07: // VEC3
		return 12;
	default:
		malformed("nieznany typ wartości wpisu: " + std::to_string(type));
	}
}

// Klucz tabeli skrótów ZenKit: hash*0x21 + c (char ze znakiem), mod 0x61. Używany tylko dla kluczy nowych.
std::uint32_t hash_key(const std::string& key) {
	std::uint32_t h = 0;
	for (char c : key) h = h * 0x21u + static_cast<std::uint32_t>(static_cast<std::int32_t>(c));
	return h % 0x61u;
}

struct Item {
	enum class Kind : std::uint8_t { Open, Close, Entry };
	Kind kind = Kind::Entry;
	std::size_t start = 0; // pierwszy bajt tokenu
	std::size_t end = 0;   // koniec tokenu
	std::size_t next = 0;  // początek następnego elementu (za blokiem MeshAndBsp, jeśli jest)
	std::uint32_t key = 0; // Entry: id klucza w tabeli skrótów
	std::uint8_t vtype = 0; // Entry: typ wartości
	std::string cls;       // Open
	std::string name;      // Open
	std::uint32_t version = 0; // Open
	std::uint32_t idx = 0;     // Open: indeks obiektu (dla referencji: indeks wskazanego obiektu)
};

struct Doc {
	std::string bytes;
	std::size_t tok_start = 0; // pierwszy bajt strumienia znaczników (po nagłówku, wersji i liczbie obiektów)
	std::size_t hash_off = 0;  // początek tabeli skrótów
	std::uint32_t count = 0;   // liczba obiektów (następny wolny indeks)
	std::vector<std::string> keys;
	std::vector<std::uint32_t> key_hash;
	std::vector<Item> items;
};

std::vector<std::string> split_fields(const std::string& s) {
	std::vector<std::string> out;
	std::string cur;
	for (char c : s) {
		if (c == ' ') {
			if (!cur.empty()) out.push_back(cur);
			cur.clear();
		} else {
			cur.push_back(c);
		}
	}
	if (!cur.empty()) out.push_back(cur);
	return out;
}

std::uint32_t parse_uint(const std::string& s) {
	if (s.empty() || s.size() > 10 || s.find_first_not_of("0123456789") != std::string::npos) malformed("liczba w znaczniku: " + s);
	return static_cast<std::uint32_t>(std::stoull(s));
}

Doc parse_doc(std::string bytes) {
	Doc d;
	d.bytes = std::move(bytes);
	std::size_t pos = 0;
	bool binsafe = false;
	for (;;) {
		const auto nl = d.bytes.find('\n', pos);
		if (nl == std::string::npos) malformed("brak końca nagłówka");
		const auto line = d.bytes.substr(pos, nl - pos);
		pos = nl + 1;
		if (line == "BIN_SAFE") binsafe = true;
		if (line == "END") break;
	}
	if (!binsafe) {
		not_preserved("not_binsafe", "zachowanie obiektów nieznanych klas wymaga formatu BIN_SAFE");
	}
	d.tok_start = pos + 12;
	if (d.tok_start > d.bytes.size()) malformed("nagłówek ucięty");
	d.count = rd32(d.bytes, pos + 4);
	d.hash_off = rd32(d.bytes, pos + 8);
	if (d.hash_off < d.tok_start || d.hash_off > d.bytes.size()) malformed("offset tabeli skrótów poza plikiem");

	// Tabela skrótów: uint liczba, potem wpisy (ushort długość, ushort indeks, uint hash, bajty klucza).
	std::size_t p = d.hash_off;
	const auto nkeys = rd32(d.bytes, p);
	p += 4;
	if (nkeys > d.bytes.size()) malformed("liczba kluczy");
	d.keys.assign(nkeys, std::string());
	d.key_hash.assign(nkeys, 0);
	std::vector<bool> seen(nkeys, false);
	for (std::uint32_t i = 0; i < nkeys; ++i) {
		const auto klen = rd16(d.bytes, p);
		const auto ins = rd16(d.bytes, p + 2);
		const auto hv = rd32(d.bytes, p + 4);
		p += 8;
		if (ins >= nkeys || seen[ins]) malformed("powtórzony lub obcy indeks klucza");
		seen[ins] = true;
		if (p + klen > d.bytes.size()) malformed("klucz poza końcem pliku");
		d.keys[ins] = d.bytes.substr(p, klen);
		d.key_hash[ins] = hv;
		p += klen;
	}

	// Strumień znaczników.
	p = d.tok_start;
	while (p < d.hash_off) {
		Item it;
		it.start = p;
		const auto b = rd8(d.bytes, p);
		if (b == kTypeHash) {
			it.kind = Item::Kind::Entry;
			it.key = rd32(d.bytes, p + 1);
			if (it.key >= nkeys) malformed("klucz poza tabelą skrótów");
			it.vtype = rd8(d.bytes, p + 5);
			std::size_t payload;
			if (it.vtype == kTypeString || it.vtype == kTypeRaw || it.vtype == kTypeRawFloat) {
				payload = 2 + static_cast<std::size_t>(rd16(d.bytes, p + 6));
			} else {
				payload = fixed_payload(it.vtype);
			}
			it.end = p + 6 + payload;
		} else if (b == kTypeString) {
			const auto len = rd16(d.bytes, p + 1);
			if (p + 3 + len > d.hash_off) malformed("ciąg poza strumieniem znaczników");
			const auto s = d.bytes.substr(p + 3, len);
			it.end = p + 3 + len;
			if (s == "[]") {
				it.kind = Item::Kind::Close;
			} else {
				if (s.size() < 3 || s.front() != '[' || s.back() != ']') malformed("ciąg w strumieniu nie jest znacznikiem");
				const auto f = split_fields(s.substr(1, s.size() - 2));
				if (f.size() != 4) malformed("znacznik obiektu ma " + std::to_string(f.size()) + " pól");
				it.kind = Item::Kind::Open;
				it.name = f[0];
				it.cls = f[1];
				it.version = parse_uint(f[2]);
				it.idx = parse_uint(f[3]);
				it.next = it.end;
				if (it.name == "MeshAndBsp") {
					// Surowy blok: uint wersja BSP, uint rozmiar, dane (rozmiar bajtów). Nie zawiera znaczników.
					const auto size = rd32(d.bytes, it.end + 4);
					it.next = it.end + 8 + static_cast<std::size_t>(size);
					if (it.next > d.hash_off) malformed("blok MeshAndBsp poza strumieniem");
				}
			}
		} else {
			malformed("nieoczekiwany bajt w strumieniu: " + std::to_string(b));
		}
		if (it.next == 0) it.next = it.end;
		if (it.end > d.hash_off) malformed("token poza strumieniem");
		d.items.push_back(std::move(it));
		p = d.items.back().next;
	}
	return d;
}

// Przedział elementów (indeksy włącznie) należący do jednej jednostki przenoszonej bajt w bajt.
struct Unit {
	std::size_t first = 0;
	std::size_t last = 0;
	// Jednostka zależna: referencja do obiektu z przenoszonej jednostki (ZenKit gubi wpis razem z referencją).
	bool dependent = false;
};

struct Analysis {
	std::vector<std::size_t> close_of; // dla Open: indeks Close, inaczej npos
	std::vector<bool> in_unit;
	std::vector<Unit> units;           // posortowane po first
};

bool starts_with(const std::string& s, const char* prefix) {
	return s.compare(0, std::char_traits<char>::length(prefix), prefix) == 0;
}

Analysis analyze(const Doc& d, const std::set<std::string>& unknown) {
	const auto n = d.items.size();
	Analysis a;
	a.close_of.assign(n, npos);
	a.in_unit.assign(n, false);

	std::vector<std::size_t> stack;
	for (std::size_t i = 0; i < n; ++i) {
		const auto& it = d.items[i];
		if (it.kind == Item::Kind::Open) {
			stack.push_back(i);
		} else if (it.kind == Item::Kind::Close) {
			if (stack.empty()) malformed("zamknięcie bez otwarcia");
			a.close_of[stack.back()] = i;
			stack.pop_back();
		}
	}
	if (!stack.empty()) malformed("obiekt bez zamknięcia");

	auto is_unknown = [&](const Item& it) {
		return it.kind == Item::Kind::Open && it.cls != "%" && it.cls != kRefClass && unknown.count(it.cls) > 0;
	};

	// 1. Spłaszczone VOb-y w ciele VobTree: obiekt, wpis childsN (liczba dzieci), potem dzieci.
	std::function<std::size_t(std::size_t, bool)> walk = [&](std::size_t j, bool inside) -> std::size_t {
		if (j >= n || d.items[j].kind != Item::Kind::Open) malformed("węzeł VOb nie zaczyna się obiektem");
		const bool unknown_here = is_unknown(d.items[j]);
		std::size_t slot = npos;
		if (unknown_here && !inside) {
			slot = a.units.size();
			a.units.push_back({j, j});
		}
		const bool in = inside || unknown_here;
		std::size_t k = a.close_of[j] + 1;
		if (k >= n || d.items[k].kind != Item::Kind::Entry || d.items[k].vtype != kTypeInt ||
		    !starts_with(d.keys[d.items[k].key], "childs")) {
			malformed("brak wpisu liczby dzieci po obiekcie VOb");
		}
		const auto count = static_cast<std::int32_t>(rd32(d.bytes, d.items[k].start + 6));
		if (count < 0) malformed("ujemna liczba dzieci");
		++k;
		for (std::int32_t c = 0; c < count; ++c) k = walk(k, in);
		if (slot != npos) a.units[slot].last = k - 1;
		return k;
	};
	for (std::size_t i = 0; i < n; ++i) {
		const auto& it = d.items[i];
		if (it.kind != Item::Kind::Open || it.name != "VobTree") continue;
		const auto close = a.close_of[i];
		std::size_t k = i + 1;
		if (k >= close || d.items[k].kind != Item::Kind::Entry || d.items[k].vtype != kTypeInt ||
		    !starts_with(d.keys[d.items[k].key], "childs")) {
			malformed("VobTree bez liczby korzeni");
		}
		const auto roots = static_cast<std::int32_t>(rd32(d.bytes, d.items[k].start + 6));
		if (roots < 0) malformed("ujemna liczba korzeni");
		++k;
		for (std::int32_t r = 0; r < roots; ++r) k = walk(k, false);
		if (k != close) malformed("korzenie VobTree nie kończą się przed zamknięciem ciała");
	}
	for (const auto& u : a.units) {
		for (std::size_t i = u.first; i <= u.last; ++i) a.in_unit[i] = true;
	}

	// 2. Obiekty nieznanych klas zagnieżdżone w zwykłych ciałach obiektów.
	for (std::size_t i = 0; i < n; ++i) {
		if (a.in_unit[i] || !is_unknown(d.items[i])) continue;
		const auto close = a.close_of[i];
		a.units.push_back({i, close});
		for (std::size_t k = i; k <= close; ++k) a.in_unit[k] = true;
	}
	std::sort(a.units.begin(), a.units.end(), [](const Unit& x, const Unit& y) { return x.first < y.first; });
	for (std::size_t u = 1; u < a.units.size(); ++u) {
		if (a.units[u].first <= a.units[u - 1].last) malformed("nakładające się jednostki");
	}
	return a;
}

std::string signature(const Doc& d, const Item& it) {
	switch (it.kind) {
	case Item::Kind::Open:
		return "O|" + it.cls + "|" + it.name;
	case Item::Kind::Close:
		return "C";
	case Item::Kind::Entry:
		// ZenKit numeruje liczniki dzieci (childsN) od nowa według liczby zapisanych VOb-ów; numer nie jest częścią struktury.
		if (starts_with(d.keys[it.key], "childs")) return "E|childs*";
		return "E|" + d.keys[it.key];
	}
	return {};
}

std::string read_file(const std::filesystem::path& path, const char* what) {
	std::ifstream in(path, std::ios::binary);
	if (!in) not_preserved("source_unreadable", std::string("nie można odczytać pliku ") + what, {{"path", path.string()}});
	return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

} // namespace

json preserve_unknown_objects(const std::filesystem::path& source,
                              const std::filesystem::path& written,
                              const std::set<std::string>& unknown_classes) {
	if (unknown_classes.empty()) {
		return {{"units", 0}, {"unknown_objects", 0}, {"objects_in_units", 0}, {"classes", json::object()}, {"childs_patched", 0}};
	}

	Doc a = parse_doc(read_file(source, "źródłowego"));
	Doc b = parse_doc(read_file(written, "zapisanego"));
	Analysis ana = analyze(a, unknown_classes);
	if (ana.units.empty()) {
		return {{"units", 0}, {"unknown_objects", 0}, {"objects_in_units", 0}, {"classes", json::object()}, {"childs_patched", 0}};
	}
	const std::size_t n_unknown = ana.units.size();

	// Referencje (§) do obiektów z przenoszonych jednostek. ZenKit nie ma tych obiektów w pamięci, więc pomija
	// także wpis i referencję w obiektach odwołujących się do nich (np. wizualizacja współdzielona z VOb-em).
	// Odtwarzamy je z oryginału jako jednostki zależne; przemapowanie indeksu celu wykonuje emisja.
	{
		std::set<std::uint32_t> raw_targets;
		for (const auto& u : ana.units) {
			for (std::size_t i = u.first; i <= u.last; ++i) {
				const auto& it = a.items[i];
				if (it.kind == Item::Kind::Open && it.cls != "%" && it.cls != kRefClass) raw_targets.insert(it.idx);
			}
		}
		std::vector<Unit> deps;
		for (std::size_t i = 0; i < a.items.size(); ++i) {
			const auto& it = a.items[i];
			if (ana.in_unit[i] || it.kind != Item::Kind::Open || it.cls != kRefClass || raw_targets.count(it.idx) == 0) continue;
			std::size_t first = i;
			if (i > 0 && !ana.in_unit[i - 1] && a.items[i - 1].kind == Item::Kind::Entry) first = i - 1;
			deps.push_back({first, ana.close_of[i], true});
		}
		for (const auto& d : deps) {
			for (std::size_t k = d.first; k <= d.last; ++k) ana.in_unit[k] = true;
			ana.units.push_back(d);
		}
		std::sort(ana.units.begin(), ana.units.end(), [](const Unit& x, const Unit& y) { return x.first < y.first; });
	}

	// Elementy zachowane (bez jednostek) muszą odpowiadać zapisowi ZenKit element po elemencie.
	std::vector<std::size_t> kept;
	kept.reserve(a.items.size());
	for (std::size_t i = 0; i < a.items.size(); ++i) {
		if (!ana.in_unit[i]) kept.push_back(i);
	}
	if (kept.size() != b.items.size()) {
		not_preserved("structure_changed", "struktura świata różni się od zapisu ZenKit (zmieniono obiekty w sesji); obiektów nieznanych klas nie można bezpiecznie umieścić",
		              {{"expected_items", kept.size()}, {"written_items", b.items.size()}});
	}
	for (std::size_t k = 0; k < kept.size(); ++k) {
		const auto sa = signature(a, a.items[kept[k]]);
		const auto sb = signature(b, b.items[k]);
		if (sa != sb) {
			not_preserved("structure_changed", "struktura świata różni się od zapisu ZenKit (zmieniono obiekty w sesji); obiektów nieznanych klas nie można bezpiecznie umieścić",
			              {{"index", k}, {"expected", sa}, {"written", sb}});
		}
	}

	// Indeksy: znane obiekty w pliku wyjściowym, nowe indeksy dla przenoszonych obiektów.
	std::map<std::uint32_t, std::uint32_t> known_map; // indeks w źródle -> indeks w zapisie
	std::uint32_t max_out_idx = 0;
	for (std::size_t k = 0; k < kept.size(); ++k) {
		const auto& ia = a.items[kept[k]];
		const auto& ib = b.items[k];
		if (ib.kind == Item::Kind::Open && ib.cls != "%" && ib.cls != kRefClass) max_out_idx = std::max(max_out_idx, ib.idx + 1);
		if (ia.kind == Item::Kind::Open && ia.cls != "%" && ia.cls != kRefClass) known_map[ia.idx] = ib.idx;
	}
	std::map<std::uint32_t, std::uint32_t> raw_map; // indeks w źródle -> nowy indeks
	std::uint32_t next_idx = std::max(b.count, max_out_idx);
	json classes = json::object();
	std::size_t objects_in_units = 0;
	std::size_t unknown_objects = 0;
	for (const auto& u : ana.units) {
		for (std::size_t i = u.first; i <= u.last; ++i) {
			const auto& it = a.items[i];
			if (it.kind != Item::Kind::Open || it.cls == "%" || it.cls == kRefClass) continue;
			++objects_in_units;
			if (unknown_classes.count(it.cls)) {
				++unknown_objects;
				classes[it.cls] = classes.value(it.cls, 0) + 1;
			}
			if (known_map.count(it.idx) || raw_map.count(it.idx)) {
				not_preserved("duplicate_index", "powtórzony indeks obiektu w pliku źródłowym", {{"index", it.idx}});
			}
			raw_map[it.idx] = next_idx++;
		}
	}
	auto map_ref = [&](std::uint32_t target) -> std::uint32_t {
		if (auto it = raw_map.find(target); it != raw_map.end()) return it->second;
		if (auto it = known_map.find(target); it != known_map.end()) return it->second;
		not_preserved("reference_unresolved", "referencja z przenoszonego obiektu wskazuje obiekt, którego zapis nie zawiera",
		              {{"target", target}});
	};

	// Wartości liczników dzieci (childsN) znanych rodziców: ZenKit liczy tylko zachowane dzieci.
	std::string out_bytes = b.bytes;
	std::size_t childs_patched = 0;
	for (std::size_t k = 0; k < kept.size(); ++k) {
		const auto& ia = a.items[kept[k]];
		if (ia.kind != Item::Kind::Entry || ia.vtype != kTypeInt || !starts_with(a.keys[ia.key], "childs")) continue;
		const auto& ib = b.items[k];
		if (ib.kind != Item::Kind::Entry || ib.vtype != kTypeInt) {
			not_preserved("structure_changed", "licznik dzieci ma inny typ w zapisie ZenKit", {{"index", k}});
		}
		const auto want = rd32(a.bytes, ia.start + 6);
		if (rd32(out_bytes, ib.start + 6) != want) {
			put32_at(out_bytes, ib.start + 6, want);
			++childs_patched;
		}
	}

	// Klucze: istniejące w zapisie zachowują identyfikatory, nowe dostają kolejne.
	std::vector<std::string> key_names = b.keys;
	std::vector<std::uint32_t> key_hashes = b.key_hash;
	std::map<std::string, std::uint32_t> key_ids;
	for (std::uint32_t i = 0; i < b.keys.size(); ++i) key_ids.emplace(b.keys[i], i);
	auto key_id = [&](std::uint32_t orig_key) -> std::uint32_t {
		const auto& name = a.keys[orig_key];
		if (auto it = key_ids.find(name); it != key_ids.end()) return it->second;
		const auto id = static_cast<std::uint32_t>(key_names.size());
		key_names.push_back(name);
		key_hashes.push_back(hash_key(name));
		key_ids.emplace(name, id);
		return id;
	};

	// Nazwy liczników dzieci zachowanych obiektów wracają do oryginalnych (ZenKit numeruje je od nowa).
	for (std::size_t k = 0; k < kept.size(); ++k) {
		const auto& ia = a.items[kept[k]];
		if (ia.kind != Item::Kind::Entry || ia.vtype != kTypeInt || !starts_with(a.keys[ia.key], "childs")) continue;
		put32_at(out_bytes, b.items[k].start + 1, key_id(ia.key));
	}

	// Pozycje wyjściowe: jednostka trafia przed element zachowany, który w źródle po niej następował.
	std::vector<std::size_t> gaps(ana.units.size());
	{
		std::size_t removed = 0;
		for (std::size_t u = 0; u < ana.units.size(); ++u) {
			gaps[u] = ana.units[u].first - removed;
			removed += ana.units[u].last - ana.units[u].first + 1;
		}
	}

	// Emisja jednostki; zwraca pozycje (w elementach wynikowych) jej elementów przez `positions`.
	auto emit_unit = [&](std::string& res, const Unit& u, std::size_t& pos, std::vector<std::pair<std::size_t, std::size_t>>& placed) {
		for (std::size_t i = u.first; i <= u.last; ++i) {
			const auto& it = a.items[i];
			switch (it.kind) {
			case Item::Kind::Open: {
				std::uint32_t idx = it.idx;
				if (it.cls == kRefClass) {
					idx = map_ref(it.idx);
				} else if (it.cls != "%") {
					idx = raw_map.at(it.idx);
				}
				const auto s = "[" + it.name + " " + it.cls + " " + std::to_string(it.version) + " " + std::to_string(idx) + "]";
				res.push_back(static_cast<char>(kTypeString));
				put16(res, static_cast<std::uint16_t>(s.size()));
				res += s;
				break;
			}
			case Item::Kind::Close:
				res.append(a.bytes, it.start, it.end - it.start);
				break;
			case Item::Kind::Entry:
				res.push_back(static_cast<char>(kTypeHash));
				put32(res, key_id(it.key));
				res.append(a.bytes, it.start + 5, it.end - (it.start + 5));
				break;
			}
			res.append(a.bytes, it.end, it.next - it.end); // blok surowy po obiekcie (MeshAndBsp)
			placed.emplace_back(pos, i);
			++pos;
		}
	};

	std::string res;
	res.reserve(out_bytes.size() + a.bytes.size());
	res.append(out_bytes, 0, b.tok_start);
	std::size_t cursor = b.tok_start;
	std::size_t pos = 0; // pozycja elementu w wyniku
	std::vector<std::pair<std::size_t, std::size_t>> placed_raw;  // (pozycja w wyniku, element źródła)
	std::vector<std::size_t> expected_unit_first(ana.units.size()), expected_unit_last(ana.units.size());
	std::size_t u = 0;
	for (std::size_t k = 0; k <= b.items.size(); ++k) {
		while (u < ana.units.size() && gaps[u] == k) {
			const auto point = k < b.items.size() ? b.items[k].start : b.hash_off;
			res.append(out_bytes, cursor, point - cursor);
			cursor = point;
			expected_unit_first[u] = pos;
			emit_unit(res, ana.units[u], pos, placed_raw);
			expected_unit_last[u] = pos - 1;
			++u;
		}
		if (k < b.items.size()) {
			const auto& ib = b.items[k];
			res.append(out_bytes, cursor, ib.next - cursor);
			cursor = ib.next;
			++pos;
		}
	}
	res.append(out_bytes, cursor, b.hash_off - cursor);
	const auto final_count = next_idx;

	// Tabela skrótów: zapisana w tym samym układzie co ZenKit (posortowana wg identyfikatora).
	const auto table_pos = res.size();
	put32(res, static_cast<std::uint32_t>(key_names.size()));
	for (std::uint32_t id = 0; id < key_names.size(); ++id) {
		put16(res, static_cast<std::uint16_t>(key_names[id].size()));
		put16(res, static_cast<std::uint16_t>(id));
		put32(res, key_hashes[id] % 0x61u);
		res += key_names[id];
	}
	put32_at(res, b.tok_start - 8, final_count);
	put32_at(res, b.tok_start - 4, static_cast<std::uint32_t>(table_pos));

	// Weryfikacja złożonego pliku. Każdy błąd oznacza, że plik nie może zastąpić zapisu ZenKit.
	try {
		Doc r = parse_doc(res);
		if (r.count != final_count) not_preserved("verification_failed", "liczba obiektów po złożeniu nie zgadza się", {{"expected", final_count}, {"actual", r.count}});
		if (r.items.size() != pos) not_preserved("verification_failed", "liczba elementów po złożeniu nie zgadza się", {{"expected", pos}, {"actual", r.items.size()}});

		// Elementy zachowane: ten sam znacznik i te same bajty (z wyjątkiem przepisanych liczników).
		std::size_t kb = 0;
		std::size_t ra = 0; // indeks w placed_raw
		for (std::size_t p = 0; p < r.items.size(); ++p) {
			if (ra < placed_raw.size() && placed_raw[ra].first == p) {
				const auto& src = a.items[placed_raw[ra].second];
				const auto& dst = r.items[p];
				if (signature(a, src) != signature(r, dst)) not_preserved("verification_failed", "przeniesiony element ma inny znacznik lub klucz", {{"position", p}});
				if (src.kind == Item::Kind::Open) {
					if (dst.version != src.version) not_preserved("verification_failed", "przeniesiony obiekt ma inną wersję", {{"position", p}});
					std::uint32_t want_idx = src.idx;
					if (src.cls == kRefClass) want_idx = map_ref(src.idx);
					else if (src.cls != "%") want_idx = raw_map.at(src.idx);
					if (dst.idx != want_idx) not_preserved("verification_failed", "przeniesiony obiekt ma inny indeks", {{"position", p}});
				}
				if (src.kind != Item::Kind::Open) {
					// Wpis: bajty po kluczu (typ i wartość) muszą być identyczne; zamknięcie: cały znacznik.
					const auto sa = src.kind == Item::Kind::Entry ? src.start + 5 : src.start;
					const auto len = src.kind == Item::Kind::Entry ? src.end - (src.start + 5) : src.end - src.start;
					const auto da = src.kind == Item::Kind::Entry ? dst.start + 5 : dst.start;
					const auto dlen = src.kind == Item::Kind::Entry ? dst.end - (dst.start + 5) : dst.end - dst.start;
					if (dlen != len || r.bytes.compare(da, len, a.bytes, sa, len) != 0) {
						not_preserved("verification_failed", "przeniesiony element ma inne bajty wartości", {{"position", p}});
					}
				}
				if (src.next - src.end != dst.next - dst.end || a.bytes.compare(src.end, src.next - src.end, r.bytes, dst.end, dst.next - dst.end) != 0) {
					not_preserved("verification_failed", "blok surowy przeniesionego elementu różni się od oryginału", {{"position", p}});
				}
				++ra;
			} else {
				// Element zachowany: tylko kontrola struktury i bajtów wyjściowych (po przepisaniu liczników).
				if (kb >= b.items.size()) not_preserved("verification_failed", "za dużo elementów zachowanych", {{"position", p}});
				const auto& src = b.items[kb];
				const auto& dst = r.items[p];
				if (signature(b, src) != signature(r, dst)) not_preserved("verification_failed", "zachowany element ma inny znacznik lub klucz", {{"position", p}});
				if (src.kind == Item::Kind::Entry) {
					const auto& orig = a.items[kept[kb]];
					if (r.keys[dst.key] != a.keys[orig.key]) not_preserved("verification_failed", "zachowany wpis ma inną nazwę klucza", {{"position", p}});
					if (r.bytes.compare(dst.start + 5, dst.end - dst.start - 5, out_bytes, src.start + 5, src.end - src.start - 5) != 0) {
						not_preserved("verification_failed", "zachowany wpis różni się od zapisu ZenKit", {{"position", p}});
					}
				}
				++kb;
			}
		}
		if (kb != b.items.size()) not_preserved("verification_failed", "brak części elementów zachowanych", {{"position", kb}});

		// Jednostki nieznanych klas w złożonym pliku muszą wyznaczać te same przedziały, co w źródle (liczniki się zgadzają).
		const Analysis ar = analyze(r, unknown_classes);
		if (ar.units.size() != n_unknown) not_preserved("verification_failed", "liczba jednostek po złożeniu nie zgadza się", {{"expected", n_unknown}, {"actual", ar.units.size()}});
		std::size_t ui = 0;
		for (std::size_t uu = 0; uu < ana.units.size(); ++uu) {
			if (ana.units[uu].dependent) continue;
			if (ar.units[ui].first != expected_unit_first[uu] || ar.units[ui].last != expected_unit_last[uu]) {
				not_preserved("verification_failed", "jednostka po złożeniu zajmuje inne miejsce", {{"unit", ui}});
			}
			++ui;
		}
	} catch (const OfflineError& e) {
		if (e.code() == "unknown_objects_not_preserved") throw;
		not_preserved("verification_failed", std::string("złożony plik nie przeszedł kontroli: ") + e.what());
	}

	// Zapis: plik tymczasowy obok, potem zastąpienie zapisu ZenKit.
	const auto tmp = std::filesystem::path(written.string() + ".zbraw.tmp");
	std::error_code ec;
	{
		std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
		out.write(res.data(), static_cast<std::streamsize>(res.size()));
		out.close();
		if (!out) {
			std::filesystem::remove(tmp, ec);
			not_preserved("write_failed", "nie udało się zapisać pliku z obiektami nieznanych klas", {{"path", tmp.string()}});
		}
	}
	// rename zastępuje istniejący plik; przy błędzie zapis ZenKit zostaje nietknięty.
	std::filesystem::rename(tmp, written, ec);
	if (ec) {
		std::filesystem::remove(tmp, ec);
		not_preserved("write_failed", "nie udało się podmienić zapisu ZenKit", {{"error", ec.message()}});
	}

	return {{"units", n_unknown},
	        {"dependent_references", ana.units.size() - n_unknown},
	        {"unknown_objects", unknown_objects},
	        {"objects_in_units", objects_in_units},
	        {"classes", classes},
	        {"childs_patched", childs_patched},
	        {"bytes_added", res.size() - b.bytes.size()}};
}

} // namespace zenbridge::offline
