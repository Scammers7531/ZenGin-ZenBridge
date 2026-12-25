// ZenBridge – reguły kontroli świata na wzór raportu błędów Spacera II (backend offline).
// Źródłem wymagań jest zachowanie raportu Spacera opisane w docs/SPACER_PARITY_MATRIX.md; kod jest napisany od zera.
// Reguły zależne od skryptów (instancje przedmiotów, efekty dźwiękowe, funkcje) działają tylko po script_load / script_load_dir.
#include "offline/vob_types.hh"
#include "offline/world_session.hh"

#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/Trigger.hh>
#include <zenkit/vobs/VirtualObject.hh>
#include <zenkit/world/WayNet.hh>

#include <algorithm>
#include <cctype>
#include <cmath>
#include <map>
#include <set>
#include <sstream>

namespace zenbridge::offline {

using nlohmann::json;
using zenkit::VirtualObject;
using zenkit::VirtualObjectType;

namespace {

std::string upper_copy(std::string s) {
	std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
	return s;
}

bool only_latin(const std::string& s) {
	for (unsigned char c : s) if (c < 0x20 || c > 0x7e) return false;
	return true;
}

std::vector<std::string> split(const std::string& s, char sep) {
	std::vector<std::string> out;
	std::string cur;
	for (char c : s) {
		if (c == sep) { out.push_back(cur); cur.clear(); }
		else cur += c;
	}
	out.push_back(cur);
	return out;
}

std::string trim(std::string s) {
	while (!s.empty() && s.front() == ' ') s.erase(s.begin());
	while (!s.empty() && s.back() == ' ') s.pop_back();
	return s;
}

float min_extent(const zenkit::AxisAlignedBoundingBox& b) {
	return (std::min)({b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z});
}

const char* level_name(int level) { return level == 2 ? "critical" : level == 1 ? "warning" : "info"; }

} // namespace

json WorldSession::check_rules(const ScriptLookup& lookup, size_t limit, const std::function<bool(const std::string&)>& has_texture,
                               const std::function<bool(const std::string&)>& item_has_visual) const {
	struct Finding {
		std::string rule;
		int level;
		std::string id, cls, name, detail;
	};
	std::vector<Finding> findings;
	std::map<std::string, size_t> counts;
	auto add = [&](const char* rule, int level, const VirtualObject* o, const std::string& detail) {
		counts[rule]++;
		if (findings.size() < limit) {
			findings.push_back({rule, level, o ? id_of(o) : "", o ? std::string(vob_type_name(vob_type_of(*o))) : "", o ? o->vob_name : "", detail});
		}
	};
	constexpr int INFO = 0, WARNING = 1, CRITICAL = 2;
	const bool scripts = lookup != nullptr;

	std::set<std::string> all_names;
	visit([&](const VirtualObject& o, const VirtualObject*, int) { if (!o.vob_name.empty()) all_names.insert(o.vob_name); });

	std::map<std::string, size_t> spots, containers;
	std::vector<const zenkit::VLight*> lights;
	size_t fog_default = 0, far_default = 0, music_default = 0, startpoints = 0;

	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		const auto type = vob_type_of(o);
		const std::string cls(vob_type_name(type));
		const std::string& name = o.vob_name;
		const std::string visual = o.visual ? o.visual->name : "";

		if (o.far_clip_scale < 0.0f || o.far_clip_scale >= 3.01f) add("BAD_ZFARVOB", WARNING, &o, "far_clip_scale poza 0..3: " + std::to_string(o.far_clip_scale));

		switch (type) {
		case VirtualObjectType::zCVobLevelCompo: return;
		case VirtualObjectType::zCZoneZFogDefault: ++fog_default; break;
		case VirtualObjectType::zCZoneVobFarPlaneDefault: ++far_default; break;
		case VirtualObjectType::oCZoneMusicDefault: ++music_default; break;
		case VirtualObjectType::zCVobStartpoint: ++startpoints; break;
		default: break;
		}

		if (type == VirtualObjectType::oCItem) {
			if (!o.children.empty()) add("ITEM_CANT_BE_PARENT", CRITICAL, &o, "przedmiot nie może mieć obiektów podrzędnych");
			if (auto const* item = dynamic_cast<const zenkit::VItem*>(&o); item && item->instance.empty()) add("ITEM_NO_INSTANCE", CRITICAL, &o, "pusta instancja przedmiotu");
			if (auto const* item = dynamic_cast<const zenkit::VItem*>(&o); item && scripts && !item->instance.empty() && !lookup(item->instance, "C_ITEM"))
				add("ITEM_INSTANCE_UNKNOWN", CRITICAL, &o, "brak instancji C_ITEM: " + item->instance);
			else if (item && item_has_visual && !item->instance.empty() && !item_has_visual(item->instance))
				add("ITEM_NO_VISUAL", WARNING, &o, "instancja przedmiotu nie ma wizualizacji w skryptach: " + item->instance);
		} else if (type == VirtualObjectType::zCVob) {
			if (!o.visual || o.visual->name.empty()) {
				if (name != "VOB_SPACER_CAMERA_START") add("ZCVOB_EMPTY_VISUAL", INFO, &o, "zCVob bez wizualizacji");
			} else if (o.visual->type == zenkit::VisualType::PARTICLE_EFFECT) {
				if (!o.children.empty()) add("PFX_CANT_BE_PARENT", CRITICAL, &o, "efekt cząsteczkowy nie może mieć obiektów podrzędnych");
				if (o.cd_dynamic) add("PFX_CANT_HAVE_DYNCOLL", CRITICAL, &o, "efekt cząsteczkowy z kolizją dynamiczną (cd_dynamic=false)");
			}
		}

		if (!visual.empty() && type != VirtualObjectType::oCItem) {
			auto dot = visual.rfind('.');
			std::string raw = dot == std::string::npos ? visual : visual.substr(0, dot);
			const bool is_trigger = dynamic_cast<const zenkit::VTrigger*>(&o) != nullptr;
			if (!name.empty() && (name == visual || name == raw) && !is_trigger) add("NAME_IS_VISUAL", INFO, &o, "nazwa obiektu jest taka sama jak wizualizacja");
			if (visual.find(' ') != std::string::npos) {
				add("VISUAL_SPACE", WARNING, &o, "spacja w nazwie wizualizacji: " + visual);
			} else if (!only_latin(visual) || dot == std::string::npos || visual.size() - 1 - dot != 3 || visual.find_first_of(";,!=") != std::string::npos) {
				add("BAD_VISUAL_SYMBOLS", WARNING, &o, "nazwa wizualizacji: " + visual);
			}
			if (upper_copy(visual).find(".TGA") != std::string::npos && o.cd_dynamic) add("TGA_DYNCOLL", WARNING, &o, "dekal (TGA) z kolizją dynamiczną");
		}

		const bool is_trigger = dynamic_cast<const zenkit::VTrigger*>(&o) != nullptr;
		if ((is_trigger || type == VirtualObjectType::zCVobSpot) && name.empty()) add("EMPTY_NAME", WARNING, &o, "pusta nazwa (wyzwalacz albo freepoint)");

		if (type == VirtualObjectType::oCZoneMusic || type == VirtualObjectType::zCVobSound || type == VirtualObjectType::zCZoneZFog) {
			if (min_extent(o.bbox) < 1.0f) add("BBOX_AREA_WRONG_SIZE", CRITICAL, &o, "obszar strefy ma wymiar mniejszy niż 1 (ustaw bbox)");
		}

		if (auto const* trigger = dynamic_cast<const zenkit::VTrigger*>(&o)) {
			if (!trigger->target.empty() && !all_names.count(trigger->target)) add("BAD_TRIGGER", CRITICAL, &o, "brak obiektu o nazwie celu: " + trigger->target);
		}
		if (auto const* script = dynamic_cast<const zenkit::VTriggerScript*>(&o)) {
			if (scripts && !script->function.empty() && !lookup(script->function, "FUNCTION")) add("TRIGGER_SCRIPT_FUNC", WARNING, &o, "brak funkcji w skryptach: " + script->function);
		}
		if (auto const* change = dynamic_cast<const zenkit::VTriggerChangeLevel*>(&o)) {
			if (change->level_name.find(' ') != std::string::npos) add("CHANGELEVEL_SPACE", CRITICAL, &o, "spacja w nazwie poziomu: " + change->level_name);
		}

		if (auto const* mob = dynamic_cast<const zenkit::VMovableObject*>(&o)) {
			if (scripts && !mob->name.empty() && !lookup(mob->name, "SYMBOL")) add("FOCUS_NAME", WARNING, &o, "nazwa ogniskowania (mob_name) nie jest symbolem skryptów: " + mob->name);
			if (!o.cd_dynamic && o.show_visual && type != VirtualObjectType::oCMobSwitch) add("MOB_NO_COLL", WARNING, &o, "obiekt interaktywny bez kolizji dynamicznej (cd_dynamic=true)");
			if ((type == VirtualObjectType::oCMobContainer || type == VirtualObjectType::oCMobBed) && mob->name.empty())
				add("EMPTY_NAME_MOB_FOCUS", INFO, &o, "pusta nazwa ogniskowania (mob_name): gracz nie zobaczy podpowiedzi");
		}
		if (auto const* inter = dynamic_cast<const zenkit::VInteractiveObject*>(&o)) {
			if (scripts && !inter->item.empty() && !lookup(inter->item, "C_ITEM")) add("BAD_USE_WITHITEM", CRITICAL, &o, "brak instancji C_ITEM: " + inter->item);
			if (!inter->target.empty() && !all_names.count(inter->target)) add("BAD_TRIGGER", CRITICAL, &o, "brak obiektu o nazwie celu: " + inter->target);
			if (scripts && !inter->condition_function.empty() && !lookup(inter->condition_function, "FUNCTION")) add("BAD_COND_FUNC", CRITICAL, &o, "brak funkcji: " + inter->condition_function);
			if (scripts && !inter->on_state_change_function.empty() && !lookup(inter->on_state_change_function, "FUNCTION_STATE"))
				add("BAD_ON_STATE_FUNC", CRITICAL, &o, "brak funkcji " + inter->on_state_change_function + "_S0..S4");
		}
		std::string key, pick;
		bool lockable = false, locked = false;
		if (auto const* c = dynamic_cast<const zenkit::VContainer*>(&o)) { lockable = true; locked = c->locked; key = c->key; pick = c->pick_string; }
		else if (auto const* d = dynamic_cast<const zenkit::VDoor*>(&o)) { lockable = true; locked = d->locked; key = d->key; pick = d->pick_string; }
		if (lockable && scripts && !key.empty() && !lookup(key, "C_ITEM")) add("KEY_INSTANCE", WARNING, &o, "brak instancji klucza C_ITEM: " + key);
		if (auto const* c = dynamic_cast<const zenkit::VContainer*>(&o)) {
			if (!pick.empty()) {
				for (char ch : upper_copy(pick)) if (ch != 'R' && ch != 'L') { add("MOBCONT_BAD_LOCKSTRING", CRITICAL, &o, "pick_string może zawierać tylko R i L: " + pick); break; }
			}
			if (locked && pick.empty() && key.empty()) add("MOBCONT_CLOSED_NO_KEY", WARNING, &o, "zamknięta skrzynia bez klucza i bez pick_string");
			if (!locked && (!pick.empty() || !key.empty())) add("MOBCONT_NOT_CLOSED", WARNING, &o, "skrzynia ma klucz albo pick_string, ale locked=false");
			if (!name.empty() && ++containers[name] == 2) add("NOT_UNIQ_NAME", WARNING, &o, "powtórzona nazwa skrzyni: " + name);
			const std::string& contents = c->contents;
			if (!contents.empty()) {
				if (contents.find(' ') != std::string::npos) add("SPACES_CONTAINER", CRITICAL, &o, "spacja w contents (użyj INSTANCJA:ILOŚĆ, rozdzielone przecinkami bez spacji)");
				if (contents.find(",,") != std::string::npos) add("CONTAINER_BAD_SYMBOLS", CRITICAL, &o, "podwójny przecinek w contents");
				else if (contents.find(';') != std::string::npos) add("CONTAINER_BAD_SYMBOLS", CRITICAL, &o, "średnik w contents (rozdzielaj przecinkami)");
				else if (contents.find('.') != std::string::npos) add("CONTAINER_BAD_SYMBOLS", CRITICAL, &o, "kropka w contents");
				if (scripts) {
					for (auto part : split(contents, ',')) {
						part = trim(part);
						if (part.empty()) continue;
						auto colon = part.find(':');
						auto item = colon == std::string::npos ? part : part.substr(0, colon);
						if (!lookup(item, "C_ITEM")) add("CONTAINTER_ITEM", CRITICAL, &o, "brak instancji C_ITEM w contents: " + item);
					}
				}
			}
		}

		if (auto const* sound = dynamic_cast<const zenkit::VSound*>(&o)) {
			if (sound->sound_name.empty()) add("SOUNDNAME", WARNING, &o, "pusta nazwa dźwięku (sound_name)");
			else if (scripts && !lookup(sound->sound_name, "C_SFX")) add("SOUNDNAME_NOINST", WARNING, &o, "brak instancji C_SFX: " + sound->sound_name);
			if (auto const* day = dynamic_cast<const zenkit::VSoundDaytime*>(&o)) {
				if (day->start_time > day->end_time) add("SOUNDNAMEDAYTIME_WRONGTIME", WARNING, &o, "start_time większy niż end_time");
				if (day->start_time == 0 && day->end_time == 0) add("SOUNDNAMEDAYTIME_NOTIME", WARNING, &o, "start_time i end_time równe 0");
				if (scripts && !day->sound_name2.empty() && !lookup(day->sound_name2, "C_SFX")) add("SOUNDNAMEDAYTIME_NOINST", WARNING, &o, "brak instancji C_SFX: " + day->sound_name2);
			}
		}

		if (!name.empty()) {
			if (name.find(' ') != std::string::npos && name.find("SPELLFX") == std::string::npos) add("NAME_SPACE", WARNING, &o, "spacja w nazwie: " + name);
			else if (!only_latin(name)) add("BAD_NAME_SYMBOLS", WARNING, &o, "znaki spoza ASCII w nazwie: " + name);
		}
		if (type == VirtualObjectType::zCVobSpot && !name.empty() && ++spots[name] == 2) add("NOT_UNIQ_NAME", WARNING, &o, "powtórzona nazwa freepointa: " + name);
		if (auto const* light = dynamic_cast<const zenkit::VLight*>(&o)) {
			lights.push_back(light);
			if (o.cd_dynamic) add("LIGHT_DYNCOLL", WARNING, &o, "światło z kolizją dynamiczną (cd_dynamic=false)");
		}
	});

	if (fog_default != 1) add("FOG_ZONES", CRITICAL, nullptr, "powinna być dokładnie jedna zCZoneZFogDefault, jest " + std::to_string(fog_default));
	if (far_default != 1) add("VOB_ZONES", CRITICAL, nullptr, "powinna być dokładnie jedna zCZoneVobFarPlaneDefault, jest " + std::to_string(far_default));
	if (music_default != 1) add("MUSIC_ZONES", CRITICAL, nullptr, "powinna być dokładnie jedna oCZoneMusicDefault, jest " + std::to_string(music_default));
	if (startpoints > 1) add("STARTPOINT", CRITICAL, nullptr, "więcej niż jeden zCVobStartpoint: " + std::to_string(startpoints));

	{ // Światła bliżej niż 8,5 j. (jedno zgłoszenie na parę; lista posortowana po X, więc pętla jest tania)
		std::vector<const zenkit::VLight*> sorted = lights;
		std::sort(sorted.begin(), sorted.end(), [](auto* a, auto* b) { return a->position.x < b->position.x; });
		std::set<const zenkit::VLight*> reported;
		constexpr float kClose = 8.5f;
		for (size_t i = 0; i < sorted.size(); ++i) {
			for (size_t j = i + 1; j < sorted.size() && sorted[j]->position.x - sorted[i]->position.x <= kClose; ++j) {
				const float dx = sorted[i]->position.x - sorted[j]->position.x, dy = sorted[i]->position.y - sorted[j]->position.y, dz = sorted[i]->position.z - sorted[j]->position.z;
				if (std::sqrt(dx * dx + dy * dy + dz * dz) <= kClose && !reported.count(sorted[j])) {
					reported.insert(sorted[j]);
					add("LIGHT_CLOSE_TOGETHER", WARNING, sorted[j], "dwa światła bliżej niż 8,5 j. od siebie (jedno zasłania drugie)");
				}
			}
		}
	}

	{ // STATIC_LIGHT_NO_PORTAL (F05): światło statyczne poza każdym sektorem portalowym (Spacer: GetSectorNameVobIsIn == null, poziom INFO).
		// Liść BSP z pozycji światła. node_indices sektora to NUMERY LIŚCI (indeksy w leaf_node_indices), nie indeksy węzłów:
		// potwierdzone w silniku na NEWWORLD (zCVob::GetSectorNameVobIsIn dla wszystkich 2750 świateł statycznych; wcześniejsza
		// interpretacja „indeks węzła z przodkami” dawała 2161 fałszywych zgłoszeń, scripts/app/diag_light_sectors.py).
		auto const& bsp = world_->world_bsp_tree;
		if (!bsp.nodes.empty() && !bsp.sectors.empty()) {
			std::map<std::uint64_t, size_t> leaf_ordinal;
			for (size_t k = 0; k < bsp.leaf_node_indices.size(); ++k) leaf_ordinal[bsp.leaf_node_indices[k]] = k;
			std::vector<char> in_sector(bsp.leaf_node_indices.size(), 0);
			for (auto const& sector : bsp.sectors) {
				// Sektor bez nazwy (tryb indoor: BSP dzieli świat sam, w tym sektor „reszta świata”) silnik nie raportuje jako sektora:
				// GetSectorNameVobIsIn zwraca null dla wszystkich świateł domu indoor (zmierzone w grze).
				if (sector.name.empty()) continue;
				for (auto idx : sector.node_indices) if (idx < in_sector.size()) in_sector[idx] = 1;
			}
			for (auto const* light : lights) {
				if (!light->is_static) continue;
				bool inside = false;
				std::int32_t node = 0;
				for (size_t guard = 0; node >= 0 && static_cast<size_t>(node) < bsp.nodes.size() && guard <= bsp.nodes.size(); ++guard) {
					auto const& n = bsp.nodes[static_cast<size_t>(node)];
					if (n.is_leaf()) {
						auto it = leaf_ordinal.find(static_cast<std::uint64_t>(node));
						inside = it != leaf_ordinal.end() && in_sector[it->second];
						break;
					}
					const float side = n.plane.x * light->position.x + n.plane.y * light->position.y + n.plane.z * light->position.z - n.plane.w;
					node = side >= 0.0f ? n.front_index : n.back_index;
				}
				if (!inside) add("STATIC_LIGHT_NO_PORTAL", INFO, light, "światło statyczne poza sektorami portalowymi");
			}
		}
	}

	{ // Materiały siatki poziomu (ErrorReport_Materials.cpp). Tekstura jest szukana w zamontowanych zasobach jako NAZWA-C.TEX.
		std::set<std::string> missing;
		for (auto const& m : world_->world_mesh.materials) {
			const std::string texture = upper_copy(m.texture), label = "materiał " + m.name + ", tekstura " + m.texture;
			if (m.name.find(".0") != std::string::npos) add("MESH_MAT_NAME", INFO, nullptr, "nazwa z końcówką .0 (ślad po scalaniu materiałów): " + label);
			if (texture.find(".TGA.TGA") != std::string::npos || texture.find(".TGA.0") != std::string::npos) add("MESH_MAT_TEXTURE_BAD_NAME", CRITICAL, nullptr, label);
			if (has_texture && !texture.empty() && missing.count(texture) == 0 && !has_texture(texture)) {
				missing.insert(texture);
				add("MESH_MAT_TEXTURE_NOT_FOUND", CRITICAL, nullptr, "brak skompilowanej tekstury: " + label);
			}
		}
	}

	// W pliku ZEN waypointy są tylko w WayNecie; obiekty zCVobWaypoint silnik tworzy w pamięci. Taki obiekt w drzewie VObów pliku to uszkodzony świat.
	for (auto const& cls : unknown_classes_) {
		if (cls.rfind("zCVobWaypoint", 0) == 0) { add("WP_NOT_IN_WAYNET", CRITICAL, nullptr, "plik zawiera zCVobWaypoint w drzewie obiektów zamiast w WayNecie"); break; }
	}

	if (world_->way_net) {
		auto const& net = *world_->way_net;
		std::map<std::string, size_t> names, degree;
		bool tot = false;
		for (auto const& p : net.points) {
			if (!p) continue;
			if (p->name == "TOT") tot = true;
			if (++names[p->name] == 2) add("NOT_UNIQ_NAME", CRITICAL, nullptr, "powtórzona nazwa waypointa: " + p->name);
		}
		for (auto const& e : net.edges) {
			if (e.first) ++degree[e.first->name];
			if (e.second) ++degree[e.second->name];
		}
		for (auto const& p : net.points) {
			if (p && p->name != "TOT" && degree[p->name] == 0) add("WP_NO_CONNECTIONS", WARNING, nullptr, "waypoint bez połączeń: " + p->name);
		}
		if (!tot) add("WP_NO_TOT", WARNING, nullptr, "brak waypointu TOT (miejsce, gdzie silnik odsyła zabitych NPC)");
	}

	json by_level = {{"critical", 0}, {"warning", 0}, {"info", 0}};
	json list = json::array();
	for (auto const& f : findings) {
		json item = {{"rule", f.rule}, {"severity", level_name(f.level)}, {"detail", f.detail}};
		if (!f.id.empty()) { item["id"] = f.id; item["class"] = f.cls; item["name"] = f.name; }
		list.push_back(std::move(item));
	}
	// Liczby wszystkich zgłoszeń (także tych, które nie zmieściły się w limicie) wg reguły i wagi.
	json rules = json::object();
	for (auto const& [rule, n] : counts) rules[rule] = n;
	size_t total = 0;
	for (auto const& f : findings) by_level[level_name(f.level)] = by_level[level_name(f.level)].get<size_t>() + 1;
	for (auto const& [rule, n] : counts) total += n;
	return json {{"total", total}, {"returned", list.size()}, {"by_rule", rules}, {"returned_by_severity", by_level}, {"findings", list},
	             {"script_rules", scripts ? "sprawdzone" : "pominięte (najpierw script_load_dir, żeby sprawdzić instancje przedmiotów, dźwięków i funkcje)"},
	             {"not_covered", [&] {
		              json skipped = json::array();
		              if (world_->world_bsp_tree.sectors.empty()) skipped.push_back("STATIC_LIGHT_NO_PORTAL: świat nie ma sektorów BSP");
		              if (!has_texture) skipped.push_back("MESH_MAT_TEXTURE_NOT_FOUND: najpierw asset_mount_game");
		              if (!item_has_visual) skipped.push_back("ITEM_NO_VISUAL: script_load_dir i item_visuals=true (uruchamia konstruktor każdej instancji)");
		              return skipped;
	              }()}};
}

} // namespace zenbridge::offline
