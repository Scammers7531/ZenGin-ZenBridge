#include "offline/script_catalog.hh"

#include "offline/errors.hh"

#include <zenkit/DaedalusScript.hh>
#include <zenkit/DaedalusVm.hh>
#include <zenkit/Stream.hh>

#include <algorithm>
#include <cctype>
#include <functional>
#include <map>

namespace zenbridge::offline {

using json = nlohmann::json;

namespace {
std::string upper(std::string s) {
	std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
	return s;
}
const char* type_name(zenkit::DaedalusDataType t) {
	using T = zenkit::DaedalusDataType;
	switch (t) {
	case T::VOID: return "VOID";
	case T::FLOAT: return "FLOAT";
	case T::INT: return "INT";
	case T::STRING: return "STRING";
	case T::CLASS: return "CLASS";
	case T::FUNCTION: return "FUNCTION";
	case T::PROTOTYPE: return "PROTOTYPE";
	case T::INSTANCE: return "INSTANCE";
	}
	return "UNKNOWN";
}
} // namespace

ScriptCatalog ScriptCatalog::load(const std::filesystem::path& path, std::uintmax_t max_bytes) {
	std::error_code ec;
	if (!std::filesystem::is_regular_file(path, ec)) {
		throw OfflineError("script_not_found", "plik skryptów nie istnieje", {{"path", path.string()}});
	}
	auto size = std::filesystem::file_size(path, ec);
	if (ec || size < 9 || size > max_bytes) {
		throw OfflineError("script_invalid", "rozmiar pliku skryptów poza dopuszczalnym zakresem", {{"path", path.string()}, {"bytes", size}});
	}
	// Przed parsowaniem sprawdzamy liczbę symboli względem rozmiaru pliku (każdy symbol zajmuje wiele bajtów).
	{
		auto r = zenkit::Read::from(path);
		if (!r) throw OfflineError("script_not_found", "nie można otworzyć pliku skryptów", {{"path", path.string()}});
		(void) r->read_ubyte();
		auto count = r->read_uint();
		if (static_cast<std::uint64_t>(count) * 24ull > size) {
			throw OfflineError("script_invalid", "liczba symboli niezgodna z rozmiarem pliku", {{"path", path.string()}, {"symbols", count}});
		}
	}
	ScriptCatalog c;
	c.path_ = path;
	try {
		auto r = zenkit::Read::from(path);
		zenkit::DaedalusScript script;
		script.load(r.get());
		auto const& syms = script.symbols();
		c.symbols_.reserve(syms.size());
		for (size_t i = 0; i < syms.size(); ++i) {
			auto const& s = syms[i];
			ScriptSymbolInfo info;
			info.name = s.name();
			info.type = type_name(s.type());
			info.member = s.is_member();
			info.constant = s.is_const();
			if (s.type() == zenkit::DaedalusDataType::INSTANCE || s.type() == zenkit::DaedalusDataType::PROTOTYPE) {
				// Instancja może dziedziczyć po prototypie; szukamy klasy w łańcuchu rodziców (maks. 8 kroków).
				auto p = static_cast<std::int32_t>(s.parent());
				for (int depth = 0; depth < 8 && p >= 0 && static_cast<size_t>(p) < syms.size(); ++depth) {
					auto const& ps = syms[static_cast<size_t>(p)];
					info.parent = ps.name();
					if (ps.type() == zenkit::DaedalusDataType::CLASS) break;
					p = static_cast<std::int32_t>(ps.parent());
				}
			}
			c.by_name_.emplace(upper(info.name), c.symbols_.size());
			c.symbols_.push_back(std::move(info));
		}
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& e) {
		throw OfflineError("script_invalid", "nie udało się odczytać pliku skryptów", {{"path", path.string()}, {"error", e.what()}});
	}
	return c;
}

json ScriptCatalog::summary() const {
	std::map<std::string, size_t> types, classes;
	for (auto const& s : symbols_) {
		types[s.type]++;
		if (s.type == "INSTANCE" && !s.parent.empty()) classes[s.parent]++;
	}
	return json {{"path", path_.string()}, {"symbols", symbols_.size()}, {"by_type", types}, {"instances_by_class", classes}};
}

json ScriptCatalog::find(const std::string& class_name, const std::string& type, const std::string& name_contains, size_t limit,
                         size_t offset) const {
	auto cls = upper(class_name), ty = upper(type), nc = upper(name_contains);
	json items = json::array();
	size_t matched = 0;
	for (auto const& s : symbols_) {
		if (!cls.empty() && upper(s.parent) != cls) continue;
		if (!ty.empty() && s.type != ty) continue;
		if (!nc.empty() && upper(s.name).find(nc) == std::string::npos) continue;
		if (s.member) continue; // składowe klas (C_NPC.NAME itd.) pomijamy
		if (matched++ < offset) continue;
		if (items.size() < limit) items.push_back({{"name", s.name}, {"type", s.type}, {"parent", s.parent}});
	}
	return json {{"matched", matched}, {"items", items}};
}

bool ScriptCatalog::has_instance_of(const std::string& name, const std::string& class_name) const {
	auto it = by_name_.find(upper(name));
	if (it == by_name_.end()) return false;
	auto const& s = symbols_[it->second];
	return s.type == "INSTANCE" && upper(s.parent) == upper(class_name);
}

bool ScriptCatalog::has_instance(const std::string& name) const {
	auto it = by_name_.find(upper(name));
	return it != by_name_.end() && symbols_[it->second].type == "INSTANCE";
}

bool ScriptCatalog::has_symbol(const std::string& name) const {
	return by_name_.find(upper(name)) != by_name_.end();
}

bool ScriptCatalog::has_function(const std::string& name) const {
	auto it = by_name_.find(upper(name));
	return it != by_name_.end() && symbols_[it->second].type == "FUNCTION";
}

json script_instance_fields(const std::filesystem::path& dat, const std::string& instance_name) {
	(void) ScriptCatalog::load(dat); // te same kontrole rozmiaru i spójności co script_load
	try {
		auto r = zenkit::Read::from(dat);
		zenkit::DaedalusScript script;
		script.load(r.get());
		zenkit::DaedalusVm vm(std::move(script));
		vm.register_default_external([](zenkit::DaedalusSymbol const&) {}); // zewnętrzne funkcje silnika: no-op
		auto* sym = vm.find_symbol_by_name(instance_name);
		if (sym == nullptr || (sym->type() != zenkit::DaedalusDataType::INSTANCE)) {
			throw OfflineError("script_instance_not_found", "nie ma instancji o tej nazwie", {{"name", instance_name}});
		}
		auto* cls = sym;
		for (int depth = 0; depth < 8 && cls != nullptr && cls->type() != zenkit::DaedalusDataType::CLASS; ++depth) {
			cls = vm.find_symbol_by_index(cls->parent());
		}
		if (cls == nullptr || cls->type() != zenkit::DaedalusDataType::CLASS) {
			throw OfflineError("script_invalid", "instancja bez klasy nadrzędnej", {{"name", instance_name}});
		}
		vm.register_as_opaque(cls);
		auto inst = vm.init_opaque_instance(sym);
		json fields = json::object();
		for (auto* m : vm.find_class_members(*cls)) {
			auto key = m->name();
			if (auto dot = key.find('.'); dot != std::string::npos) key = key.substr(dot + 1);
			json values = json::array();
			for (std::uint16_t i = 0; i < m->count(); ++i) {
				switch (m->type()) {
				case zenkit::DaedalusDataType::INT: values.push_back(m->get_int(i, inst.get())); break;
				case zenkit::DaedalusDataType::FLOAT: values.push_back(m->get_float(i, inst.get())); break;
				case zenkit::DaedalusDataType::STRING: values.push_back(m->get_string(i, inst.get())); break;
				case zenkit::DaedalusDataType::FUNCTION: values.push_back(m->get_int(i, inst.get())); break; // indeks symbolu funkcji
				default: break;
				}
			}
			if (values.empty()) continue;
			fields[key] = values.size() == 1 ? values[0] : values;
		}
		return json {{"name", sym->name()}, {"class", cls->name()}, {"fields", fields}};
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& e) {
		throw OfflineError("script_vm_error", "wykonanie konstruktora instancji nie powiodło się", {{"name", instance_name}, {"error", e.what()}});
	}
}

json script_collect_spawns(const std::filesystem::path& dat, const std::vector<std::string>& functions) {
	(void) ScriptCatalog::load(dat);
	if (functions.empty()) throw OfflineError("invalid_params", "podaj co najmniej jedną funkcję do uruchomienia");
	try {
		auto r = zenkit::Read::from(dat);
		zenkit::DaedalusScript script;
		script.load(r.get());
		zenkit::DaedalusVm vm(std::move(script));
		struct Point {
			std::vector<std::string> npcs, items;
		};
		std::map<std::string, Point> points; // klucz: nazwa punktu wielkimi literami (Spacer też używa Upper())
		std::vector<std::string> order;
		size_t npcs = 0, items = 0;
		std::string current;
		std::map<std::string, size_t> per_function;
		auto record = [&](bool npc, int instance, std::string point) {
			auto* sym = vm.find_symbol_by_index(static_cast<std::uint32_t>(instance));
			if (sym == nullptr) return; // jak w Spacerze: nieznana instancja jest pomijana
			std::string key = upper(point);
			auto it = points.find(key);
			if (it == points.end()) { it = points.emplace(key, Point {}).first; order.push_back(key); }
			(npc ? it->second.npcs : it->second.items).push_back(sym->name());
			(npc ? npcs : items)++;
			per_function[current]++;
		};
		try {
			vm.register_external("Wld_InsertNpc", std::function<void(int, std::string_view)>([&](int i, std::string_view p) { record(true, i, std::string(p)); }));
		} catch (std::exception const&) { /* inna sygnatura w tym skrypcie: funkcja zostanie no-op */ }
		try {
			vm.register_external("Wld_InsertItem", std::function<void(int, std::string_view)>([&](int i, std::string_view p) { record(false, i, std::string(p)); }));
		} catch (std::exception const&) {}
		vm.register_default_external([](zenkit::DaedalusSymbol const&) {});
		json fn = json::array();
		for (auto const& name : functions) {
			json entry = {{"name", name}};
			auto* sym = vm.find_symbol_by_name(name);
			if (sym == nullptr || sym->type() != zenkit::DaedalusDataType::FUNCTION) {
				entry["ok"] = false;
				entry["error"] = "brak funkcji o tej nazwie w skrypcie";
			} else {
				current = name;
				try {
					vm.call_function(sym);
					entry["ok"] = true;
				} catch (std::exception const& e) {
					entry["ok"] = false;
					entry["error"] = e.what();
				}
				entry["calls"] = per_function[name];
			}
			fn.push_back(entry);
		}
		json out_points = json::array();
		for (auto const& key : order) {
			auto const& p = points[key];
			out_points.push_back({{"point", key}, {"npcs", p.npcs}, {"items", p.items}});
		}
		return json {{"functions", fn}, {"points", out_points}, {"total_npcs", npcs}, {"total_items", items}};
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& e) {
		throw OfflineError("script_vm_error", "uruchomienie funkcji w VM nie powiodło się", {{"error", e.what()}});
	}
}

} // namespace zenbridge::offline
