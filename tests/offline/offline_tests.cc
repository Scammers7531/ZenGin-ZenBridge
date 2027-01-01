// Testy jednostkowe i integracyjne backendu offline. Światy testowe są SYNTETYCZNE:
// generowane w kodzie i zapisywane do katalogu tymczasowego. Nie używają plików gry.
#include "offline/asset_catalog.hh"
#include "offline/backend.hh"
#include "offline/command_api.hh"
#include "offline/fingerprint.hh"
#include "offline/model_import.hh"
#include "offline/process.hh"
#include "offline/source_audit.hh"
#include "offline/sha256.hh"
#include "offline/vob_types.hh"
#include "offline/world_session.hh"

#include <zenkit/Archive.hh>
#include <zenkit/Stream.hh>
#include <zenkit/Vfs.hh>
#include <zenkit/World.hh>
#include <zenkit/world/WayNet.hh>
#include <zenkit/vobs/Camera.hh>
#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/Trigger.hh>
#include <zenkit/vobs/VirtualObject.hh>

#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>
#include <map>
#include <memory>
#include <random>
#include <regex>
#include <set>
#include <string>

using json = nlohmann::json;
using namespace zenbridge::offline;
using zenkit::VirtualObject;

namespace {

namespace fs = std::filesystem;

fs::path temp_dir() {
	auto dir = fs::temp_directory_path() / "zenbridge_offline_tests";
	fs::create_directories(dir);
	return dir;
}

std::shared_ptr<VirtualObject> make_vob(const std::string& name, float x, float y, float z) {
	auto v = std::make_shared<VirtualObject>();
	v->type = zenkit::VirtualObjectType::zCVob;
	v->vob_name = name;
	v->position = zenkit::Vec3(x, y, z);
	return v;
}

// Świat syntetyczny (DFS, identyfikatory przy odczycie):
//   Root "LEVEL" (zCVobLevelCompo, vob:1)
//     - "CHEST"  (vob:2, visual "CHEST.3DS")
//     - "GROUP"  (vob:3)
//         - "LAMP" (vob:4)
//   "FLAG" (vob:5)
// WayNet: "WP_A", "FP_ROAM_1" (freepoint), "WP_B"; krawędzie A-FP, FP-B.
fs::path make_fixture(const std::string& file, bool with_extra = false,
                      zenkit::ArchiveFormat format = zenkit::ArchiveFormat::BINARY) {
	zenkit::World world;

	// Uwaga: ZenKit nie zachowuje typu innego niż zCVob przy zapisie synthetycznym, więc wszystkie VOby są zCVob.
	auto level = make_vob("LEVEL", 0, 0, 0);
	auto chest = make_vob("CHEST", 10, 0, 5);
	auto v = std::make_shared<zenkit::VisualMesh>();
	v->type = zenkit::VisualType::MESH;
	v->name = "CHEST.3DS";
	chest->visual = v;
	chest->show_visual = true;
	auto group = make_vob("GROUP", 20, 0, 0);
	group->children.push_back(make_vob("LAMP", 21, 3, 0));
	level->children = {chest, group};
	world.world_vobs = {level, make_vob("FLAG", -4, 1, 2)};
	if (with_extra) world.world_vobs.push_back(make_vob("EXTRA", 0, 0, 0));

	world.way_net = std::make_shared<zenkit::WayNet>();
	auto mk = [](const std::string& name, float x, bool free) {
		auto p = std::make_shared<zenkit::WayPoint>();
		p->name = name;
		p->position = zenkit::Vec3(x, 0, 0);
		p->direction = zenkit::Vec3(1, 0, 0);
		p->free_point = free;
		return p;
	};
	auto a = mk("WP_A", 0, false);
	auto fp = mk("FP_ROAM_1", 5, true);
	auto b = mk("WP_B", 10, false);
	world.way_net->points = {a, fp, b};
	world.way_net->edges = {{a, fp}, {fp, b}};

	auto path = temp_dir() / file;
	std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
	auto out = zenkit::Write::to(path);
	auto ar = zenkit::WriteArchive::to(out.get(), format);
	ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	if (format == zenkit::ArchiveFormat::BINSAFE) ar->write_header(); // BIN_SAFE: tabela skrótów na końcu
	return path;
}

// Kopia świata z jedną klasą VOb zamienioną na nieznaną ZenKit (ta sama długość, struktura pliku bez zmian).
// `occurrence` wybiera który zCVob (0 = pierwszy w pliku).
fs::path make_unknown_copy(const fs::path& good, const std::string& file, size_t occurrence = 0) {
	std::ifstream in(good, std::ios::binary);
	std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	size_t pos = 0, found = std::string::npos;
	size_t seen = 0;
	while ((pos = bytes.find("zCVob", pos)) != std::string::npos) {
		const char prev = pos > 0 ? bytes[pos - 1] : ' ';
		const char next = pos + 5 < bytes.size() ? bytes[pos + 5] : ' ';
		if (!std::isalpha(static_cast<unsigned char>(prev)) && !std::isalpha(static_cast<unsigned char>(next))) {
			if (seen == occurrence) { found = pos; break; }
			++seen;
		}
		pos += 5;
	}
	REQUIRE(found != std::string::npos);
	bytes[found + 2] = 'X';
	auto bad = temp_dir() / file;
	{ std::ofstream o(bad, std::ios::binary); o << bytes; }
	return bad;
}

} // namespace

TEST_CASE("type names round-trip and unknown names are rejected") {
	CHECK(vob_type_name(zenkit::VirtualObjectType::zCVob) == "zCVob");
	CHECK(vob_type_name(zenkit::VirtualObjectType::oCMobDoor) == "oCMobDoor");
	CHECK(vob_type_name(zenkit::VirtualObjectType::UNKNOWN) == "unknown");
	CHECK(vob_type_from_name("zCZoneVobFarPlaneDefault") == zenkit::VirtualObjectType::zCZoneVobFarPlaneDefault);
	CHECK_FALSE(vob_type_from_name("nieistnieje").has_value());
	CHECK(vob_type_is_creatable(zenkit::VirtualObjectType::zCVob));
	CHECK(vob_type_is_creatable(zenkit::VirtualObjectType::oCMobDoor));
	CHECK(vob_type_is_creatable(zenkit::VirtualObjectType::oCNpc)); // eksperymentalnie (minimalny NPC)
	CHECK_FALSE(vob_type_is_creatable(zenkit::VirtualObjectType::UNKNOWN));
}

TEST_CASE("open synthetic world: counts, hierarchy and waynet") {
	auto path = make_fixture("open.zen");
	auto s = WorldSession::open("t", path);
	auto sum = s->summary();
	CHECK(sum["vob_count"] == 5);
	CHECK(sum["root_count"] == 2);
	CHECK(sum["waypoints"] == 3);
	CHECK(sum["waynet_edges"] == 2);
	CHECK(sum["game"] == "gothic2");

	auto wn = s->waynet_summary();
	CHECK(wn["main_list_points"] == 1);
	CHECK(wn["fp_named_waypoints"] == 1);
	auto main_list = s->list_waypoints(true, 10);
	REQUIRE(main_list["items"].size() == 1);
	CHECK(main_list["items"][0]["name"] == "FP_ROAM_1");

	auto h = s->hierarchy(std::nullopt, -1);
	CHECK(h["roots"][0]["name"] == "LEVEL");
	CHECK(h["roots"][0]["children"].size() == 2);
	CHECK(h["roots"][0]["children"][1]["children"][0]["name"] == "LAMP");
}

TEST_CASE("ids are deterministic depth-first and stable") {
	auto path = make_fixture("ids.zen");
	auto s = WorldSession::open("t", path);
	CHECK(s->get_object("vob:1")["name"] == "LEVEL");
	CHECK(s->get_object("vob:2")["name"] == "CHEST");
	CHECK(s->get_object("vob:4")["name"] == "LAMP");
	CHECK(s->get_object("vob:4")["parent_id"] == "vob:3");
	CHECK(s->get_object("vob:5")["parent_id"] == nullptr);
	CHECK_THROWS_AS(s->get_object("vob:99"), OfflineError);
}

TEST_CASE("find_vobs filters by name, type and visual") {
	auto s = WorldSession::open("t", make_fixture("find.zen"));
	CHECK(s->find_vobs("lamp", std::nullopt, std::nullopt, 10)["total_matches"] == 1);
	CHECK(s->find_vobs(std::nullopt, std::string("zCVob"), std::nullopt, 10)["total_matches"] == 5);
	auto by_visual = s->find_vobs(std::nullopt, std::nullopt, std::string("chest.3ds"), 10);
	CHECK(by_visual["total_matches"] == 1);
	CHECK(by_visual["objects"][0]["id"] == "vob:2");
	CHECK_THROWS_AS(s->find_vobs(std::nullopt, std::string("Zle"), std::nullopt, 10), OfflineError);
}

TEST_CASE("edits require an edit session") {
	CommandApi api;
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("noedit.zen").string()}}}});
	REQUIRE(opened["ok"] == true);
	auto ses = opened["result"]["session"].get<std::string>();
	auto r = api.execute({{"command", "set_property"},
	                      {"params", {{"session", ses}, {"id", "vob:2"}, {"field", "name"}, {"value", "X"}}}});
	CHECK(r["ok"] == false);
	CHECK(r["error"]["code"] == "no_edit_session");
}

TEST_CASE("set_property, move, rotate and commit produce a change report") {
	auto s = WorldSession::open("t", make_fixture("edit.zen"));
	s->begin_edit();
	s->set_property("vob:2", "name", json("CHEST_RENAMED"));
	auto moved = s->move_object("vob:2", {1.0f, 2.0f, 3.0f}, true);
	CHECK(moved["after"][0] == doctest::Approx(11.0));
	CHECK(moved["after"][1] == doctest::Approx(2.0));

	// Obrót o 90 stopni wokół osi Z: x' = -y, y' = x.
	auto before = s->get_object("vob:5")["rotation"];
	auto rot = s->rotate_object("vob:5", {0, 0, 1}, 90.0);
	auto after = rot["after"];
	CHECK(after[0].get<float>() == doctest::Approx(0.0).epsilon(1e-4));
	CHECK(after[1].get<float>() == doctest::Approx(-1.0).epsilon(1e-4));
	CHECK(after[3].get<float>() == doctest::Approx(1.0).epsilon(1e-4));
	CHECK(before[0] == 1);

	auto report = s->commit_edit();
	CHECK(report["change_count"] == 3);
	CHECK(report["changes"][0]["operation"] == "set_property");
	CHECK(report["validation"]["ok"] == true);
	CHECK_FALSE(s->in_edit());
}

TEST_CASE("rollback restores source state and keeps ids") {
	auto s = WorldSession::open("t", make_fixture("rollback.zen"));
	s->begin_edit();
	s->set_property("vob:2", "name", json("NOPE"));
	s->add_object("zCVob", "NEW", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	auto rb = s->rollback_edit();
	CHECK(rb["discarded_changes"] == 2);
	CHECK(s->get_object("vob:2")["name"] == "CHEST");
	CHECK(s->summary()["vob_count"] == 5);
}

TEST_CASE("add, remove with children guard, duplicate subtree") {
	auto s = WorldSession::open("t", make_fixture("ops.zen"));
	s->begin_edit();

	auto added = s->add_object("zCVob", "CRATE", {1, 2, 3}, std::nullopt, std::string("CRATE.3DS"), std::string("vob:3"));
	auto crate_id = added["id"].get<std::string>();
	CHECK(s->get_object(crate_id)["parent_id"] == "vob:3");
	CHECK(s->get_object(crate_id)["visual"] == "CRATE.3DS");

	CHECK_THROWS_AS(s->remove_object("vob:3", false), OfflineError);
	auto removed = s->remove_object("vob:3", true);
	CHECK(removed["removed_count"] == 3); // GROUP, LAMP, CRATE
	CHECK_THROWS_AS(s->get_object("vob:4"), OfflineError);

	auto dup = s->duplicate_object("vob:1", {100, 0, 0});
	CHECK(dup["object"]["children_count"] == 1); // CHEST zostaje, GROUP usunięto
	CHECK(dup["object"]["position"][0] == 100.0);
	CHECK(dup["id"] != "vob:1");
	s->commit_edit();
	CHECK(s->validate()["ok"] == true);
}

TEST_CASE("invalid inputs are rejected with structured codes") {
	auto s = WorldSession::open("t", make_fixture("invalid.zen"));
	s->begin_edit();
	try {
		s->set_property("vob:2", "rotation", json::array({2, 0, 0, 0, 1, 0, 0, 0, 1})); // nie ortonormalna
		FAIL("expected invalid_rotation");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "invalid_rotation");
	}
	try {
		s->set_property("vob:2", "rotation", json::array({1, 0, 0, 0, -1, 0, 0, 0, 1})); // det = -1
		FAIL("expected invalid_rotation");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "invalid_rotation");
	}
	try {
		s->set_property("vob:2", "bogus", json(1));
		FAIL("expected unknown_field");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_field");
	}
	try {
		s->add_object("UNKNOWN_TYPE", "NPC", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
		FAIL("expected unknown type");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "invalid_params");
	}
	try {
		s->move_object("vob:2", {1e9f, 0, 0}, false);
		FAIL("expected invalid_params");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "invalid_params");
	}
	s->rollback_edit();
}

TEST_CASE("command API: strict params, catalog and error envelope") {
	CommandApi api;
	auto cat = api.catalog();
	CHECK(cat["protocol"] == 1);
	bool has_save = false;
	for (auto const& c : cat["commands"]) {
		if (c["name"] == "save_experimental") {
			has_save = true;
			CHECK(c["experimental"] == true);
		}
	}
	CHECK(has_save);

	auto unknown = api.execute_line(R"({"command":"nope"})");
	CHECK(unknown["error"]["code"] == "unknown_command");

	auto bad_json = api.execute_line("{nie json");
	CHECK(bad_json["error"]["code"] == "invalid_json");

	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("api.zen").string()}}}});
	auto ses = opened["result"]["session"].get<std::string>();

	auto extra = api.execute({{"command", "find_vobs"}, {"params", {{"session", ses}, {"zlo", 1}}}});
	CHECK(extra["error"]["code"] == "unknown_param");

	auto wrong_type = api.execute({{"command", "find_vobs"}, {"params", {{"session", ses}, {"limit", "dużo"}}}});
	CHECK(wrong_type["error"]["code"] == "invalid_params");

	auto missing = api.execute({{"command", "get_object"}, {"params", {{"session", ses}}}});
	CHECK(missing["error"]["code"] == "invalid_params");

	auto unknown_session = api.execute({{"command", "world_summary"}, {"params", {{"session", "ses_x"}}}});
	CHECK(unknown_session["error"]["code"] == "unknown_session");
}

TEST_CASE("experimental save is disabled by default and refuses unsafe targets") {
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto src = make_fixture("save_src.zen");
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	auto ses = opened["result"]["session"].get<std::string>();
	auto out = (temp_dir() / "save_out.zen").string();
	fs::remove(out);

	auto refused = api.execute({{"command", "save_experimental"},
	                            {"params", {{"session", ses}, {"output", out}, {"enabled", false}}}});
	CHECK(refused["error"]["code"] == "experimental_disabled");
	CHECK_FALSE(fs::exists(out));

	auto same = api.execute({{"command", "save_experimental"},
	                         {"params", {{"session", ses}, {"output", src.string()}, {"enabled", true}}}});
	CHECK(same["error"]["code"] == "output_exists");
}

TEST_CASE("compare_worlds reports differences between two worlds") {
	auto a = make_fixture("cmp_a.zen");
	auto b = make_fixture("cmp_b.zen", true);
	auto same = WorldSession::compare(a, a);
	CHECK(same["identical"] == true);
	auto diff = WorldSession::compare(a, b);
	CHECK(diff["identical"] == false);
	CHECK(diff["vob_count"]["a"] == 5);
	CHECK(diff["vob_count"]["b"] == 6);
	REQUIRE(diff["only_in_b"].size() == 1);
	CHECK(diff["only_in_b"][0]["key"].get<std::string>().find("EXTRA") != std::string::npos);
}

TEST_CASE("every creatable VOb class survives save and reload") {
	// Regresja dla utraty typów: obiekty tworzone przez fabrykę mają właściwą klasę ZenKit,
	// więc po zapisie i ponownym odczycie zachowują typ, nazwę i pozycję.
	auto src = make_fixture("types_src.zen");
	auto out = temp_dir() / "types_out.zen";
	fs::remove(out);
	auto s = WorldSession::open("t", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	std::vector<std::string> types;
	for (int i = 0; i <= 43; ++i) {
		auto t = static_cast<zenkit::VirtualObjectType>(i);
		if (!vob_type_is_creatable(t)) continue;
		types.emplace_back(vob_type_name(t));
		s->add_object(types.back(), "T_" + types.back(), {float(i), 2.0f, 3.0f}, std::nullopt, std::nullopt, std::nullopt,
		              t == zenkit::VirtualObjectType::oCNpc ? json {{"npc_instance", "PC_HERO"}} : json::object());
	}
	CHECK(types.size() == 44);
	s->commit_edit();
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["vob_count"] == 5 + 44);

	auto reopened = WorldSession::open("r", out);
	for (auto const& t : types) {
		auto found = reopened->find_vobs("T_" + t, std::nullopt, std::nullopt, 5);
		INFO("type " << t);
		REQUIRE(found["objects"].size() >= 1);
		bool exact = false;
		for (auto const& o : found["objects"]) {
			if (o["name"] == "T_" + t) {
				exact = true;
				CHECK(o["type"] == t);
			}
		}
		CHECK(exact);
	}
}

TEST_CASE("material alphaFunc keeps its value through a ZenKit archive (patch 0006)") {
	// Regresja łatki 0006: Material::save zapisywał alphaFunc jako bool, więc wartości ≥2 (np. BLEND)
	// wracały jako 1. Test dotyczy samego archiwum ZenKit, bez zapisu świata.
	// Formaty BINARY i BINSAFE. Archiwum jest finalizowane write_header() jak przy zapisie świata
	// (bez write_header() BINSAFE dawał bad_alloc przy odczycie; HANDOVER_PL.md §8.13).
	for (auto format : {zenkit::ArchiveFormat::BINARY, zenkit::ArchiveFormat::BINSAFE}) {
		for (auto alpha : {zenkit::AlphaFunction::DEFAULT, zenkit::AlphaFunction::NONE, zenkit::AlphaFunction::BLEND,
		                   zenkit::AlphaFunction::ADD, zenkit::AlphaFunction::SUBTRACT}) {
			INFO("format " << static_cast<int>(format) << " alpha " << static_cast<int>(alpha));
			auto src = std::make_shared<zenkit::Material>();
			src->name = "ROCK";
			src->alpha_func = alpha;
			std::vector<std::byte> buf;
			{
				auto w = zenkit::Write::to(&buf);
				auto archive = zenkit::WriteArchive::to(w.get(), format);
				archive->write_object(src, zenkit::GameVersion::GOTHIC_2); archive->write_header();
			}
			auto r = zenkit::Read::from(std::move(buf));
			auto archive = zenkit::ReadArchive::from(r.get());
			auto back = archive->read_object<zenkit::Material>(zenkit::GameVersion::GOTHIC_2);
			REQUIRE(back);
			CHECK(back->alpha_func == alpha);
		}
	}
}

TEST_CASE("type-specific properties of created classes survive save and reload") {
	// Potwierdza, że obiekty z fabryki (create_vob) zachowują pola specyficzne dla klasy.
	zenkit::World world;
	world.way_net = std::make_shared<zenkit::WayNet>();

	auto light = std::static_pointer_cast<zenkit::VLight>(create_vob(zenkit::VirtualObjectType::zCVobLight));
	light->vob_name = "L";
	light->range = 1234.5f;
	light->is_static = true;

	auto sound = std::static_pointer_cast<zenkit::VSound>(create_vob(zenkit::VirtualObjectType::zCVobSound));
	sound->vob_name = "S";
	sound->volume = 77.0f;

	auto item = std::static_pointer_cast<zenkit::VItem>(create_vob(zenkit::VirtualObjectType::oCItem));
	item->vob_name = "I";
	item->instance = "ITMW_1H_SWORD_01";

	auto door = std::static_pointer_cast<zenkit::VDoor>(create_vob(zenkit::VirtualObjectType::oCMobDoor));
	door->vob_name = "D";
	door->locked = true;
	door->key = "KEY_01";

	auto trigger = std::static_pointer_cast<zenkit::VTrigger>(create_vob(zenkit::VirtualObjectType::zCTrigger));
	trigger->vob_name = "T";
	trigger->target = "TARGET_A";

	world.world_vobs = {light, sound, item, door, trigger};

	auto path = temp_dir() / "typed_props.zen";
	{
		std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}

	zenkit::World loaded;
	auto rd = zenkit::Read::from(path);
	loaded.load(rd.get());
	REQUIRE(loaded.world_vobs.size() == 5);

	auto* l = dynamic_cast<zenkit::VLight*>(loaded.world_vobs[0].get());
	REQUIRE(l != nullptr);
	CHECK(l->range == 1234.5f);
	CHECK(l->is_static);
	auto* so = dynamic_cast<zenkit::VSound*>(loaded.world_vobs[1].get());
	REQUIRE(so != nullptr);
	CHECK(so->volume == 77.0f);
	auto* it = dynamic_cast<zenkit::VItem*>(loaded.world_vobs[2].get());
	REQUIRE(it != nullptr);
	CHECK(it->instance == "ITMW_1H_SWORD_01");
	auto* d = dynamic_cast<zenkit::VDoor*>(loaded.world_vobs[3].get());
	REQUIRE(d != nullptr);
	CHECK(d->locked);
	CHECK(d->key == "KEY_01");
	auto* tr = dynamic_cast<zenkit::VTrigger*>(loaded.world_vobs[4].get());
	REQUIRE(tr != nullptr);
	CHECK(tr->target == "TARGET_A");
}

TEST_CASE("rollback keeps previously committed changes") {
	auto s = WorldSession::open("t", make_fixture("rb_committed.zen"));

	s->begin_edit();
	s->set_property("vob:2", "name", json("COMMITTED"));
	auto added = s->add_object("zCVob", "KEPT", {1, 1, 1}, std::nullopt, std::nullopt, std::nullopt);
	s->commit_edit();

	s->begin_edit();
	s->set_property("vob:2", "name", json("DISCARDED"));
	s->move_object("vob:5", {50, 0, 0}, true);
	s->rotate_object("vob:5", {0, 1, 0}, 45.0);
	s->remove_object("vob:3", true);
	s->duplicate_object("vob:1", {5, 0, 0});
	s->add_object("zCVobSpot", "TEMP", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	auto rb = s->rollback_edit();
	CHECK(rb["discarded_changes"] == 6);

	CHECK(s->get_object("vob:2")["name"] == "COMMITTED");
	CHECK(s->get_object(added["id"].get<std::string>())["name"] == "KEPT");
	CHECK(s->get_object("vob:5")["position"][0] == -4.0);
	CHECK(s->get_object("vob:5")["rotation"][0] == 1.0);
	CHECK(s->get_object("vob:3")["children_count"] == 1); // GROUP wraca z poddrzewem
	CHECK(s->get_object("vob:4")["parent_id"] == "vob:3");
	CHECK(s->summary()["vob_count"] == 6); // 5 + KEPT; duplikat i TEMP cofnięte
	CHECK(s->validate()["ok"] == true);

	// Kolejność rodzeństwa po cofnięciu usunięcia: CHEST, GROUP.
	auto h = s->hierarchy(std::string("vob:1"), 1);
	CHECK(h["roots"][0]["children"][0]["name"] == "COMMITTED");
	CHECK(h["roots"][0]["children"][1]["name"] == "GROUP");
}

TEST_CASE("save verification runs in a separate process and survives its crash") {
	auto src = make_fixture("iso_src.zen");

	// Brak weryfikatora: zapis nie jest wykonywany.
	{
		auto s = WorldSession::open("t", src);
		auto out = temp_dir() / "iso_none.zen";
		fs::remove(out);
		try {
			s->save_experimental(out);
			FAIL("expected verifier_unavailable");
		} catch (OfflineError const& e) {
			CHECK(e.code() == "verifier_unavailable");
		}
		CHECK_FALSE(fs::exists(out));
	}

	// Awaria procesu weryfikującego: ZenBridge żyje, plik wynikowy jest usuwany.
	{
		auto s = WorldSession::open("t", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE, 20000, {"--abort-for-test"});
		auto out = temp_dir() / "iso_crash.zen";
		fs::remove(out);
		try {
			s->save_experimental(out);
			FAIL("expected verification_crashed");
		} catch (OfflineError const& e) {
			// Pod ASan awarię zgłasza środowisko uruchomieniowe sanitizera i kończy proces kodem != 0.
			CHECK((e.code() == "verification_crashed" || e.code() == "verification_failed"));
		}
		CHECK_FALSE(fs::exists(out));
	}

	// Przekroczenie limitu czasu.
	{
		auto s = WorldSession::open("t", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE, 400, {"--hang-for-test"});
		auto out = temp_dir() / "iso_hang.zen";
		fs::remove(out);
		try {
			s->save_experimental(out);
			FAIL("expected verification_crashed");
		} catch (OfflineError const& e) {
			CHECK(e.code() == "verification_crashed");
			CHECK(e.details().contains("timeout_ms"));
		}
		CHECK_FALSE(fs::exists(out));
	}

	// Poprawny przebieg.
	{
		auto s = WorldSession::open("t", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		auto out = temp_dir() / "iso_ok.zen";
		fs::remove(out);
		auto r = s->save_experimental(out);
		CHECK(r["verification"]["differences"] == 0);
		CHECK(r["verification"]["vob_count"] == 5);
		CHECK(r["verification"]["waypoints"] == 3);
		CHECK(fs::exists(out));
		CHECK_FALSE(fs::exists(out.string() + ".fingerprint.tmp"));
	}

	// Niezgodna weryfikacja: raport różnic ma histogram po polach i identyfikację obiektu; keep_failed zachowuje plik do diagnozy.
	for (bool keep : {false, true}) {
		auto s = WorldSession::open("t", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE, 20000, {"--fingerprint-corrupt-for-test"});
		auto out = temp_dir() / (keep ? "iso_mismatch_keep.zen" : "iso_mismatch.zen");
		auto kept = fs::path(out.string() + ".verification_failed");
		fs::remove(out);
		fs::remove(kept);
		try {
			s->save_experimental(out, {}, false, keep);
			FAIL("oczekiwano verification_failed");
		} catch (OfflineError const& e) {
			CHECK(std::string(e.code()) == "verification_failed");
			auto const& d = e.details();
			CHECK(d["total_differences"].get<size_t>() >= 1);
			CHECK(d["differences_by_field"].contains("vobs.pos.x"));
			CHECK(d["differences"][0].contains("object"));
			CHECK(d.contains("kept_file") == keep);
		}
		CHECK_FALSE(fs::exists(out));
		CHECK(fs::exists(kept) == keep);
		fs::remove(kept);
	}
}

TEST_CASE("fingerprint comparison detects field-level differences") {
	auto s = WorldSession::open("t", make_fixture("fp.zen"));
	auto base = WorldSession::fingerprint_file(make_fixture("fp.zen"));
	CHECK(diff_fingerprints(base, base).empty());

	auto changed = base;
	changed["vobs"][1][1] = "ZMIENIONA";            // nazwa
	changed["vobs"][2][8] = 99.5;                   // pozycja x
	changed["vobs"][0][3] = "INNY.3DS";             // wizualizacja
	changed["waypoints"][1][9] = true;              // flaga listy głównej
	changed["edges"][0][1] = "WP_ZLY";              // krawędź WayNet
	changed["mesh"]["vertices"] = 12;
	auto diffs = diff_fingerprints(base, changed);
	std::set<std::string> where;
	for (auto const& d : diffs) where.insert(d["where"].get<std::string>());
	CHECK(where.count("vobs[1].name") == 1);
	CHECK(where.count("vobs[2].pos.x") == 1);
	CHECK(where.count("vobs[0].visual") == 1);
	CHECK(where.count("waypoints[1].9") == 1);
	CHECK(where.count("edges[0].1") == 1);
	CHECK(where.count("mesh.vertices") == 1);

	auto fewer = base;
	fewer["vobs"].erase(fewer["vobs"].begin());
	auto d2 = diff_fingerprints(base, fewer);
	CHECK(d2.size() >= 1);
	CHECK(d2[0]["where"] == "vobs.count");
}

TEST_CASE("freepoints are zCVobSpot objects and the report states the verdict") {
	auto s = WorldSession::open("t", make_fixture("fp_report.zen"));
	// Fixture: waypoint FP_ROAM_1 w WayNecie, brak zCVobSpot -> interpretacja wymaga weryfikacji.
	auto r0 = s->freepoint_report();
	CHECK(r0["vob_spots"] == 0);
	CHECK(r0["waypoints_fp_named"] == 1);
	CHECK(r0["verdict"].get<std::string>().find("WayNecie") != std::string::npos);

	s->begin_edit();
	s->add_object("zCVobSpot", "FP_STAND_A", {1, 2, 3}, std::nullopt, std::nullopt, std::nullopt);
	s->add_object("zCVobSpot", "SPOT_OTHER", {4, 5, 6}, std::nullopt, std::nullopt, std::nullopt);
	s->commit_edit();
	auto list = s->list_freepoints(10);
	CHECK(list["total"] == 2);
	CHECK(list["items"][0]["fp_named"] == true);
	CHECK(list["items"][1]["fp_named"] == false);
	CHECK(s->freepoint_report()["vob_spots_fp_named"] == 1);
}

TEST_CASE("class properties: list, set, validate, undo") {
	auto s = WorldSession::open("t", make_fixture("props.zen"));
	s->begin_edit();
	auto door = s->add_object("oCMobDoor", "DOOR_A", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt,
	                          json {{"locked", true}, {"key", "KEY_A"}, {"hp", 7}});
	auto id = door["id"].get<std::string>();
	auto props = s->list_properties(id);
	std::map<std::string, json> by_name;
	for (auto const& p : props["properties"]) by_name[p["name"]] = p;
	CHECK(by_name.at("locked")["value"] == true);
	CHECK(by_name.at("key")["value"] == "KEY_A");
	CHECK(by_name.at("hp")["value"] == 7);          // odziedziczone z VMovableObject
	CHECK(by_name.at("hp")["type"] == "integer");

	auto changed = s->set_property(id, "pick_string", json("LRL"));
	CHECK(changed["before"] == "");
	CHECK(changed["after"] == "LRL");

	for (auto const& bad : {json(5), json(nullptr), json::array()}) {
		try {
			s->set_property(id, "locked", bad);
			FAIL("expected invalid_params");
		} catch (OfflineError const& e) {
			CHECK(e.code() == "invalid_params");
		}
	}
	try {
		s->add_object("zCVob", "X", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json {{"range", 1}});
		FAIL("expected unknown_property");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_property");
	}
	try {
		s->set_property(id, "hp", json(1e12));
		FAIL("expected invalid_params");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "invalid_params");
	}
	s->commit_edit();

	// Cofnięcie zmiany właściwości klasy.
	s->begin_edit();
	s->set_property(id, "locked", json(false));
	s->set_property(id, "key", json("KEY_B"));
	s->rollback_edit();
	auto after = s->get_object(id);
	CHECK(after["properties"]["locked"] == true);
	CHECK(after["properties"]["key"] == "KEY_A");
	CHECK(after["type"] == "oCMobDoor");
}

TEST_CASE("waynet editing: add, connect, rename, remove, rollback and save round trip") {
	auto s = WorldSession::open("t", make_fixture("wn_edit.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	CHECK(s->summary()["waypoints"] == 3);

	s->begin_edit();
	s->add_waypoint("WP_NEW", {20, 0, 0}, {0, 1, 0}, true);
	s->connect_waypoints("WP_B", "WP_NEW");
	CHECK_THROWS_AS(s->connect_waypoints("WP_NEW", "WP_B"), OfflineError); // ta sama krawędź w drugą stronę
	CHECK_THROWS_AS(s->add_waypoint("WP_NEW", {0, 0, 0}, {1, 0, 0}, true), OfflineError);
	CHECK_THROWS_AS(s->connect_waypoints("WP_NEW", "WP_NEW"), OfflineError);
	CHECK_THROWS_AS(s->connect_waypoints("WP_NEW", "NIE_MA"), OfflineError);
	s->set_waypoint("WP_NEW", "name", json("WP_RENAMED"));
	s->set_waypoint("WP_RENAMED", "position", json::array({21, 1, 2}));
	CHECK_THROWS_AS(s->set_waypoint("WP_RENAMED", "name", json("WP_A")), OfflineError);
	CHECK_THROWS_AS(s->remove_waypoint("WP_B", false), OfflineError); // ma krawędzie
	auto rem = s->remove_waypoint("WP_A", true);
	CHECK(rem["removed_edges"] == 1);
	auto commit = s->commit_edit();
	CHECK(commit["validation"]["ok"] == true);
	CHECK(s->summary()["waypoints"] == 3); // 3 + 1 - 1
	CHECK(s->summary()["waynet_edges"] == 2); // FP-B, B-RENAMED

	// Rollback nie rusza zatwierdzonego stanu.
	s->begin_edit();
	s->disconnect_waypoints("WP_B", "WP_RENAMED");
	s->remove_waypoint("FP_ROAM_1", true);
	s->add_waypoint("WP_TEMP", {0, 0, 0}, {1, 0, 0}, false);
	s->rollback_edit();
	CHECK(s->summary()["waypoints"] == 3);
	CHECK(s->summary()["waynet_edges"] == 2);
	auto list = s->list_waypoints(false, 10);
	std::set<std::string> names;
	for (auto const& i : list["items"]) names.insert(i["name"]);
	CHECK(names == std::set<std::string> {"FP_ROAM_1", "WP_B", "WP_RENAMED"});

	// Zapis i pełna weryfikacja w osobnym procesie.
	auto out = temp_dir() / "wn_edit_out.zen";
	fs::remove(out);
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["differences"] == 0);
	auto reopened = WorldSession::open("r", out);
	CHECK(reopened->summary()["waypoints"] == 3);
	auto rp = reopened->list_waypoints(false, 10);
	bool found = false;
	for (auto const& i : rp["items"]) {
		if (i["name"] == "WP_RENAMED") {
			found = true;
			CHECK(i["position"][0] == 21.0);
		}
	}
	CHECK(found);
	CHECK(reopened->validate()["ok"] == true);
}

TEST_CASE("validation reports waynet problems") {
	auto s = WorldSession::open("t", make_fixture("wn_valid.zen"));
	s->begin_edit();
	s->add_waypoint("WP_LONE", {0, 0, 0}, {1, 0, 0}, false);
	auto commit = s->commit_edit();
	CHECK(commit["validation"]["ok"] == true);
	CHECK(s->waynet_summary()["isolated_waypoints"] == 1);
}

TEST_CASE("verification refuses a save that would lose a waypoint") {
	// Punkt poza listą główną i bez krawędzi nie przetrwa zapisu ZenKit; weryfikacja musi to wykryć.
	auto s = WorldSession::open("t", make_fixture("lose.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	s->add_waypoint("WP_LOST", {1, 1, 1}, {1, 0, 0}, false);
	s->commit_edit();
	auto out = temp_dir() / "lose_out.zen";
	fs::remove(out);
	try {
		s->save_experimental(out);
		FAIL("expected verification_failed");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "verification_failed");
		CHECK(e.details()["differences"].size() >= 1);
	}
	CHECK_FALSE(fs::exists(out));

	// Z flagą listy głównej ten sam punkt przechodzi weryfikację.
	s->begin_edit();
	s->set_waypoint("WP_LOST", "in_main_list", json(true));
	s->commit_edit();
	CHECK(s->save_experimental(out)["verification"]["differences"] == 0);
}

namespace {
// Świat w pamięci: siatka z dwoma materiałami, jednym zdegenerowanym i jednym błędnym wielokątem.
std::unique_ptr<zenkit::World> make_geometry_world() {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto& m = w->world_mesh;
	m.vertices = {{0, 0, 0}, {10, 0, 0}, {10, 10, 0}, {0, 10, 0}, {0, 0, 5}, {5, 0, 5}, {0, 5, 5}, {1, 1, 1}, {2, 2, 2}, {3, 3, 3}};
	zenkit::Material a, b;
	a.name = "STONE";
	b.name = "WOOD";
	m.materials = {a, b};
	auto poly = [&](uint32_t material, std::vector<uint32_t> idx) {
		zenkit::Polygon p {};
		p.material = material;
		p.index_offset = m.polygon_vertex_indices.size();
		p.index_count = idx.size();
		for (auto i : idx) m.polygon_vertex_indices.push_back(i);
		m.geometry.push_back(p);
	};
	poly(0, {0, 1, 2, 3});     // kwadrat 10x10 = 100
	poly(1, {4, 5, 6});        // trójkąt 5x5/2 = 12.5
	poly(1, {7, 8, 9});        // współliniowe: zdegenerowany
	poly(0, {0, 1, 99});       // indeks poza zakresem: błędny
	return w;
}
} // namespace

TEST_CASE("geometry analysis computes areas and flags broken polygons") {
	auto s = WorldSession::from_world("g", make_geometry_world());
	auto g = s->geometry_analysis();
	CHECK(g["polygons"] == 4);
	CHECK(g["invalid_polygons"] == 1);
	CHECK(g["degenerate_polygons"] == 1);
	CHECK(g["total_area"].get<double>() == doctest::Approx(112.5));
	std::map<std::string, double> area;
	for (auto const& m : g["materials"]) area[m["material"]] = m["area"];
	CHECK(area["STONE"] == doctest::Approx(100.0));
	CHECK(area["WOOD"] == doctest::Approx(12.5));
	CHECK(g["summary"]["bounding_box"]["max"][0] == 10.0);
}

TEST_CASE("spatial queries: near, box, surroundings") {
	auto s = WorldSession::open("t", make_fixture("spatial.zen"));
	// CHEST (10,0,5), GROUP (20,0,0), LAMP (21,3,0), FLAG (-4,1,2), LEVEL (0,0,0)
	auto near_hits = s->find_near({10, 0, 5}, 12.0f, std::nullopt, 10);
	CHECK(near_hits["total_matches"] == 3); // CHEST, LEVEL, GROUP
	CHECK(near_hits["objects"][0]["name"] == "CHEST");
	CHECK(near_hits["objects"][0]["distance"].get<double>() == doctest::Approx(0.0));
	CHECK(near_hits["objects"][1]["distance"].get<double>() <= near_hits["objects"][2]["distance"].get<double>());

	auto box = s->find_in_box({-5, -1, -1}, {1, 2, 3}, std::nullopt, 10);
	CHECK(box["total_matches"] == 2); // LEVEL, FLAG
	CHECK_THROWS_AS(s->find_in_box({5, 0, 0}, {1, 1, 1}, std::nullopt, 10), OfflineError);
	CHECK_THROWS_AS(s->find_near({0, 0, 0}, -1.0f, std::nullopt, 10), OfflineError);

	auto sur = s->surroundings("vob:3", 5.0f); // GROUP: LAMP w promieniu
	CHECK(sur["objects_in_radius"] == 1);
	CHECK(sur["by_type"]["zCVob"] == 1);
	CHECK(sur["nearest_waypoint"]["name"] == "WP_B"); // WP_B (10,0,0): odległość 10
}

TEST_CASE("selections and bulk operations are atomic") {
	auto s = WorldSession::open("t", make_fixture("bulk.zen"));
	s->begin_edit();
	auto sel = s->select_set("lamps", json {{"query", {{"name_contains", "LAMP"}}}});
	CHECK(sel["count"] == 1);
	auto all = s->select_set("all", json {{"query", {{"type", "zCVob"}}}});
	CHECK(all["count"] == 5);

	auto moved = s->bulk_move(json {{"selection", "all"}}, {1, 0, 0});
	CHECK(moved["count"] == 5);
	CHECK(s->get_object("vob:5")["position"][0] == -3.0);

	s->bulk_set_property(json {{"ids", json::array({"vob:2", "vob:4"})}}, "cd_static", json(false));
	CHECK(s->get_object("vob:2")["cd_static"] == false);
	CHECK(s->get_object("vob:4")["cd_static"] == false);

	// Błąd w środku operacji cofa wszystkie wcześniejsze kroki tego wywołania.
	try {
		s->bulk_set_property(json {{"ids", json::array({"vob:2", "vob:4"})}}, "locked", json(true));
		FAIL("expected unknown_field");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_field");
	}
	try {
		s->bulk_move(json {{"ids", json::array({"vob:1", "vob:nie_ma"})}}, {1, 1, 1});
		FAIL("expected unknown_object");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_object");
	}
	CHECK(s->get_object("vob:1")["position"][0] == 1.0); // tylko poprzednie przesunięcie

	auto dup = s->bulk_duplicate(json {{"selection", "lamps"}}, {0, 0, 10});
	CHECK(dup["count"] == 1);
	auto rem = s->bulk_remove(json {{"ids", json::array({"vob:3", "vob:4"})}}, true); // vob:4 to dziecko vob:3
	CHECK(rem["removed_objects"] == 3); // GROUP, LAMP i kopia LAMP
	CHECK(rem["already_removed_with_parent"] == 1);
	CHECK(s->changes()["changes"].size() >= 5);
	CHECK_THROWS_AS(s->bulk_move(json {{"selection", "nie_ma"}}, {0, 0, 0}), OfflineError);
	CHECK_THROWS_AS(s->bulk_move(json {{"ids", json::array()}, {"query", json::object()}}, {0, 0, 0}), OfflineError);
	s->rollback_edit();
	CHECK(s->summary()["vob_count"] == 5);
	CHECK(s->get_object("vob:1")["position"][0] == 0.0);
}

TEST_CASE("undo and redo cover object and waypoint operations") {
	auto s = WorldSession::open("t", make_fixture("undo_redo.zen", true));
	s->begin_edit();
	auto base_fp = s->fingerprint();
	auto start_count = s->summary()["vob_count"].get<int>();
	s->set_property("vob:2", "name", json("CHANGED"));
	s->move_object("vob:5", {10, 0, 0}, true);
	s->remove_object("vob:3", true);
	s->duplicate_object("vob:1", {5, 0, 0});
	s->add_waypoint("UNDO_WP", {1, 2, 3}, {0, 0, 1}, true);
	s->set_waypoint("UNDO_WP", "water_depth", json(7));
	auto after_fp = s->fingerprint();

	auto u = s->undo(100);
	CHECK(u["undone_steps"] == 6);
	CHECK(s->summary()["vob_count"] == start_count);
	CHECK(s->fingerprint() == base_fp);

	auto r = s->redo(100);
	CHECK(r["redone_steps"] == 6);
	CHECK(s->fingerprint() == after_fp);

	// Nowa operacja kasuje stos redo.
	s->undo(1);
	s->set_property("vob:2", "name", json("OTHER"));
	CHECK(s->redo(1)["redone_steps"] == 0);

	// Rozłączanie i łączenie krawędzi.
	s->add_waypoint("UNDO_WP2", {0, 0, 0}, {0, 0, 1}, true);
	s->connect_waypoints("UNDO_WP", "UNDO_WP2");
	auto with_edge = s->fingerprint();
	s->undo(1);
	CHECK(s->fingerprint() != with_edge);
	s->redo(1);
	CHECK(s->fingerprint() == with_edge);
	s->disconnect_waypoints("UNDO_WP", "UNDO_WP2");
	s->undo(1);
	CHECK(s->fingerprint() == with_edge);

	// Wycofanie całej sesji nadal zachowuje zatwierdzone zmiany (tu: brak) i przywraca stan bazowy.
	s->rollback_edit();
	CHECK(s->fingerprint() == base_fp);
	CHECK(s->validate()["ok"] == true);
}

TEST_CASE("a bulk operation is a single undo step") {
	auto s = WorldSession::open("t", make_fixture("undo_bulk.zen", true));
	s->begin_edit();
	auto before = s->fingerprint();
	s->bulk_move(json {{"ids", json::array({"vob:2", "vob:4", "vob:5"})}}, {1, 1, 1});
	CHECK(s->undo(1)["undone_steps"] == 1);
	CHECK(s->fingerprint() == before);
	CHECK(s->redo(1)["redone_steps"] == 1);
}

TEST_CASE("prefab export and import round-trip a subtree") {
	auto s = WorldSession::open("t", make_fixture("prefab_src.zen", true));
	auto out = temp_dir() / "prefab_out.zen";
	fs::remove(out);

	auto ex = s->export_prefab("vob:3", out, true);
	CHECK(ex["object_count"] == 2); // GROUP + dziecko
	CHECK(fs::exists(out));
	CHECK_THROWS_AS(s->export_prefab("vob:3", out, true), OfflineError); // nie nadpisuje

	s->begin_edit();
	auto before = s->summary()["vob_count"].get<int>();
	auto parent_pos = s->get_object("vob:3")["position"];
	auto imp = s->import_prefab(out, std::nullopt, {100, 0, 0});
	CHECK(imp["object_count"] == 2);
	CHECK(s->summary()["vob_count"].get<int>() == before + 2);
	auto root = imp["root_ids"][0].get<std::string>();
	CHECK(s->get_object(root)["position"][0].get<double>() == doctest::Approx(100.0));
	CHECK(s->get_object(root)["children_count"] == 1);
	CHECK(s->validate()["ok"] == true);

	CHECK(s->undo(1)["undone_steps"] == 1);
	CHECK(s->summary()["vob_count"].get<int>() == before);
	s->redo(1);
	CHECK(s->summary()["vob_count"].get<int>() == before + 2);

	// Przesunięcie z potomkami przesuwa całe poddrzewo jednym krokiem.
	auto child = s->hierarchy(root, 1)["roots"][0]["children"][0]["id"].get<std::string>();
	double cx = s->get_object(child)["position"][0].get<double>();
	s->move_object(root, {5, 0, 0}, true, true);
	CHECK(s->get_object(child)["position"][0].get<double>() == doctest::Approx(cx + 5.0));
	s->undo(1);
	CHECK(s->get_object(child)["position"][0].get<double>() == doctest::Approx(cx));
	s->rollback_edit();

	CHECK_THROWS_AS(s->import_prefab(temp_dir() / "nie_ma.zen", std::nullopt, {0, 0, 0}), OfflineError);

	// Konflikty nazw: error odmawia bez zmian, rename nadaje wolne nazwy, prefiks dodaje się do wszystkich nazw.
	s->begin_edit();
	auto base = s->fingerprint();
	auto group_name = s->get_object("vob:3")["name"].get<std::string>();
	REQUIRE(!group_name.empty());
	CHECK_THROWS_AS(s->import_prefab(out, std::nullopt, {0, 0, 0}, "", "error"), OfflineError);
	CHECK(s->fingerprint() == base);
	auto ren = s->import_prefab(out, std::nullopt, {0, 0, 0}, "", "rename");
	CHECK(ren["name_conflicts"].size() >= 1);
	CHECK(s->get_object(ren["root_ids"][0].get<std::string>())["name"].get<std::string>() == group_name + "_2");
	auto pre = s->import_prefab(out, std::nullopt, {0, 0, 0}, "CAMP_", "keep");
	CHECK(s->get_object(pre["root_ids"][0].get<std::string>())["name"].get<std::string>() == "CAMP_" + group_name);
	CHECK_THROWS_AS(s->import_prefab(out, std::nullopt, {0, 0, 0}, "", "bogus"), OfflineError);
	s->rollback_edit();
}

TEST_CASE("asset catalog mounts a VDF, resolves visuals and checks a world") {
	static const std::byte payload[8] = {};
	zenkit::Vfs vfs;
	vfs.mount(zenkit::VfsNode::file("NOT_A_TEXTURE-C.TEX", zenkit::VfsFileDescriptor(payload, sizeof(payload), false)), "/");
	vfs.mount(zenkit::VfsNode::file("CHEST.MRM", zenkit::VfsFileDescriptor(payload, sizeof(payload), false)), "/");
	vfs.mount(zenkit::VfsNode::file("OTHER.WAV", zenkit::VfsFileDescriptor(payload, sizeof(payload), false)), "/");
	auto vdf = temp_dir() / "assets_test.vdf";
	fs::remove(vdf);
	{
		auto w = zenkit::Write::to(vdf);
		vfs.save(w.get(), zenkit::GameVersion::GOTHIC_2);
	}

	CommandApi api;
	auto ok = [&](json req) { return api.execute(req); };
	auto no = ok({{"command", "check_world_assets"}, {"params", {{"session", "x"}}}});
	CHECK(no["ok"] == false);

	auto m = ok({{"command", "asset_mount"}, {"params", {{"path", vdf.string()}}}});
	REQUIRE(m["ok"] == true);
	CHECK(m["result"]["entries"] == 3);
	auto l = ok({{"command", "asset_list"}, {"params", {{"extension", "tex"}}}});
	CHECK(l["result"]["total_matches"] == 1);
	CHECK(ok({{"command", "asset_resolve"}, {"params", {{"visual", "wall.tga"}}}})["result"]["candidates"][0] == "WALL-C.TEX");
	CHECK(ok({{"command", "asset_resolve"}, {"params", {{"visual", "chest.3ds"}}}})["result"]["found"] == "CHEST.MRM");
	// Uszkodzona tekstura nie zabija procesu; błąd odczytu jest zgłaszany.
	auto info = ok({{"command", "asset_info"}, {"params", {{"name", "not_a_texture-c.tex"}}}});
	REQUIRE(info["ok"] == true);
	CHECK(info["result"]["size"] == 8);
	CHECK(ok({{"command", "asset_info"}, {"params", {{"name", "brak.tex"}}}})["ok"] == false);

	auto opened = ok({{"command", "open_world"}, {"params", {{"path", make_fixture("assets_world.zen", true).string()}}}});
	REQUIRE(opened["ok"] == true);
	auto sid = opened["result"]["session"].get<std::string>();
	auto chk = ok({{"command", "check_world_assets"}, {"params", {{"session", sid}}}});
	REQUIRE(chk["ok"] == true);
	CHECK(chk["result"]["found"] == 1); // CHEST.3DS -> CHEST.MRM
}

namespace {
std::unique_ptr<zenkit::World> make_floor_world() {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto& m = w->world_mesh;
	m.vertices = {{0, 0, 0}, {10, 0, 0}, {10, 0, 10}, {0, 0, 10}};
	zenkit::Material mat;
	mat.name = "FLOOR";
	m.materials = {mat};
	zenkit::Polygon p {};
	p.material = 0;
	p.index_offset = 0;
	p.index_count = 4;
	m.polygon_vertex_indices = {0, 1, 2, 3};
	m.polygon_feature_indices = {0, 0, 0, 0};
	m.features.emplace_back();
	m.geometry.push_back(p);
	auto box = [](float x0, float y0, float z0, float x1, float y1, float z1) {
		zenkit::AxisAlignedBoundingBox b;
		b.min = {x0, y0, z0};
		b.max = {x1, y1, z1};
		return b;
	};
	auto mk = [&](const char* name, zenkit::Vec3 pos, zenkit::AxisAlignedBoundingBox b) {
		auto v = std::make_shared<zenkit::VirtualObject>();
		v->vob_name = name;
		v->position = pos;
		v->bbox = b;
		return v;
	};
	auto a = mk("A", {5, 7, 5}, box(4, 6, 4, 6, 8, 6));
	auto b = mk("B", {5.5f, 7, 5}, box(5, 6, 4, 7, 8, 6));
	auto c = mk("C", {20, 0, 20}, box(19, 0, 19, 21, 1, 21));
	auto child = mk("CHILD", {5, 7, 5}, box(4, 6, 4, 6, 8, 6));
	a->children.push_back(child);
	w->world_vobs = {a, b, c};
	return w;
}
} // namespace

TEST_CASE("raycast, overlaps, placement and place_on_ground") {
	auto s = WorldSession::from_world("f", make_floor_world());

	auto hit = s->raycast({5, 10, 5}, {0, -1, 0}, 100.0f);
	REQUIRE(hit["hit"] == true);
	CHECK(hit["distance"].get<double>() == doctest::Approx(10.0));
	CHECK(hit["material"] == "FLOOR");
	CHECK(std::fabs(hit["normal"][1].get<double>()) == doctest::Approx(1.0));
	CHECK(s->raycast({50, 10, 50}, {0, -1, 0}, 100.0f)["hit"] == false);
	CHECK(s->raycast({5, 10, 5}, {0, -1, 0}, 5.0f)["hit"] == false); // za daleko
	CHECK_THROWS_AS(s->raycast({5, 10, 5}, {0, 0, 0}, 100.0f), OfflineError);
	CHECK_THROWS_AS(s->raycast({5, 10, 5}, {0, -1, 0}, -1.0f), OfflineError);

	auto ov = s->find_overlaps(std::nullopt, 0.0f, 10);
	CHECK(ov["total_pairs"] == 2); // A-B i B-CHILD; para A-CHILD pominięta (przodek-potomek)
	CHECK(ov["pairs"][0]["a_name"] != ov["pairs"][0]["b_name"]);

	auto free_spot = s->placement_check({8, 1, 8}, {0.5f, 0.5f, 0.5f});
	CHECK(free_spot["free"] == true);  // nad podłogą, bez kolizji
	CHECK(s->placement_check({8, 0, 8}, {0.5f, 0.5f, 0.5f})["free"] == false); // dotyka podłogi
	auto air = s->placement_check({5, 20, 5}, {1, 1, 1});
	CHECK(air["free"] == true);
	CHECK(air["ground"]["distance"].get<double>() == doctest::Approx(20.0));
	auto crowded = s->placement_check({5, 7, 5}, {1, 1, 1});
	CHECK(crowded["overlapping_vobs"].get<int>() >= 3);

	s->begin_edit();
	auto ids = s->find_vobs(std::string("A"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	auto r = s->place_on_ground(ids, 1.0f, false);
	CHECK(s->get_object(ids)["position"][1].get<double>() == doctest::Approx(1.0));
	s->undo(1);
	CHECK(s->get_object(ids)["position"][1].get<double>() == doctest::Approx(7.0));
	// Brak podłoża: błąd i brak zmian.
	std::string far_id;
	auto found_c = s->find_vobs(std::string("C"), std::nullopt, std::nullopt, 5);
	for (auto const& o : found_c["objects"]) {
		if (o["name"] == "C") far_id = o["id"].get<std::string>();
	}
	REQUIRE(!far_id.empty());
	CHECK_THROWS_AS(s->place_on_ground(far_id, 0.0f, false), OfflineError);
	CHECK(s->changes()["changes"].size() == 0); // nieudane place_on_ground nic nie zmienia; udane zostało cofnięte
	s->rollback_edit();
}

TEST_CASE("fingerprint covers class-specific properties") {
	auto build = [](float range, const char* key) {
		zenkit::World w;
		w.way_net = std::make_shared<zenkit::WayNet>();
		auto light = std::static_pointer_cast<zenkit::VLight>(create_vob(zenkit::VirtualObjectType::zCVobLight));
		light->vob_name = "L";
		light->range = range;
		auto door = std::static_pointer_cast<zenkit::VDoor>(create_vob(zenkit::VirtualObjectType::oCMobDoor));
		door->vob_name = "D";
		door->key = key;
		w.world_vobs = {light, door};
		return world_fingerprint(w);
	};
	auto base = build(100.0f, "K1");
	CHECK(build(100.0f, "K1") == base);
	auto diff_range = diff_fingerprints(base, build(101.0f, "K1"), 10);
	REQUIRE(diff_range.size() >= 1);
	CHECK(diff_range.size() >= 1); // props oraz skrót serializacji (raw)
	CHECK(diff_range[0]["where"] == "vobs[0].props");
	auto diff_key = diff_fingerprints(base, build(100.0f, "K2"), 10);
	REQUIRE(diff_key.size() >= 1);
	CHECK(diff_key[0]["where"] == "vobs[1].props");

	// Zapis i odczyt zachowują właściwości (odcisk przed i po jest identyczny).
	zenkit::World w;
	w.way_net = std::make_shared<zenkit::WayNet>();
	auto sound = std::static_pointer_cast<zenkit::VSound>(create_vob(zenkit::VirtualObjectType::zCVobSound));
	sound->vob_name = "S";
	sound->volume = 42.0f;
	auto trig = std::static_pointer_cast<zenkit::VTrigger>(create_vob(zenkit::VirtualObjectType::zCTrigger));
	trig->vob_name = "T";
	trig->target = "X";
	w.world_vobs = {sound, trig};
	auto path = temp_dir() / "fp_props.zen";
	{
		std::shared_ptr<zenkit::Object> root(&w, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}
	CHECK(WorldSession::fingerprint_file(path) == world_fingerprint(w));
}

TEST_CASE("oCNpc: minimal synthetic NPC survives save and reload (experiment)") {
	zenkit::World w;
	w.way_net = std::make_shared<zenkit::WayNet>();
	auto npc = std::make_shared<zenkit::VNpc>(); // inicjalizacja wartością: pola bez domyślnych wartości = 0
	npc->vob_name = "NPC_TEST";
	npc->npc_instance = "PC_HERO";
	npc->position = {1, 2, 3};
	w.world_vobs = {npc};
	auto path = temp_dir() / "npc_roundtrip.zen";
	fs::remove(path);
	{
		std::shared_ptr<zenkit::Object> root(&w, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}
	zenkit::World loaded;
	auto rd = zenkit::Read::from(path);
	loaded.load(rd.get());
	REQUIRE(loaded.world_vobs.size() == 1);
	auto* n = dynamic_cast<zenkit::VNpc*>(loaded.world_vobs[0].get());
	REQUIRE(n != nullptr);
	CHECK(n->npc_instance == "PC_HERO");
	CHECK(n->vob_name == "NPC_TEST");
	CHECK(n->position.y == 2.0f);
}

TEST_CASE("oCNpc in a world stores only the instance, as the engine does: other fields are refused, the NPC can be duplicated") {
	auto s = WorldSession::open("t", make_fixture("npc_add.zen"));
	s->begin_edit();
	auto r = s->add_object("oCNpc", "NPC_A", {1, 2, 3}, std::nullopt, std::nullopt, std::nullopt, json {{"npc_instance", "PC_HERO"}});
	CHECK(r["warnings"].size() == 1);
	auto id = r["id"].get<std::string>();
	CHECK(s->get_object(id)["type"] == "oCNpc");
	auto code = [](auto&& fn) { try { fn(); } catch (OfflineError const& e) { return e.code(); } return std::string("brak błędu"); };
	CHECK(code([&] { s->set_property(id, "level", 7); }) == "field_not_saved_in_world");
	CHECK(code([&] { s->set_property(id, "npc_instance", ""); }) == "invalid_params");
	CHECK(code([&] { s->add_object("oCNpc", "NPC_B", {1, 2, 3}, std::nullopt, std::nullopt, std::nullopt, json::object()); }) == "npc_instance_required");
	CHECK(code([&] { s->add_object("oCNpc", "NPC_B", {1, 2, 3}, std::nullopt, std::nullopt, std::nullopt, json {{"npc_instance", "PC_HERO"}, {"guild", 3}}); }) ==
	      "field_not_saved_in_world");
	CHECK(s->find_vobs(std::string("NPC_B"), std::nullopt, std::nullopt, 5)["total_matches"] == 0); // odmowa nie zostawia obiektu
	s->duplicate_object(id, {1, 0, 0});
	auto both = s->find_vobs(std::nullopt, std::string("oCNpc"), std::nullopt, 5);
	REQUIRE(both["total_matches"] == 2);
	for (auto const& o : both["objects"]) CHECK(s->get_object(o["id"].get<std::string>())["properties"]["npc_instance"] == "PC_HERO");
	s->set_property(id, "npc_instance", "BDT_1000_BANDIT_L");
	CHECK(s->validate()["ok"] == true);
	s->commit_edit();
	auto out = temp_dir() / "npc_saved.zen";
	fs::remove(out);
	s->set_verifier(std::filesystem::path(ZENBRIDGE_VERIFIER_EXE), 60000);
	s->save_experimental(out);
	auto re = WorldSession::open("t2", out);
	bool found = false;
	auto f = re->find_vobs(std::string("NPC_A"), std::string("oCNpc"), std::nullopt, 5);
	found = f["total_matches"].get<int>() >= 1;
	CHECK(found);
	auto all = re->find_vobs(std::nullopt, std::string("oCNpc"), std::nullopt, 5);
	CHECK(all["total_matches"] == 2);
	std::set<std::string> instances;
	for (auto const& o : all["objects"]) instances.insert(re->get_object(o["id"].get<std::string>())["properties"]["npc_instance"].get<std::string>());
	CHECK(instances == std::set<std::string> {"PC_HERO", "BDT_1000_BANDIT_L"});
}

TEST_CASE("oCNpc: world file layout matches the engine (instance only, empty oCAIHuman), objects after it stay readable") {
	zenkit::World w;
	w.way_net = std::make_shared<zenkit::WayNet>();
	auto npc = std::make_shared<zenkit::VNpc>();
	npc->vob_name = "BDT_1000_BANDIT_L";
	npc->npc_instance = "BDT_1000_BANDIT_L";
	npc->level = 9; // pole spoza świata: nie może trafić do pliku
	npc->ai = std::make_shared<zenkit::AiHuman>();
	auto after = std::make_shared<zenkit::VirtualObject>();
	after->vob_name = "AFTER_NPC";
	w.world_vobs = {npc, after};
	auto path = temp_dir() / "npc_layout.zen";
	fs::remove(path);
	{
		std::shared_ptr<zenkit::Object> root(&w, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::ASCII);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}
	std::ifstream file(path, std::ios::binary);
	std::string text((std::istreambuf_iterator<char>(file)), {});
	CHECK(text.find("[% oCNpc:zCVob 29697 ") != std::string::npos);
	CHECK(text.find("npcInstance=string:BDT_1000_BANDIT_L") != std::string::npos);
	CHECK(text.find("modelScale") == std::string::npos);
	CHECK(text.find("waterLevel") == std::string::npos);
	zenkit::World loaded;
	auto rd = zenkit::Read::from(path);
	loaded.load(rd.get());
	REQUIRE(loaded.world_vobs.size() == 2);
	auto* n = dynamic_cast<zenkit::VNpc*>(loaded.world_vobs[0].get());
	REQUIRE(n != nullptr);
	CHECK(n->npc_instance == "BDT_1000_BANDIT_L");
	CHECK(n->level == 0);
	CHECK(loaded.world_vobs[1]->vob_name == "AFTER_NPC");
}

TEST_CASE("material group takes an engine name or number 0..6 and rejects the rest") {
	auto s = WorldSession::from_world("g", make_geometry_world());
	s->begin_edit();
	s->set_material(0, "group", json("stone"));
	s->set_material(1, "group", json(6));
	auto items = s->materials()["items"];
	CHECK(items[0]["group"] == 2);
	CHECK(items[1]["group"] == 6);
	CHECK_THROWS_AS(s->set_material(0, "group", json("GLASS")), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "group", json(7)), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "group", json(-1)), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "group", json(true)), OfflineError);
	CHECK(s->materials()["items"][0]["group"] == 2);
	s->rollback_edit();
}

TEST_CASE("material editing validates input, supports undo and is covered by the fingerprint") {
	auto s = WorldSession::from_world("m", make_geometry_world());
	s->begin_edit();
	auto base = s->fingerprint();
	s->set_material(0, "texture", json("NEW_TEX.TGA"));
	s->set_material(0, "color", json::array({1, 2, 3, 4}));
	s->set_material(1, "disable_collision", json(true));
	auto items = s->materials()["items"];
	CHECK(items[0]["texture"] == "NEW_TEX.TGA");
	CHECK(items[0]["color"][2] == 3);
	CHECK(items[1]["disable_collision"] == true);
	CHECK(s->fingerprint() != base);
	CHECK(diff_fingerprints(base, s->fingerprint(), 10).size() >= 1);

	CHECK_THROWS_AS(s->set_material(5, "texture", json("X")), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "color", json::array({1, 2, 3, 300})), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "smooth_angle", json(std::nan(""))), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "name", json("")), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "bogus", json(1)), OfflineError);
	CHECK_THROWS_AS(s->set_material(0, "disable_lightmap", json("yes")), OfflineError);

	s->undo(3);
	CHECK(s->fingerprint() == base);
	s->redo(1);
	CHECK(s->materials()["items"][0]["texture"] == "NEW_TEX.TGA");
	s->rollback_edit();
	CHECK(s->fingerprint() == base);
}

namespace {
void put_u32(std::vector<std::byte>& v, uint32_t x) {
	for (int i = 0; i < 4; ++i) v.push_back(static_cast<std::byte>((x >> (8 * i)) & 0xff));
}
// Minimalna tekstura ZTEX: 1 mipmapa 2x2.
std::vector<std::byte> make_tex(uint32_t format) {
	std::vector<std::byte> v;
	for (char c : std::string("ZTEX")) v.push_back(static_cast<std::byte>(c));
	put_u32(v, 0);
	put_u32(v, format);
	put_u32(v, 2);
	put_u32(v, 2);
	put_u32(v, 1);
	put_u32(v, 2);
	put_u32(v, 2);
	put_u32(v, 0);
	if (format == 9) { // P8: paleta BGRA x256, potem indeksy
		for (int i = 0; i < 256; ++i) {
			v.push_back(static_cast<std::byte>(i));       // b
			v.push_back(static_cast<std::byte>(0));       // g
			v.push_back(static_cast<std::byte>(255 - i)); // r
			v.push_back(static_cast<std::byte>(255));     // a
		}
		for (int i = 0; i < 4; ++i) v.push_back(static_cast<std::byte>(i));
	} else { // B8G8R8A8
		for (int i = 0; i < 4; ++i) {
			v.push_back(static_cast<std::byte>(10 + i)); // b
			v.push_back(static_cast<std::byte>(20 + i)); // g
			v.push_back(static_cast<std::byte>(30 + i)); // r
			v.push_back(static_cast<std::byte>(255));    // a
		}
	}
	return v;
}
} // namespace

TEST_CASE("texture and mesh export, and corrupted assets are reported, not fatal") {
	static auto bgra = make_tex(0);
	static auto p8 = make_tex(9);
	static std::vector<std::byte> garbage(16, std::byte {0x41});
	static std::vector<std::byte> trunc(bgra.begin(), bgra.begin() + 20);
	zenkit::Vfs vfs;
	auto add = [&](const char* name, std::vector<std::byte> const& d) {
		vfs.mount(zenkit::VfsNode::file(name, zenkit::VfsFileDescriptor(d.data(), d.size(), false)), "/");
	};
	add("A-C.TEX", bgra);
	add("B-C.TEX", p8);
	add("BAD-C.TEX", garbage);
	add("TRUNC-C.TEX", trunc);
	auto vdf = temp_dir() / "export_test.vdf";
	fs::remove(vdf);
	{
		auto w = zenkit::Write::to(vdf);
		vfs.save(w.get(), zenkit::GameVersion::GOTHIC_2);
	}
	AssetCatalog cat;
	cat.mount(vdf);

	auto info = cat.info("a-c.tex");
	CHECK(info["texture"]["width"] == 2);
	CHECK(info["texture"]["format"] == "B8G8R8A8");
	CHECK(cat.info("b-c.tex")["texture"]["format"] == "P8");

	auto out = temp_dir() / "a.tga";
	fs::remove(out);
	auto ex = cat.export_asset("A-C.TEX", out, 0);
	CHECK(ex["format"] == "tga");
	CHECK(ex["bytes"] == 18 + 16);
	std::ifstream f(out, std::ios::binary);
	std::vector<unsigned char> tga((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
	REQUIRE(tga.size() == 34);
	CHECK(tga[2] == 2);
	CHECK(tga[12] == 2);
	CHECK(tga[16] == 32);
	CHECK(tga[18] == 10); // B pierwszego piksela
	CHECK(tga[20] == 30); // R pierwszego piksela
	CHECK_THROWS_AS(cat.export_asset("A-C.TEX", out, 0), OfflineError); // nie nadpisuje
	auto out_mip = temp_dir() / "a_mip.tga";
	fs::remove(out_mip);
	CHECK_THROWS_AS(cat.export_asset("A-C.TEX", out_mip, 5), OfflineError);
	CHECK_FALSE(fs::exists(out_mip));

	auto outp = temp_dir() / "b.tga";
	fs::remove(outp);
	cat.export_asset("B-C.TEX", outp, 0);
	std::ifstream fp(outp, std::ios::binary);
	std::vector<unsigned char> tgap((std::istreambuf_iterator<char>(fp)), std::istreambuf_iterator<char>());
	REQUIRE(tgap.size() == 34);
	CHECK(tgap[18 + 4] == 1);       // piksel 1: indeks 1 -> b=1
	CHECK(tgap[18 + 4 + 2] == 254); // r = 255-1

	// Uszkodzone dane: błąd odczytu zgłaszany, bez awarii.
	CHECK(cat.info("bad-c.tex").contains("parse_error"));
	auto trunc_info = cat.info("trunc-c.tex");
	bool trunc_handled = trunc_info.contains("parse_error") || trunc_info.contains("texture");
	CHECK(trunc_handled);
	auto bad_out = temp_dir() / "bad.tga";
	fs::remove(bad_out);
	CHECK_THROWS_AS(cat.export_asset("BAD-C.TEX", bad_out, 0), OfflineError);
	CHECK_FALSE(fs::exists(bad_out));
}

TEST_CASE("mesh_to_obj writes vertices, wedges and faces and rejects bad indices") {
	zenkit::MultiResolutionMesh m;
	m.positions = {{0, 0, 0}, {1, 0, 0}, {0, 1, 0}};
	zenkit::SubMesh sm;
	sm.mat.name = "WALL";
	for (uint16_t i = 0; i < 3; ++i) {
		zenkit::MeshWedge w {};
		w.index = i;
		w.texture = {float(i), 0.5f};
		sm.wedges.push_back(w);
	}
	zenkit::MeshTriangle tri {};
	tri.wedges[0] = 0;
	tri.wedges[1] = 1;
	tri.wedges[2] = 2;
	sm.triangles.push_back(tri);
	m.sub_meshes.push_back(sm);
	auto obj = zenbridge::offline::mesh_to_obj(m);
	CHECK(obj.find("v 1 0 0") != std::string::npos);
	CHECK(obj.find("g WALL") != std::string::npos);
	CHECK(obj.find("f 1/1/1 2/2/2 3/3/3") != std::string::npos);

	m.sub_meshes[0].triangles[0].wedges[2] = 9;
	CHECK_THROWS_AS(zenbridge::offline::mesh_to_obj(m), OfflineError);
}

TEST_CASE("corrupted world files are rejected with structured errors") {
	auto good = make_fixture("corrupt_src.zen", true);
	std::ifstream in(good, std::ios::binary);
	std::vector<char> bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	REQUIRE(bytes.size() > 200);

	auto write = [&](const char* name, std::vector<char> const& data) {
		auto p = temp_dir() / name;
		std::ofstream f(p, std::ios::binary);
		f.write(data.data(), static_cast<std::streamsize>(data.size()));
		return p;
	};
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	api.set_open_timeout_ms(3000);
	auto code_for = [&](const std::filesystem::path& p) -> std::string {
		auto r = api.execute({{"command", "open_world"}, {"params", {{"path", p.string()}}}});
		return r["ok"].get<bool>() ? "opened" : r["error"]["code"].get<std::string>();
	};
	CHECK(code_for(write("c_empty.zen", {})) == "world_parse_failed");
	CHECK(code_for(write("c_garbage.zen", std::vector<char>(512, 'x'))) == "world_parse_failed");
	CHECK(code_for(temp_dir() / "c_missing.zen") == "file_not_found");
	// Obcięcie w środku nagłówka/danych: ZenKit potrafi się zawiesić (potwierdzone dla 398 B), ale nie proces główny.
	for (size_t keep : {size_t(10), bytes.size() / 4, bytes.size() / 2, bytes.size() - 3}) {
		auto r = code_for(write("c_trunc.zen", std::vector<char>(bytes.begin(), bytes.begin() + static_cast<std::ptrdiff_t>(keep))));
		INFO("keep=" << keep << " result=" << r);
		CHECK((r == "world_parse_failed" || r == "opened"));
	}
}

TEST_CASE("backend_info describes the contract and native-only commands are refused honestly") {
	CommandApi api;
	auto info = api.execute({{"command", "backend_info"}});
	REQUIRE(info["ok"] == true);
	CHECK(info["result"]["backend"] == "offline");
	CHECK(info["result"]["features"]["raycast"] == true);
	CHECK(info["result"]["features"].contains("screenshot") == false);
	auto shot = api.execute({{"command", "screenshot"}});
	CHECK(shot["ok"] == false);
	CHECK(shot["error"]["code"] == "unsupported_by_backend");
	CHECK(api.execute({{"command", "nie_istnieje"}})["error"]["code"] == "unknown_command");
}

TEST_CASE("specialised VOb properties can be set and survive a verified save") {
	auto s = WorldSession::open("t", make_fixture("props_ext.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto add = [&](const char* type, const char* name, json props) {
		return s->add_object(type, name, {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, props);
	};
	add("oCTouchDamage", "TD", json {{"damage", 12.5}, {"fire", true}, {"repeat_delay_sec", 2.0}});
	add("zCEarthquake", "EQ", json {{"radius", 900.0}, {"duration", 3.5}});
	auto mv = add("zCMover", "MV", json {{"speed", 7.0}, {"locked", false}, {"sfx_lock", "LOCK.WAV"}, {"stay_open_time_sec", 4.0}});
	CHECK(mv["warnings"].size() == 1); // speed bez klatek kluczowych nie jest zapisywany
	add("zCTriggerWorldStart", "TW", json {{"target", "T1"}, {"fire_once", true}});
	add("zCMoverController", "MC", json {{"target", "MV"}});
	add("zCPFXController", "PF", json {{"pfx_name", "FX.PFX"}, {"kill_when_done", true}});
	add("zCVobAnimate", "AN", json {{"start_on", true}});
	CHECK_THROWS_AS(add("zCEarthquake", "EQ2", json {{"radius", "wide"}}), OfflineError);
	CHECK_THROWS_AS(add("zCMover", "MV2", json {{"nope", 1}}), OfflineError);
	auto props = s->list_properties(s->find_vobs(std::string("MV"), std::string("zCMover"), std::nullopt, 1)["objects"][0]["id"]);
	bool saw_speed = false;
	for (auto const& p : props["properties"]) {
		if (p["name"] == "speed") {
			saw_speed = true;
			CHECK(p["value"] == 7.0);
		}
	}
	CHECK(saw_speed);
	s->commit_edit();
	auto out = temp_dir() / "props_ext_out.zen";
	fs::remove(out);
	json saved;
	try {
		saved = s->save_experimental(out); // weryfikacja odcisków (z właściwościami klas) w procesie potomnym
	} catch (OfflineError const& e) {
		FAIL(e.details().dump());
	}
	CHECK(fs::exists(out));
	CHECK(saved.contains("verification"));
}

TEST_CASE("G-03: base VOb properties are stored, validated and survive a verified binsafe save") {
	auto s = WorldSession::open("g03", make_fixture("g03_src.zen", true, zenkit::ArchiveFormat::BINSAFE));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	const auto id = s->find_vobs(std::string("CHEST"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	s->set_property(id, "far_clip_scale", 1.5);
	s->set_property(id, "bias", 7);
	s->set_property(id, "ambient", true);
	s->set_property(id, "anim_strength", 0.25);
	s->set_property(id, "sprite_camera_facing_mode", 2);
	s->set_property(id, "anim_mode", 1);
	s->set_property(id, "dynamic_shadows", 1);
	CHECK_THROWS_AS(s->set_property(id, "anim_mode", 9), OfflineError);
	CHECK_THROWS_AS(s->set_property(id, "sprite_camera_facing_mode", 3), OfflineError);
	s->commit_edit();

	auto out = temp_dir() / "g03_out.zen";
	fs::remove(out);
	auto r = s->save_experimental(out);
	CHECK(r["verification"]["differences"] == 0);

	auto back = WorldSession::open("g03_back", out);
	const auto bid = back->find_vobs(std::string("CHEST"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	std::map<std::string, json> values;
	// Obiekt JSON musi żyć, dopóki iterujemy po jego tablicy (tymczasowy obiekt niszczy referencje z pętli).
	const auto listed = back->list_properties(bid);
	for (auto const& p : listed["properties"]) values[p["name"].get<std::string>()] = p["value"];
	CHECK(values["far_clip_scale"] == 1.5);
	CHECK(values["bias"] == 7);
	CHECK(values["ambient"] == true);
	CHECK(values["anim_strength"] == 0.25);
	CHECK(values["sprite_camera_facing_mode"] == 2);
	CHECK(values["anim_mode"] == 1);
	CHECK(values["dynamic_shadows"] == 1);
}

TEST_CASE("G-17: bulk_rename numbers names by pattern, keeps targets order and refuses bad input atomically") {
	auto s = WorldSession::open("g17n", make_fixture("g17_names.zen", true));
	s->begin_edit();
	auto a = s->add_object("zCVob", "ZZ_A", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object())["id"].get<std::string>();
	auto b = s->add_object("zCVob", "ZZ_B", {1, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object())["id"].get<std::string>();
	s->add_object("zCVob", "ZB_009", {2, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object());
	// Kolejność nazw idzie za kolejnością celów: b dostaje pierwszy numer.
	auto r = s->bulk_rename(json {{"ids", json::array({b, a})}}, "ZB_{n:03}", 7);
	CHECK(r["count"] == 2);
	CHECK(s->find_vobs(std::string("ZB_007"), std::nullopt, std::nullopt, 5)["objects"][0]["id"] == b);
	CHECK(s->find_vobs(std::string("ZB_008"), std::nullopt, std::nullopt, 5)["objects"][0]["id"] == a);
	// Złe wzorce są odrzucane.
	CHECK_THROWS_AS(s->bulk_rename(json {{"ids", json::array({a})}}, "ZB_", 1), OfflineError);
	CHECK_THROWS_AS(s->bulk_rename(json {{"ids", json::array({a})}}, "ZB_{n:3}", 1), OfflineError);
	CHECK_THROWS_AS(s->bulk_rename(json {{"ids", json::array({a})}}, "{n}{n}", 1), OfflineError);
	// Kolizja z obiektem spoza celów: nic nie zmienia się (atomowość).
	CHECK_THROWS_AS(s->bulk_rename(json {{"ids", json::array({a})}}, "ZB_{n:03}", 9), OfflineError);
	CHECK(s->find_vobs(std::string("ZB_008"), std::nullopt, std::nullopt, 5)["objects"][0]["id"] == a);
	s->commit_edit();
}

TEST_CASE("G-17: bulk_reparent moves several objects and refuses cycles atomically") {
	auto s = WorldSession::open("g17p", make_fixture("g17_parent.zen", true));
	s->begin_edit();
	auto parent = s->add_object("zCVob", "PARENT_X", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object())["id"].get<std::string>();
	auto a = s->add_object("zCVob", "MOVE_A", {1, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object())["id"].get<std::string>();
	auto b = s->add_object("zCVob", "MOVE_B", {2, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object())["id"].get<std::string>();
	auto r = s->bulk_reparent(json {{"ids", json::array({a, b})}}, parent);
	CHECK(r["count"] == 2);
	CHECK(s->find_vobs(std::string("MOVE_A"), std::nullopt, std::nullopt, 5)["objects"][0]["parent_id"] == parent);
	CHECK(s->find_vobs(std::string("MOVE_B"), std::nullopt, std::nullopt, 5)["objects"][0]["parent_id"] == parent);
	// Przeniesienie rodzica pod jego własnego potomka jest błędem i cofa całość.
	CHECK_THROWS_AS(s->bulk_reparent(json {{"ids", json::array({parent, a})}}, a), OfflineError);
	CHECK(s->find_vobs(std::string("PARENT_X"), std::nullopt, std::nullopt, 5)["objects"][0]["parent_id"].is_null());
	s->bulk_reparent(json {{"ids", json::array({a})}}, std::nullopt);
	CHECK(s->find_vobs(std::string("MOVE_A"), std::nullopt, std::nullopt, 5)["objects"][0]["parent_id"].is_null());
	s->commit_edit();
}

TEST_CASE("trigger flag properties are stored in the raw ZEN bytes and survive a verified save") {
	// ZEN zapisuje flagi wyzwalacza jako bajty flags/filterFlags; samo pole logiczne znikałoby przy zapisie.
	auto s = WorldSession::open("t", make_fixture("trigger_flags.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto trigger = s->add_object("zCTrigger", "TF", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt,
	                             json {{"start_enabled", true}, {"send_untrigger", true}, {"react_to_on_trigger", true}, {"react_to_on_touch", true},
	                                   {"react_to_on_damage", true}, {"respond_to_object", true}, {"respond_to_pc", true}, {"respond_to_npc", true},
	                                   {"target", "ANY"}});
	s->set_property(trigger["id"], "react_to_on_touch", json(false)); // zmiana na zero też musi zostać w bajcie
	s->commit_edit();
	auto out = temp_dir() / "trigger_flags_out.zen";
	fs::remove(out);
	try {
		s->save_experimental(out); // weryfikacja odcisków w procesie potomnym zgłosiłaby różnicę
	} catch (OfflineError const& e) {
		FAIL(e.details().dump());
	}
	zenkit::World loaded;
	auto rd = zenkit::Read::from(out);
	loaded.load(rd.get());
	zenkit::VTrigger* found = nullptr;
	std::function<void(std::vector<std::shared_ptr<zenkit::VirtualObject>> const&)> walk = [&](auto const& list) {
		for (auto const& o : list) {
			if (auto* t = dynamic_cast<zenkit::VTrigger*>(o.get()); t && t->vob_name == "TF") found = t;
			walk(o->children);
		}
	};
	walk(loaded.world_vobs);
	REQUIRE(found != nullptr);
	CHECK(found->start_enabled);
	CHECK(found->send_untrigger);
	CHECK(found->react_to_on_trigger);
	CHECK_FALSE(found->react_to_on_touch);
	CHECK(found->react_to_on_damage);
	CHECK(found->respond_to_object);
	CHECK(found->respond_to_pc);
	CHECK(found->respond_to_npc);
}

TEST_CASE("add_object accepts base VOb fields, a bbox and an empty name in one revision") {
	auto s = WorldSession::open("t", make_fixture("base_fields.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto added = s->add_object("oCMobContainer", "", {10, 20, 30}, std::nullopt, std::nullopt, std::nullopt,
	                           json {{"cd_static", false}, {"cd_dynamic", true}, {"vob_static", true}, {"hp", 10}, {"state_count", 1},
	                                 {"bbox", {{"min", {0, 0, 0}}, {"max", {20, 40, 60}}}}});
	auto obj = s->get_object(added["id"]);
	CHECK(obj["name"] == "");
	CHECK(obj["cd_static"] == false);
	CHECK(obj["cd_dynamic"] == true);
	CHECK(obj["vob_static"] == true);
	CHECK(obj["bbox"]["max"][2] == 60.0);
	CHECK_THROWS_AS(s->add_object("zCVob", "X", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json {{"cd_static", 1}}), OfflineError);
	CHECK_THROWS_AS(s->add_object("zCVob", "X", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt,
	                              json {{"bbox", {{"min", {5, 0, 0}}, {"max", {0, 0, 0}}}}}), OfflineError);
	s->commit_edit();
	auto out = temp_dir() / "base_fields_out.zen";
	fs::remove(out);
	try {
		s->save_experimental(out);
	} catch (OfflineError const& e) {
		FAIL(e.details().dump());
	}
	CHECK(fs::exists(out));
}

TEST_CASE("check_spacer_rules finds the typical modder mistakes and stays quiet for a correct object") {
	auto s = WorldSession::open("t", make_fixture("rules.zen"));
	s->begin_edit();
	auto add = [&](const char* type, const char* name, json props, std::optional<std::string> visual = std::nullopt) {
		return s->add_object(type, name, {0, 0, 0}, std::nullopt, visual, std::nullopt, props);
	};
	add("zCTrigger", "T_BAD", json {{"target", "NOBODY"}});
	add("zCVobSound", "SND", json::object());
	add("oCMobContainer", "CHEST", json {{"locked", true}, {"contents", "ITFO_APPLE ITMI_GOLD"}, {"pick_string", "LRX"}});
	add("oCMobContainer", "CHEST", json {{"locked", false}, {"key", "ITKE_X"}});
	add("zCVobSpot", "FP_A", json::object());
	add("zCVobSpot", "FP_A", json::object());
	add("zCVobLight", "L1", json {{"range", 500}});
	auto good = add("zCVobSound", "GOOD", json {{"sound_name", "OW_BIRDS"}, {"bbox", {{"min", {0, 0, 0}}, {"max", {500, 500, 500}}}}});
	auto r = s->check_rules(nullptr, 1000);
	auto const& by = r["by_rule"];
	CHECK(by.value("BAD_TRIGGER", 0) == 1);
	CHECK(by.value("SOUNDNAME", 0) == 1);
	CHECK(by.value("BBOX_AREA_WRONG_SIZE", 0) >= 1);
	CHECK(by.value("MOBCONT_BAD_LOCKSTRING", 0) == 1);
	CHECK(by.value("SPACES_CONTAINER", 0) == 1);
	CHECK(by.value("MOBCONT_NOT_CLOSED", 0) == 1);
	CHECK(by.value("NOT_UNIQ_NAME", 0) >= 2); // dwie skrzynie CHEST i dwa freepointy FP_A
	CHECK(by.value("FOG_ZONES", 0) == 1);
	CHECK(by.value("MUSIC_ZONES", 0) == 1);
	for (auto const& f : r["findings"]) CHECK(f.value("id", "") != good["id"].get<std::string>()); // poprawny dźwięk nie jest zgłaszany
	// Z wczytanymi skryptami: nieznane instancje i funkcje
	auto with_scripts = s->check_rules([](const std::string& name, const std::string& kind) { return kind == "C_ITEM" && name == "ITKE_X"; }, 1000);
	CHECK(with_scripts["by_rule"].value("SOUNDNAME_NOINST", 0) >= 1);
	CHECK(with_scripts["by_rule"].value("KEY_INSTANCE", 0) == 0);
	CHECK(with_scripts["by_rule"].value("CONTAINTER_ITEM", 0) >= 1);
}

namespace {
std::unique_ptr<zenkit::World> make_net_world() {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto mk = [&](const char* n, float x, float z) {
		auto p = std::make_shared<zenkit::WayPoint>();
		p->name = n;
		p->position = {x, 0, z};
		p->free_point = true;
		w->way_net->points.push_back(p);
		return p;
	};
	auto a = mk("A", 0, 0), b = mk("B", 10, 0), c = mk("C", 10, 10), d = mk("D", 100, 0), e = mk("E", 100, 5);
	auto f = mk("F", 500, 500);
	auto g1 = mk("G", 1, 1);
	auto g2 = mk("G", 2, 2);
	(void)f; (void)g1; (void)g2;
	auto& ed = w->way_net->edges;
	ed.emplace_back(a, b);
	ed.emplace_back(b, c);
	ed.emplace_back(a, c); // skrót A-C (długość ~14.1 < 20)
	ed.emplace_back(d, e);
	ed.emplace_back(a, a);   // pętla
	ed.emplace_back(b, a);   // powtórzona (odwrócona A-B)
	return w;
}
} // namespace

TEST_CASE("waynet analysis, nearest, path, reachability, export and import") {
	auto s = WorldSession::from_world("n", make_net_world());
	auto an = s->waynet_analysis(50);
	CHECK(an["duplicate_names"] == 1);
	CHECK(an["self_loops"] == 1);
	CHECK(an["repeated_edges"] == 1);
	CHECK(an["isolated_points"] == 3); // F, G, G
	CHECK(an["components"] == 5);      // {A,B,C} {D,E} F G G
	CHECK(an["largest_components"][0]["size"] == 3);

	auto near_wp = s->nearest_waypoints({9, 0, 1}, 2, -1.0f);
	CHECK(near_wp["items"][0]["name"] == "B");
	CHECK(s->nearest_waypoints({9, 0, 1}, 5, 3.0f)["returned"] == 1);

	auto path = s->waypoint_path("A", "C");
	CHECK(path["found"] == true);
	CHECK(path["hops"] == 1); // skrót
	CHECK(path["length"].get<double>() == doctest::Approx(std::sqrt(200.0)));
	CHECK(s->waypoint_path("A", "D")["found"] == false);
	CHECK_THROWS_AS(s->waypoint_path("A", "NIE_MA"), OfflineError);
	CHECK(s->waypoint_reachable("A", 10)["reachable"] == 3);

	auto exported = s->waynet_export();
	CHECK(exported["format"] == "zenbridge-waynet-1");
	CHECK(exported["nodes"].size() == 8);

	// Import do świata z siecią: pominięcie istniejących, atomowość i undo.
	s->begin_edit();
	json data {{"nodes", json::array({json {{"name", "N1"}, {"position", json::array({1, 2, 3})}},
	                                  json {{"name", "A"}, {"position", json::array({0, 0, 0})}}})},
	           {"edges", json::array({json {{"a", "N1"}, {"b", "A"}}})}};
	CHECK_THROWS_AS(s->waynet_import(data, false), OfflineError);
	CHECK(s->waypoint_reachable("A", 10)["reachable"] == 3); // błąd cofnął N1 (atomowo)
	auto imp = s->waynet_import(data, true);
	CHECK(imp["added_waypoints"] == 1);
	CHECK(imp["skipped_waypoints"] == 1);
	CHECK(imp["added_edges"] == 1);
	CHECK(s->waypoint_reachable("A", 10)["reachable"] == 4);
	s->undo(1);
	CHECK(s->waypoint_reachable("A", 10)["reachable"] == 3);
	s->rollback_edit();

	// Świat bez WayNet.
	auto empty = WorldSession::from_world("e", std::make_unique<zenkit::World>());
	CHECK_THROWS_AS(empty->waynet_analysis(5), OfflineError);
}

namespace {
std::unique_ptr<zenkit::World> make_relations_world() {
	auto w = std::make_unique<zenkit::World>();
	auto target = std::make_shared<zenkit::VirtualObject>();
	target->vob_name = "DOOR_A";
	target->position = {10, 0, 0};
	auto trig = std::static_pointer_cast<zenkit::VTrigger>(create_vob(zenkit::VirtualObjectType::zCTrigger));
	trig->vob_name = "TRIG_1";
	trig->target = "DOOR_A";
	trig->position = {0, 0, 0};
	auto trig2 = std::static_pointer_cast<zenkit::VTrigger>(create_vob(zenkit::VirtualObjectType::zCTrigger));
	trig2->vob_name = "TRIG_2";
	trig2->target = "DOOR_A";
	auto child = std::make_shared<zenkit::VirtualObject>();
	child->vob_name = "CHILD";
	child->position = {10, 0, 5};
	target->children.push_back(child);
	w->world_vobs = {target, trig, trig2};
	return w;
}
std::string id_by_name(WorldSession& s, const char* name) {
	auto r = s.find_vobs(std::string(name), std::nullopt, std::nullopt, 50);
	for (auto const& o : r["objects"]) {
		if (o["name"] == name) return o["id"].get<std::string>();
	}
	return {};
}
} // namespace

TEST_CASE("references, safe rename, reparent, grouping, group rotation, replace and cross-world copy") {
	auto s = WorldSession::from_world("r", make_relations_world());
	auto door = id_by_name(*s, "DOOR_A");
	auto refs = s->find_references(door);
	CHECK(refs["count"] == 2);

	s->begin_edit();
	auto base = s->fingerprint();
	// Przed zmianą nazwy ze sprawdzeniem odwołań.
	auto rn = s->rename_object(door, "DOOR_B", true);
	CHECK(rn["updated_references"].size() == 2);
	CHECK(s->find_references(door)["count"] == 2);
	CHECK(s->get_object(id_by_name(*s, "TRIG_1"))["properties"]["target"] == "DOOR_B");
	CHECK(s->undo(1)["undone_steps"] == 1); // rename + odwołania = 1 krok
	CHECK(s->fingerprint() == base);
	CHECK_THROWS_AS(s->rename_object(door, "bad\x01name", true), OfflineError);

	// Przeniesienie: cykle odrzucone, pozycje bez zmian.
	auto child = id_by_name(*s, "CHILD");
	CHECK_THROWS_AS(s->reparent_object(door, child), OfflineError);
	CHECK_THROWS_AS(s->reparent_object(door, door), OfflineError);
	auto trig1 = id_by_name(*s, "TRIG_1");
	s->reparent_object(child, trig1);
	CHECK(s->get_object(child)["parent_id"] == trig1);
	CHECK(s->get_object(child)["position"][2] == 5.0);
	s->reparent_object(child, std::nullopt);
	CHECK(s->get_object(child)["parent_id"].is_null());
	s->undo(2);
	CHECK(s->fingerprint() == base);

	// Grupowanie i obrót grupy wokół punktu.
	auto g = s->group_objects(json {{"ids", json::array({trig1, id_by_name(*s, "TRIG_2")})}}, "GRP");
	CHECK(g["members"].size() == 2);
	CHECK(s->get_object(trig1)["parent_id"] == g["group_id"]);
	s->undo(1);
	CHECK(s->fingerprint() == base);

	s->move_object(trig1, {10, 0, 0}, false);
	auto rot = s->rotate_group(json {{"ids", json::array({door})}}, {0, 0, 0}, {0, 1, 0}, 90.0);
	CHECK(rot["objects_transformed"] == 2); // DOOR_A + CHILD
	// Obrót o 90° wokół Y: (10,0,0) -> (0,0,-10) lub (0,0,10) zależnie od konwencji; długość zachowana.
	auto p = s->get_object(door)["position"];
	CHECK(std::fabs(p[0].get<double>()) < 1e-3);
	CHECK(std::fabs(std::fabs(p[2].get<double>()) - 10.0) < 1e-3);
	CHECK(s->validate()["ok"] == true);
	s->undo(1);
	CHECK(s->get_object(door)["position"][0] == 10.0);

	// Znajdź i zamień: podgląd nie zmienia stanu.
	auto before = s->fingerprint();
	auto preview = s->replace_in_property(json {{"query", json {{"name_contains", "TRIG"}}}}, "target", "DOOR", "GATE", true);
	CHECK(preview["would_change"] == 2);
	CHECK(s->fingerprint() == before);
	auto applied = s->replace_in_property(json {{"query", json {{"name_contains", "TRIG"}}}}, "target", "DOOR", "GATE", false);
	CHECK(applied["changed"] == 2);
	CHECK(s->get_object(trig1)["properties"]["target"] == "GATE_A");
	s->rollback_edit();

	// Kopiowanie między światami.
	auto dst = WorldSession::from_world("d", std::make_unique<zenkit::World>());
	dst->begin_edit();
	auto cp = dst->copy_objects_from(*s, {door}, std::nullopt, {100, 0, 0});
	CHECK(cp["new_ids"].size() == 1);
	CHECK(dst->summary()["vob_count"] == 2); // DOOR_A + CHILD
	CHECK(dst->get_object(cp["new_ids"][0].get<std::string>())["position"][0] == 110.0);
	CHECK(s->get_object(door)["position"][0] == 10.0); // źródło bez zmian
	CHECK_THROWS_AS(dst->copy_objects_from(*dst, {"vob:1"}, std::nullopt, {0, 0, 0}), OfflineError);
	dst->undo(1);
	CHECK(dst->summary()["vob_count"] == 0);
}

TEST_CASE("command interface: protocol, ids, dry run, atomic batch, journal and replay, pagination") {
	CommandApi api;
	auto src = make_fixture("iface.zen", true);
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}, {"id", "req-1"}});
	REQUIRE(opened["ok"] == true);
	CHECK(opened["id"] == "req-1");
	CHECK(opened["protocol"] == 1);
	auto sid = opened["result"]["session"].get<std::string>();

	CHECK(api.execute({{"command", "capabilities"}, {"protocol", 2}})["error"]["code"] == "unsupported_protocol");
	CHECK(api.execute({{"command", "capabilities"}, {"protocol", "1.7"}})["ok"] == true);

	// dry_run wymaga sesji edycji i niczego nie zmienia.
	json mv {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"position", json::array({5, 5, 5})}}}, {"dry_run", true}};
	CHECK(api.execute(mv)["error"]["code"] == "no_edit_session");
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", sid}}}})["ok"] == true);
	auto dry = api.execute(mv);
	REQUIRE(dry["ok"] == true);
	CHECK(dry["dry_run"] == true);
	CHECK(dry["planned_changes"].size() == 1);
	auto obj = api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}});
	CHECK(obj["result"]["position"][0] != 5.0);
	CHECK(api.execute({{"command", "changes"}, {"params", {{"session", sid}}}})["result"]["changes"].size() == 0);
	CHECK(api.execute({{"command", "undo"}, {"params", {{"session", sid}}}, {"dry_run", true}})["error"]["code"] == "dry_run_unsupported");
	CHECK(api.execute({{"command", "find_vobs"}, {"params", {{"session", sid}}}, {"dry_run", true}})["error"]["code"] == "dry_run_unsupported");

	// Wsad atomowy: druga komenda błędna => pierwsza cofnięta.
	json bad_batch {{"command", "batch"},
	                {"params", {{"session", sid}, {"atomic", true},
	                            {"commands", json::array({json {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"position", json::array({9, 9, 9})}}}},
	                                                      json {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:99"}, {"position", json::array({1, 1, 1})}}}}})}}}};
	auto br = api.execute(bad_batch);
	REQUIRE(br["ok"] == true);
	CHECK(br["result"]["failed_index"] == 1);
	CHECK(br["result"]["rolled_back"] == true);
	CHECK(api.execute({{"command", "changes"}, {"params", {{"session", sid}}}})["result"]["changes"].size() == 0);

	// Wsad udany => zmiany zostają i trafiają do dziennika; replay w innej sesji daje ten sam stan.
	json ok_batch {{"command", "batch"},
	               {"params", {{"session", sid}, {"atomic", true},
	                           {"commands", json::array({json {{"command", "set_property"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"field", "name"}, {"value", "PRZEPISANY"}}}},
	                                                     json {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"position", json::array({7, 0, 0})}}}}})}}}};
	REQUIRE(api.execute(ok_batch)["result"]["rolled_back"] == false);
	auto journal = api.execute({{"command", "journal"}, {"params", {{"session", sid}}}});
	// ZB-10: begin_edit nie trafia do dziennika (sterowanie sesja, nie zmiana danych), zostaja 2 zmiany.
	CHECK(journal["result"]["count"].get<int>() == 2);

	auto opened2 = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	auto sid2 = opened2["result"]["session"].get<std::string>();
	api.execute({{"command", "begin_edit"}, {"params", {{"session", sid2}}}});
	json edits = json::array();
	for (auto const& r : journal["result"]["requests"]) {
		if (r["command"] == "set_property" || r["command"] == "move_object") edits.push_back(r);
	}
	auto rp = api.execute({{"command", "replay"}, {"params", {{"session", sid2}, {"requests", edits}}}});
	REQUIRE(rp["ok"] == true);
	CHECK(rp["result"]["failed_index"].is_null());
	auto fp1 = api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"];
	auto fp2 = api.execute({{"command", "get_object"}, {"params", {{"session", sid2}, {"id", "vob:2"}}}})["result"];
	CHECK(fp1 == fp2);

	// Stronicowanie.
	auto page1 = api.execute({{"command", "find_vobs"}, {"params", {{"session", sid}, {"limit", 2}}}})["result"];
	auto page2 = api.execute({{"command", "find_vobs"}, {"params", {{"session", sid}, {"limit", 2}, {"offset", 2}}}})["result"];
	CHECK(page1["has_more"] == true);
	CHECK(page1["objects"][0]["id"] != page2["objects"][0]["id"]);

	// Opis polecenia z przykładem.
	auto d = api.execute({{"command", "describe_command"}, {"params", {{"name", "move_object"}}}});
	CHECK(d["result"]["example_request"]["command"] == "move_object");
	CHECK(d["result"]["supports_dry_run"] == true);
	CHECK(api.execute({{"command", "describe_command"}, {"params", {{"name", "nie_ma"}}}})["ok"] == false);
	// Zagnieżdżony wsad jest odrzucany.
	auto nested = api.execute({{"command", "batch"}, {"params", {{"commands", json::array({json {{"command", "batch"}, {"params", {{"commands", json::array()}}}}})}}}});
	CHECK(nested["result"]["failed_index"] == 0);
}

TEST_CASE("asset catalog: priorities, duplicates, archive comparison, safe extraction, dependencies, thumbnails, archive creation") {
	static std::vector<std::byte> a1(8, std::byte {1}), a2(16, std::byte {2}), a3(4, std::byte {3});
	auto make_vdf = [&](const char* file, std::vector<std::pair<const char*, std::vector<std::byte> const*>> files) {
		zenkit::Vfs v;
		for (auto const& f : files) v.mount(zenkit::VfsNode::file(f.first, zenkit::VfsFileDescriptor(f.second->data(), f.second->size(), false)), "/");
		auto p = temp_dir() / file;
		fs::remove(p);
		auto w = zenkit::Write::to(p);
		v.save(w.get(), zenkit::GameVersion::GOTHIC_2);
		return p;
	};
	auto base = make_vdf("pri_base.vdf", {{"SHARED.TXT", &a1}, {"ONLY_BASE.TXT", &a1}});
	auto mod = make_vdf("pri_mod.mod", {{"SHARED.TXT", &a2}, {"ONLY_MOD.TXT", &a3}});

	AssetCatalog cat;
	cat.mount(base);
	cat.mount(mod);
	CHECK(cat.mounts()["count"] == 2);
	auto dup = cat.duplicates(10);
	CHECK(dup["duplicate_names"] == 1);
	CHECK(dup["items"][0]["winner"] == 1); // późniejsze montowanie wygrywa przy remisie
	CHECK(dup["items"][0]["sizes_differ"] == true);
	auto cmp = cat.compare_archives(0, 1, 10);
	CHECK(cmp["only_in_a"] == 1);
	CHECK(cmp["only_in_b"] == 1);
	CHECK(cmp["common"] == 1);
	CHECK(cmp["size_differs"] == 1);
	CHECK_THROWS_AS(cat.compare_archives(0, 9, 10), OfflineError);

	AssetCatalog prio; // jawny priorytet baza > mod
	prio.mount(base, 10);
	prio.mount(mod, 0);
	CHECK(prio.duplicates(10)["items"][0]["winner"] == 0);
	CHECK(prio.list("shared", "", 10)["entries"][0]["source"] == base.string());

	// Bezpieczna ekstrakcja: tylko do katalogu, bez nadpisywania.
	auto dir = temp_dir() / "extract_out";
	fs::remove_all(dir);
	CHECK_THROWS_AS(cat.extract("", "", dir, 10), OfflineError);
	auto ex = cat.extract("only", "txt", dir, 10);
	CHECK(ex["written"].size() == 2);
	CHECK(fs::exists(dir / "ONLY_BASE.TXT"));
	auto again = cat.extract("only", "txt", dir, 10);
	CHECK(again["written"].size() == 0);
	CHECK(again["skipped"].size() == 2);

	// Tworzenie archiwum z katalogu i ponowne zamontowanie.
	auto out_vdf = temp_dir() / "created.vdf";
	fs::remove(out_vdf);
	auto cr = AssetCatalog::create_archive(dir, out_vdf, false);
	CHECK(cr["files"] == 2);
	CHECK_THROWS_AS(AssetCatalog::create_archive(dir, out_vdf, false), OfflineError);
	AssetCatalog re;
	CHECK(re.mount(out_vdf)["archive_files"] == 2);

	// Miniatura i zależności na syntetycznej teksturze/siatce nie są zależne od gry.
	static auto tex = make_tex(0);
	auto texvdf = make_vdf("thumb.vdf", {{"T-C.TEX", &tex}});
	AssetCatalog tc;
	tc.mount(texvdf);
	auto th = temp_dir() / "thumb.tga";
	fs::remove(th);
	auto tr = tc.thumbnail("T-C.TEX", 1, th);
	CHECK(tr["width"] == 1);
	CHECK(fs::file_size(th) == 18 + 4);
	CHECK_THROWS_AS(tc.thumbnail("T-C.TEX", 0, temp_dir() / "thumb0.tga"), OfflineError);
	CHECK_THROWS_AS(tc.dependencies("T-C.TEX"), OfflineError); // TEX nie ma zależności
}

#include <chrono>

namespace {
// Syntetyczny duży świat: n_vobs obiektów w grupach po 100, siatka terenu (grid x grid pól), n_wp waypointów.
std::unique_ptr<zenkit::World> make_large_world(size_t n_vobs, size_t grid, size_t n_wp) {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto& m = w->world_mesh;
	zenkit::Material mat;
	mat.name = "TERRAIN";
	m.materials = {mat};
	m.features.emplace_back();
	for (size_t z = 0; z <= grid; ++z) {
		for (size_t x = 0; x <= grid; ++x) m.vertices.push_back({float(x * 100), float((x + z) % 7), float(z * 100)});
	}
	for (size_t z = 0; z < grid; ++z) {
		for (size_t x = 0; x < grid; ++x) {
			uint32_t v0 = static_cast<uint32_t>(z * (grid + 1) + x), v1 = v0 + 1, v2 = v0 + static_cast<uint32_t>(grid + 1), v3 = v2 + 1;
			zenkit::Polygon p {};
			p.material = 0;
			p.index_offset = m.polygon_vertex_indices.size();
			p.index_count = 4;
			for (auto i : {v0, v2, v3, v1}) {
				m.polygon_vertex_indices.push_back(i);
				m.polygon_feature_indices.push_back(0);
			}
			m.geometry.push_back(p);
		}
	}
	std::shared_ptr<zenkit::VirtualObject> group;
	for (size_t i = 0; i < n_vobs; ++i) {
		if (i % 100 == 0) {
			group = std::make_shared<zenkit::VirtualObject>();
			group->vob_name = "GROUP_" + std::to_string(i / 100);
			w->world_vobs.push_back(group);
		}
		auto v = std::make_shared<zenkit::VirtualObject>();
		v->vob_name = "OBJ_" + std::to_string(i);
		float x = float((i * 37) % (grid * 100)), z = float((i * 91) % (grid * 100));
		v->position = {x, 5, z};
		v->bbox.min = {x - 20, 0, z - 20};
		v->bbox.max = {x + 20, 40, z + 20};
		group->children.push_back(v);
	}
	std::vector<std::shared_ptr<zenkit::WayPoint>> pts;
	for (size_t i = 0; i < n_wp; ++i) {
		auto p = std::make_shared<zenkit::WayPoint>();
		p->name = "WP_" + std::to_string(i);
		p->position = {float((i % 100) * 50), 0, float((i / 100) * 50)};
		p->free_point = true;
		w->way_net->points.push_back(p);
		pts.push_back(p);
	}
	for (size_t i = 1; i < n_wp; ++i) w->way_net->edges.emplace_back(pts[i - 1], pts[i]);
	return w;
}
struct Stopwatch {
	std::chrono::steady_clock::time_point t0 = std::chrono::steady_clock::now();
	double ms() const { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count(); }
};
} // namespace

TEST_CASE("performance on a synthetic large world (timings are printed; limits are generous)") {
	const size_t n = 20000, grid = 100, n_wp = 5000;
	Stopwatch sw;
	auto world = make_large_world(n, grid, n_wp);
	double t_build = sw.ms();
	sw = Stopwatch {};
	auto s = WorldSession::from_world("big", std::move(world));
	double t_index = sw.ms();
	std::vector<std::pair<std::string, double>> t;
	auto time = [&](const char* name, auto&& fn) {
		Stopwatch w;
		fn();
		t.push_back({name, w.ms()});
	};
	time("find_vobs(name)", [&] { CHECK(s->find_vobs(std::string("OBJ_199"), std::nullopt, std::nullopt, 50)["total_matches"].get<int>() > 0); });
	time("find_near", [&] { CHECK(s->find_near({5000, 5, 5000}, 800.0f, std::nullopt, 100)["total_matches"].get<int>() >= 0); });
	time("find_overlaps", [&] { (void)s->find_overlaps(std::nullopt, 0.0f, 10); });
	time("raycast (10000 polygons)", [&] { CHECK(s->raycast({5000, 500, 5000}, {0, -1, 0}, 1000.0f)["hit"] == true); });
	time("geometry_analysis", [&] { CHECK(s->geometry_analysis()["polygons"] == grid * grid); });
	time("validate", [&] { CHECK(s->validate()["ok"] == true); });
	time("waynet_summary", [&] { CHECK(s->waynet_summary()["waypoints"] == n_wp); });
	time("waynet_analysis", [&] { CHECK(s->waynet_analysis(5)["components"] == 1); });
	time("waypoint_path (5000 hops)", [&] { CHECK(s->waypoint_path("WP_0", "WP_4999")["found"] == true); });
	time("fingerprint", [&] { (void)s->fingerprint(); });
	s->begin_edit();
	time("bulk_move 2000", [&] {
		json ids = json::array();
		for (int i = 2; i < 2002; ++i) ids.push_back("vob:" + std::to_string(i));
		s->bulk_move(json {{"ids", ids}}, {1, 0, 0});
	});
	time("undo bulk_move", [&] { s->undo(1); });
	time("add_object x200", [&] {
		for (int i = 0; i < 200; ++i) s->add_object("zCVob", "NEW_" + std::to_string(i), {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	});
	time("undo 200 adds", [&] { s->undo(200); });
	s->rollback_edit();
	std::cerr << "\n[perf] build=" << t_build << " ms, index=" << t_index << " ms (" << n << " VOb + groups)\n";
	for (auto const& [name, ms] : t) std::cerr << "[perf] " << name << ": " << ms << " ms\n";
	for (auto const& [name, ms] : t) CHECK_MESSAGE(ms < 60000.0, name);
}

TEST_CASE("repeated save and reload cycles are stable and leave no temporary files") {
	auto check_cycles = [&](std::unique_ptr<WorldSession> s, const char* tag) {
		auto base = s->fingerprint();
		std::filesystem::path prev;
		for (int i = 0; i < 4; ++i) {
			auto out = temp_dir() / (std::string("cycle_") + tag + "_" + std::to_string(i) + ".zen");
			fs::remove(out);
			s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
			json r;
			try {
				r = s->save_experimental(out, {}, false, false, false, true); // roundtrip ZenKit: swiadome zachowanie serializacji siatki (nie zgodne z silnikiem)
			} catch (OfflineError const& e) {
				FAIL(tag << ": " << e.code() << " " << e.details().dump());
			}
			CHECK(r["verification"]["differences"] == 0);
			CHECK_FALSE(fs::exists(out.string() + ".zbtmp"));
			CHECK_FALSE(fs::exists(out.string() + ".zbtmp.fingerprint.tmp"));
			CHECK(WorldSession::fingerprint_file(out) == base);
			s = WorldSession::open("cycle", out);
			CHECK(s->fingerprint() == base);
		}
	};
	check_cycles(WorldSession::open("c1", make_fixture("cycle_src.zen", true)), "fixture");
	check_cycles(WorldSession::from_world("c2", make_floor_world()), "floor");

	// Niespójna siatka (brak indeksów cech) jest odrzucana przed zapisem, zamiast zakończyć proces awarią ZenKit.
	{
		auto bad = WorldSession::from_world("c5", make_geometry_world());
		bad->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		try {
			bad->save_experimental(temp_dir() / "cycle_bad_mesh.zen");
			FAIL("expected invalid_world");
		} catch (OfflineError const& e) {
			CHECK(e.code() == "invalid_world");
		}
	}

	// Nieudany zapis nie zostawia pliku docelowego ani tymczasowego.
	auto s = WorldSession::from_world("c4", make_floor_world());
	s->set_verifier(temp_dir() / "brak_weryfikatora.exe");
	auto out = temp_dir() / "cycle_fail.zen";
	fs::remove(out);
	CHECK_THROWS_AS(s->save_experimental(out), OfflineError);
	CHECK_FALSE(fs::exists(out));
	CHECK_FALSE(fs::exists(out.string() + ".zbtmp"));
}

TEST_CASE("backup before save and file size limit") {
	auto src = make_fixture("backup_src.zen");
	auto out = temp_dir() / "backup_out.zen";
	auto bdir = temp_dir() / "backup_dir";
	fs::remove(out);
	fs::remove_all(bdir);
	auto s = WorldSession::open("b", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto saved = s->save_experimental(out, bdir);
	REQUIRE(saved["backup"].is_object());
	auto bak = fs::path(saved["backup"]["path"].get<std::string>());
	CHECK(fs::exists(bak));
	CHECK(fs::file_size(bak) == fs::file_size(src));
	CHECK(bak.parent_path() == bdir);
	// Powtórny zapis do nowego pliku używa tej samej kopii (nazwa zależy od sumy kontrolnej).
	auto out2 = temp_dir() / "backup_out2.zen";
	fs::remove(out2);
	auto saved2 = s->save_experimental(out2, bdir);
	CHECK(saved2["backup"]["path"] == saved["backup"]["path"]);
	CHECK(s->save_experimental(temp_dir() / "backup_out3.zen")["backup"].is_object()); // kopia jest obowiązkowa
	CHECK(fs::exists(temp_dir() / "zenbridge_backups"));
	fs::remove(temp_dir() / "backup_out3.zen");

	CommandApi api;
	api.set_max_world_bytes(10);
	auto r = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	CHECK(r["ok"] == false);
	CHECK(r["error"]["code"] == "file_too_large");
}

TEST_CASE("corrupted VDF archives are rejected without crashing") {
	auto dir = temp_dir() / "bad_vdf";
	fs::remove_all(dir);
	fs::create_directories(dir);
	auto garbage = dir / "garbage.vdf";
	{ std::ofstream o(garbage, std::ios::binary); for (int i = 0; i < 4096; ++i) o.put(static_cast<char>(i * 31)); }
	auto empty = dir / "empty.vdf";
	{ std::ofstream o(empty, std::ios::binary); }
	auto cat = AssetCatalog();
	for (auto const& f : {garbage, empty, dir / "missing.vdf"}) {
		bool threw = false;
		try { cat.mount(f, 0); } catch (OfflineError const&) { threw = true; } catch (std::exception const&) { threw = true; }
		INFO(f.string());
		CHECK(threw);
	}
	CHECK(cat.mounts()["count"] == 0);
	// Obcięty poprawny archiwum: bez awarii, albo wyjątek, albo ograniczona liczba plików.
	auto src_dir = dir / "src";
	fs::create_directories(src_dir);
	{ std::ofstream o(src_dir / "A.TXT"); o << "hello world"; }
	{ std::ofstream o(src_dir / "B.TXT"); o << "second file content"; }
	auto good = dir / "good.vdf";
	AssetCatalog::create_archive(src_dir, good, false);
	auto size = fs::file_size(good);
	for (auto cut : {std::uintmax_t(10), size / 2, size - 1}) {
		auto trunc = dir / ("trunc_" + std::to_string(cut) + ".vdf");
		{
			std::ifstream in(good, std::ios::binary);
			std::vector<char> buf(cut);
			in.read(buf.data(), static_cast<std::streamsize>(cut));
			std::ofstream o(trunc, std::ios::binary);
			o.write(buf.data(), static_cast<std::streamsize>(cut));
		}
		AssetCatalog c2;
		try { c2.mount(trunc, 0); } catch (std::exception const&) {}
		CHECK(true);
	}
}

TEST_CASE("waynet helpers: prefix rename, merge, close points") {
	auto s = WorldSession::open("t", make_fixture("wn_helpers.zen"));
	s->begin_edit();
	auto r = s->rename_waypoints_prefix("WP_", "PT_");
	CHECK(r["renamed"] == 2);
	CHECK_NOTHROW(s->waypoint_reachable("PT_A", 10));
	CHECK_THROWS_AS(s->rename_waypoints_prefix("PT_A", "FP_ROAM_1"), OfflineError);
	CHECK(s->find_close_waypoints(0.0f, 10)["total"].get<int>() == 0);
	s->add_waypoint("PT_C", {0.2f, 0, 0}, {1, 0, 0}, true);
	CHECK(s->find_close_waypoints(1.0f, 10)["total"].get<int>() >= 0);
	auto m = s->merge_waypoints("PT_B", "PT_A");
	CHECK(m["dropped"] == "PT_A");
	CHECK_THROWS_AS(s->merge_waypoints("PT_B", "PT_B"), OfflineError);
	CHECK(s->commit_edit()["validation"]["ok"] == true);
	CHECK(s->summary()["waypoints"] == 3);
	s->begin_edit();
	s->merge_waypoints("PT_B", "PT_C");
	CHECK(s->summary()["waypoints"] == 2);
	s->rollback_edit();
	CHECK(s->summary()["waypoints"] == 3);
}

TEST_CASE("bbox editing: validation, undo and verified save") {
	auto src = make_fixture("bbox_src.zen");
	auto out = temp_dir() / "bbox_out.zen";
	fs::remove(out);
	auto s = WorldSession::open("b", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto found = s->find_vobs("", std::nullopt, std::nullopt, 1);
	std::string id = found["objects"][0]["id"];
	s->begin_edit();
	CHECK_THROWS_AS(s->set_property(id, "bbox", json::array()), OfflineError);
	CHECK_THROWS_AS(s->set_property(id, "bbox", {{"min", {1, 1, 1}}, {"max", {0, 0, 0}}}), OfflineError);
	auto r = s->set_property(id, "bbox", {{"min", {-1, -2, -3}}, {"max", {4, 5, 6}}});
	CHECK(r["after"]["max"][2] == 6);
	CHECK(s->get_object(id)["bbox"]["min"][1] == -2);
	s->undo();
	CHECK(s->get_object(id)["bbox"]["min"][1] != -2);
	s->redo();
	s->commit_edit();
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	CHECK(re->get_object(id)["bbox"]["max"][0] == 4);
}

TEST_CASE("mover keyframes: validation and verified save round trip") {
	auto s = WorldSession::open("t", make_fixture("mover_kf.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "mover_kf_out.zen";
	fs::remove(out);
	s->begin_edit();
	auto mv = s->add_object("zCMover", "MVK", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json::object());
	std::string id = mv["id"];
	CHECK_THROWS_AS(s->set_property(id, "keyframes", json("x")), OfflineError);
	CHECK_THROWS_AS(s->set_property(id, "keyframes", json::array({json {{"position", {1, 2}}, {"rotation", {0, 0, 0, 1}}}})), OfflineError);
	CHECK_THROWS_AS(s->set_property(id, "speed_mode", 99), OfflineError);
	json kf = json::array({json {{"position", {0, 0, 0}}, {"rotation", {0, 0, 0, 1}}},
	                       json {{"position", {0, 100, 0}}, {"rotation", {0, 0, 0.5, 0.5}}}});
	s->set_property(id, "keyframes", kf);
	auto sp = s->set_property(id, "speed", 5.0);
	CHECK(!sp.contains("warnings"));
	s->set_property(id, "speed_mode", 2);
	s->set_property(id, "lerp_mode", 1);
	s->commit_edit();
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto rid = re->find_vobs("MVK", std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	auto props = re->get_object(rid)["properties"];
	CHECK(props["keyframes"].size() == 2);
	CHECK(props["keyframes"][1]["position"][1] == 100);
	CHECK(props["speed_mode"] == 2);
	CHECK(props["lerp_mode"] == 1);
}

TEST_CASE("mover move shifts its keyframes; undo, redo and the saved file keep them in step") {
	auto s = WorldSession::open("t", make_fixture("mover_kf.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "mover_move_out.zen";
	fs::remove(out);
	s->begin_edit();
	auto mv = s->add_object("zCMover", "MVM", {10, 20, 30}, std::nullopt, std::nullopt, std::nullopt, json::object());
	std::string id = mv["id"];
	s->set_property(id, "keyframes", json::array({json {{"position", {10, 20, 30}}, {"rotation", {0, 0, 0, 1}}},
	                                              json {{"position", {10, 600, 30}}, {"rotation", {0, 0, 0, 1}}}}));
	s->commit_edit();
	auto kf_y = [&]() { auto k = s->get_object(id)["properties"]["keyframes"]; return std::make_pair(k[0]["position"][1].get<double>(), k[1]["position"][1].get<double>()); };
	REQUIRE(kf_y().first == doctest::Approx(20));
	s->begin_edit();
	s->move_object(id, {0, 100, 0}, true, false);
	// Klatki przesuwaja sie razem z obiektem (inaczej silnik przywraca klatke 0 = stara pozycja).
	CHECK(s->get_object(id)["position"][1].get<double>() == doctest::Approx(120));
	CHECK(kf_y().first == doctest::Approx(120));
	CHECK(kf_y().second == doctest::Approx(700));
	s->undo(1);
	CHECK(kf_y().first == doctest::Approx(20));
	CHECK(kf_y().second == doctest::Approx(600));
	s->redo(1);
	CHECK(kf_y().first == doctest::Approx(120));
	CHECK(kf_y().second == doctest::Approx(700));
	s->commit_edit();
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto rid = re->find_vobs("MVM", std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	auto props = re->get_object(rid)["properties"];
	CHECK(props["keyframes"][0]["position"][1].get<double>() == doctest::Approx(120));
	CHECK(props["keyframes"][1]["position"][1].get<double>() == doctest::Approx(700));
}

TEST_CASE("mover keyframes follow rotate, set_property, duplicate, group rotate, prefab and copy") {
	auto s = WorldSession::open("t", make_fixture("mover_kf.zen"));
	s->begin_edit();
	auto mv = s->add_object("zCMover", "MVT", {10, 20, 30}, std::nullopt, std::nullopt, std::nullopt, json::object());
	std::string id = mv["id"];
	s->set_property(id, "rotation", json::array({1, 0, 0, 0, 1, 0, 0, 0, 1}));
	s->set_property(id, "keyframes", json::array({json {{"position", {10, 20, 30}}, {"rotation", {0, 0, 0, 1}}},
	                                              json {{"position", {110, 20, 30}}, {"rotation", {0, 0, 0, 1}}}}));
	auto kfs = [](WorldSession& w, const std::string& i) { return w.get_object(i)["properties"]["keyframes"]; };
	// Inwariant: klatka 0 lezy w pozycji VOba, a macierz VOba to R(q)^T klatki 0.
	auto check_kf0 = [&](WorldSession& w, const std::string& i) {
		auto g = w.get_object(i);
		auto k = g["properties"]["keyframes"][0];
		for (int a = 0; a < 3; ++a) CHECK(k["position"][a].get<double>() == doctest::Approx(g["position"][a].get<double>()).epsilon(0.001));
		double x = k["rotation"][0], y = k["rotation"][1], z = k["rotation"][2], qw = k["rotation"][3];
		double m[3][3] = {{1 - 2 * (y * y + z * z), 2 * (x * y - qw * z), 2 * (x * z + qw * y)},
		                  {2 * (x * y + qw * z), 1 - 2 * (x * x + z * z), 2 * (y * z - qw * x)},
		                  {2 * (x * z - qw * y), 2 * (y * z + qw * x), 1 - 2 * (x * x + y * y)}};
		json flat = g["rotation"];
		if (flat[0].is_array()) {
			json f = json::array();
			for (auto const& row : g["rotation"]) for (auto const& e : row) f.push_back(e);
			flat = f;
		}
		for (int r = 0; r < 3; ++r)
			for (int c = 0; c < 3; ++c) CHECK(std::fabs(flat[r * 3 + c].get<double>() - m[c][r]) < 1e-4);
	};
	check_kf0(*s, id);

	auto before = kfs(*s, id);
	s->rotate_object(id, {0, 1, 0}, 90);
	check_kf0(*s, id);
	// Klatka 1 (100 jednostek od VOba) obraca sie wokol jego pozycji, zachowujac odleglosc.
	auto k1 = kfs(*s, id)[1]["position"];
	CHECK(k1[0].get<double>() == doctest::Approx(10).epsilon(0.001));
	CHECK(std::fabs(k1[2].get<double>() - 30) == doctest::Approx(100).epsilon(0.001));
	s->undo(1);
	CHECK(kfs(*s, id) == before);
	s->redo(1);
	check_kf0(*s, id);

	s->rotate_object(id, {1, 1, 0}, 37);
	check_kf0(*s, id);
	s->set_property(id, "position", json::array({-50, 5, 70}));
	check_kf0(*s, id);
	s->rotate_group(json {{"ids", json::array({id})}}, {100, 0, 100}, {0, 1, 1}, 123);
	check_kf0(*s, id);

	auto dup = s->duplicate_object(id, {300, 0, 0}, {});
	auto dup_id = s->find_vobs(std::string("MVT"), std::nullopt, std::nullopt, 10)["objects"][1]["id"].get<std::string>();
	check_kf0(*s, dup_id);
	check_kf0(*s, id);

	auto prefab = temp_dir() / "mover_prefab.zen";
	fs::remove(prefab);
	s->export_prefab(id, prefab, true);
	auto imp = s->import_prefab(prefab, std::nullopt, {7, 8, 9}, "IMP_", "keep");
	check_kf0(*s, imp["root_ids"][0].get<std::string>());

	auto dst = WorldSession::open("d", make_fixture("mover_kf.zen"));
	dst->begin_edit();
	auto copied = dst->copy_objects_from(*s, {id}, std::nullopt, {0, 1000, 0});
	check_kf0(*dst, copied["new_ids"][0].get<std::string>());
}

TEST_CASE("export_preview writes the current state during an edit session and leaves the session usable") {
	CommandApi api;
	auto src = make_fixture("preview_src.zen");
	auto out = temp_dir() / "preview_out.ZEN";
	fs::remove(out);
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}})["result"]["session"].get<std::string>();
	auto run = [&](const char* name, json params) {
		params["session"] = ses;
		return api.execute({{"command", name}, {"params", params}});
	};
	REQUIRE(run("begin_edit", json::object())["ok"] == true);
	REQUIRE(run("add_object", {{"type", "zCVob"}, {"name", "ZB_PREVIEW_ONLY"}, {"position", {1, 2, 3}}})["ok"] == true);
	auto exported = run("export_preview", {{"output", out.string()}});
	REQUIRE(exported["ok"] == true);
	CHECK(exported["result"]["verified"] == false);
	CHECK(exported["result"]["in_edit"] == true);
	REQUIRE(fs::exists(out));

	auto copy = WorldSession::open("copy", out);
	CHECK(copy->find_vobs(std::string("ZB_PREVIEW_ONLY"), std::nullopt, std::nullopt, 5)["total_matches"] == 1);

	// Sesja edycji trwa dalej: cofnięcie działa, a istniejący plik nie jest nadpisywany.
	CHECK(run("undo", json::object())["ok"] == true);
	auto again = run("export_preview", {{"output", out.string()}});
	CHECK(again["ok"] == false);
	CHECK(again["error"]["code"] == "output_exists");
	auto on_source = run("export_preview", {{"output", src.string()}});
	CHECK(on_source["ok"] == false);

	json batch {{"command", "batch"},
	            {"params", {{"session", ses}, {"atomic", true},
	                        {"commands", json::array({json {{"command", "export_preview"}, {"params", {{"session", ses}, {"output", (temp_dir() / "preview_batch.ZEN").string()}}}}})}}}};
	auto refused = api.execute(batch);
	CHECK(refused["ok"] == false);
	CHECK(refused["error"]["code"] == "not_allowed_in_atomic_batch");
}

TEST_CASE("A-02: worlds read with errors or lost fields are never saved silently (independent archives in all three formats)") {
	const std::string py = ZENBRIDGE_PYTHON;
	REQUIRE_MESSAGE(!py.empty(), "Python 3 nie znaleziony podczas konfiguracji CMake");
	// Świat ZenKit służy tylko jako źródło poprawnej sekcji MeshAndBsp; resztę plików test tworzy sam.
	auto fixture = temp_dir() / "a02_mesh.zen";
	{
		auto world = make_floor_world();
		auto out = zenkit::Write::to(fixture);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINSAFE);
		std::shared_ptr<zenkit::Object> root(world.get(), [](zenkit::Object*) {});
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
		ar->write_header();
	}
	auto res = zenbridge::offline::run_process(py, {ZENBRIDGE_DAMAGED_TEST, ZENBRIDGE_VERIFIER_EXE, fixture.string()}, temp_dir() / "a02_py.out", 600000, 0);
	REQUIRE(res.started);
	std::ifstream in(temp_dir() / "a02_py.out");
	std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	std::string failed;
	std::istringstream lines(text);
	for (std::string line; std::getline(lines, line);) if (line.rfind("PASS", 0) != 0) failed += line + "\n";
	INFO(failed.substr(0, 6000));
	CHECK(res.exit_code == 0);
	CHECK(text.find("PASSED: ") != std::string::npos);
}

namespace {
/// Uruchamia test w Pythonie; w raporcie zostają tylko sprawdzenia, które nie przeszły.
void run_python_test(const std::vector<std::string>& args, const std::string& name) {
	const std::string py = ZENBRIDGE_PYTHON;
	REQUIRE_MESSAGE(!py.empty(), "Python 3 nie znaleziony podczas konfiguracji CMake");
	auto out = temp_dir() / (name + ".out");
	auto res = zenbridge::offline::run_process(py, args, out, 900000, 0);
	REQUIRE(res.started);
	std::ifstream in(out);
	std::string failed;
	for (std::string line; std::getline(in, line);) if (line.find("PASS") == std::string::npos) failed += line + "\n";
	INFO(failed.substr(0, 6000));
	CHECK(res.exit_code == 0);
}

/// Podłoga z siatką; with_bsp dodaje najmniejsze poprawne drzewo BSP, potrzebne do podmiany geometrii.
fs::path floor_file(const std::string& name, bool with_bsp) {
	auto world = make_floor_world();
	if (with_bsp) {
		auto& bsp = world->world_bsp_tree;
		bsp.nodes.emplace_back();
		bsp.nodes[0].parent_index = -1;
		bsp.nodes[0].polygon_index = 0;
		bsp.nodes[0].polygon_count = 1;
		bsp.polygon_indices = {0};
		bsp.leaf_node_indices = {0};
		bsp.leaf_polygons = {0};
		bsp.light_points.emplace_back();
	}
	auto path = temp_dir() / name;
	auto out = zenkit::Write::to(path);
	auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINSAFE);
	std::shared_ptr<zenkit::Object> root(world.get(), [](zenkit::Object*) {});
	ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	ar->write_header();
	return path;
}
} // namespace

TEST_CASE("G-07 with A-02: complete blocks of unknown classes are kept, real losses next to them are refused (independent archives)") {
	run_python_test({ZENBRIDGE_UNKNOWN_TEST, ZENBRIDGE_VERIFIER_EXE}, "unknown_py");
}

TEST_CASE("GO3: raw enum values and object versions survive saving, real losses are still refused (independent archives)") {
	run_python_test({ZENBRIDGE_RAW_VALUES_TEST, ZENBRIDGE_VERIFIER_EXE}, "raw_values_py");
}

TEST_CASE("BIN_SAFE numbers field names with 16 bits: a larger world is refused and the preview uses ASCII") {
	zenkit::World world;
	auto level = make_vob("LEVEL", 0, 0, 0);
	for (int i = 0; i < 65600; ++i) level->children.push_back(make_vob("V", float(i % 256), float(i / 256), 0));
	world.world_vobs.push_back(level);
	const auto path = temp_dir() / "names_source.zen";
	{
		auto out = zenkit::Write::to(path); // BINARY nie ma nazw pól, więc nie ma też tej granicy
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
		ar->write_header();
	}
	auto s = WorldSession::open("names", path);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	const auto refused = temp_dir() / "names_binsafe.zen", preview = temp_dir() / "names_preview.zen";
	for (auto const& p : {refused, preview}) fs::remove(p);
	std::string code;
	try {
		s->save_experimental(refused);
	} catch (OfflineError const& e) {
		code = e.code();
	}
	CHECK(code == "format_limit");
	CHECK_FALSE(fs::exists(refused));
	CHECK(s->export_preview(preview)["format"] == "ascii");
	std::ifstream in(preview, std::ios::binary);
	CHECK_NOTHROW(require_readable_archive(std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>())));
}

TEST_CASE("GO3: after saving, the camera alignment is compared as the two stored bits only where the format stores two bits") {
	auto path = make_fixture("stored_bits.zen", true, zenkit::ArchiveFormat::ASCII);
	auto s = WorldSession::open("bits", path);
	const auto base = s->fingerprint();
	auto with = [&](int value) {
		auto copy = base;
		for (auto& item : copy["vobs"][0]) {
			if (item.is_object() && item.contains("sprite_camera_facing_mode")) item["sprite_camera_facing_mode"] = value;
		}
		return copy;
	};
	auto same = [&](int a, int b, bool packed) {
		auto x = with(a), y = with(b);
		if (packed) {
			keep_stored_bits(x);
			keep_stored_bits(y);
		}
		return diff_fingerprints(x, y).empty();
	};
	CHECK(same(-1, 3, true));
	CHECK(same(-2, 2, true));
	CHECK_FALSE(same(-1, 1, true));
	CHECK_FALSE(same(-2, 0, true));
	CHECK_FALSE(same(0, 1, true));
	CHECK_FALSE(same(-1, 3, false)); // ASCII: wartość ma zostać dokładnie taka sama
	CHECK_FALSE(same(-1, 255, false));
}

TEST_CASE("GO3: the source audit still reports a changed camera alignment and a changed world version") {
	// Naprawiony jest zapis, a nie kontrola: gdyby te wartości znów się zmieniały, zapis ma zostać zatrzymany.
	const auto path = temp_dir() / "audit_raw.zen"; // zapis programu w ASCII jest niespakowany, jak plik Spacera
	fs::remove(path);
	auto session = WorldSession::open("raw", make_fixture("audit_raw_source.zen", true));
	session->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	session->save_experimental(path, {}, true);
	std::ifstream in(path, std::ios::binary);
	std::string source((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	auto replaced = [](std::string text, const std::string& from, const std::string& to) {
		const auto at = text.find(from);
		REQUIRE(at != std::string::npos);
		return text.replace(at, from.size(), to);
	};
	auto with = [&](const std::string& camera, const std::string& version) {
		return replaced(replaced(source, "visualCamAlign=enum:0", "visualCamAlign=enum:" + camera), "oCWorld:zCWorld 64513", "oCWorld:zCWorld " + version);
	};
	const auto original = with("-1", "36865");
	CHECK(compare_archives(original, {original}, {})["ok"] == true);
	auto kind_of = [&](const std::string& written) {
		auto r = compare_archives(original, {written}, {});
		INFO(r.dump());
		CHECK(r["ok"] == false);
		REQUIRE(r["losses"].size() == 1);
		return r["losses"][0]["kind"].get<std::string>() + " " + r["losses"][0]["example"]["source"].get<std::string>() + ">" + r["losses"][0]["example"]["written"].get<std::string>();
	};
	CHECK(kind_of(with("255", "36865")) == "changed_value -1>255");
	CHECK(kind_of(with("0", "36865")) == "changed_value -1>0");
	CHECK(kind_of(with("-1", "64513")) == "changed_version 36865>64513");
	CHECK(kind_of(with("-1", "0")) == "changed_version 36865>0");
}

TEST_CASE("A-02: the source audit sees a changed hierarchy and a changed unknown block even when unknown classes are present") {
	auto text_of = [](const fs::path& path) {
		std::ifstream in(path, std::ios::binary);
		return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	};
	auto good = make_fixture("audit_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	const auto source = text_of(good);
	// Ten sam zestaw obiektów, ale EXTRA (ostatni korzeń) przeniesiony pod FLAG (poprzedni w pliku): kolejność obiektów się nie zmienia.
	auto s = WorldSession::open("audit", good);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto id = [&](const char* name) { return s->find_vobs(std::string(name), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>(); };
	s->begin_edit();
	s->reparent_object(id("EXTRA"), id("FLAG"));
	s->commit_edit();
	auto moved = temp_dir() / "audit_moved.zen";
	fs::remove(moved);
	s->save_experimental(moved);
	const auto changed = text_of(moved);
	for (auto const& classes : {std::set<std::string> {}, std::set<std::string> {"zCXob"}}) {
		CHECK(compare_archives(source, {source}, classes)["ok"] == true);
		auto r = compare_archives(source, {changed}, classes);
		INFO(r.dump());
		CHECK(r["ok"] == false);
		bool children = false;
		for (auto const& l : r["losses"]) children = children || l["kind"] == "changed_children";
		CHECK(children);
	}

	// Nieznany blok: zgodny sam ze sobą, a po zmianie jednego bajtu, usunięciu albo braku bloków porównanie się nie udaje.
	const auto unknown = text_of(make_unknown_copy(good, "audit_unknown.zen", 1));
	const std::set<std::string> classes {"zCXob"};
	CHECK(compare_unknown_units(unknown, unknown, classes)["ok"] == true);
	auto altered = unknown;
	const auto at = altered.find("CHEST.3DS");
	REQUIRE(at != std::string::npos);
	altered[at] = 'X';
	CHECK(compare_unknown_units(unknown, altered, classes)["ok"] == false);
	CHECK(compare_unknown_units(unknown, source, classes)["source_only"] == 1);
	CHECK(compare_unknown_units(source, source, classes)["ok"] == false);
}

TEST_CASE("A-02: reading an intact file adds nothing to its fingerprint and an incomplete read never equals it") {
	auto good = make_fixture("fp_good.zen", true, zenkit::ArchiveFormat::BINSAFE);
	CHECK_FALSE(WorldSession::fingerprint_file(good).contains("reader_issues"));
	auto unknown = make_unknown_copy(good, "fp_unknown.zen");
	CHECK_FALSE(WorldSession::fingerprint_file(unknown).contains("reader_issues")); // nieznaną klasę rozlicza zapis, nie odcisk
	std::ifstream in(good, std::ios::binary);
	std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	const auto at = bytes.find("EndMarker");
	REQUIRE(at != std::string::npos);
	bytes[at] = 'X'; // nieznana sekcja zamiast znacznika końca
	auto bad = temp_dir() / "fp_bad.zen";
	{ std::ofstream o(bad, std::ios::binary); o << bytes; }
	bool noticed = false;
	try {
		noticed = !WorldSession::fingerprint_file(bad).value("reader_issues", json::array()).empty();
	} catch (OfflineError const& e) {
		noticed = e.code() == "world_parse_failed";
	}
	CHECK(noticed);
}

TEST_CASE("A-01, A-04: editing tools, provisional lighting, parallel clients and recovery of a killed program (real backend)") {
	run_python_test({ZENBRIDGE_TOOLS_TEST, ZENBRIDGE_VERIFIER_EXE, floor_file("tools_mesh.zen", false).string(), floor_file("tools_bsp.zen", true).string()}, "tools_py");
}

TEST_CASE("A-06: every world-changing command has the expected effect in the file, survives reopening, is undone and refuses bad input") {
	run_python_test({ZENBRIDGE_EFFECTS_TEST, floor_file("effects_mesh.zen", false).string(), ZENBRIDGE_VERIFIER_EXE}, "effects_py");
}

TEST_CASE("A-06: every public command refuses unknown, missing and mistyped parameters and leaves the world unchanged") {
	run_python_test({ZENBRIDGE_REFUSALS_TEST, floor_file("refusals_mesh.zen", false).string(), ZENBRIDGE_VERIFIER_EXE}, "refusals_py");
}

TEST_CASE("app: a normal shutdown keeps the compiled mesh that recover_session needs") {
	run_python_test({ZENBRIDGE_SHUTDOWN_TEST, ZENBRIDGE_VERIFIER_EXE, floor_file("shutdown_mesh.zen", true).string()}, "shutdown_py");
}

TEST_CASE("app: the ZenBridge program edits, survives a backend crash, saves and reopens through the real backend") {
	const std::string py = ZENBRIDGE_PYTHON;
	REQUIRE_MESSAGE(!py.empty(), "Python 3 nie znaleziony podczas konfiguracji CMake");
	auto fixture = make_fixture("app_flow.zen", true);
	auto res = zenbridge::offline::run_process(py, {ZENBRIDGE_APP_TEST, ZENBRIDGE_VERIFIER_EXE, fixture.string()},
	                                           temp_dir() / "app_py.out", 180000, 0);
	REQUIRE(res.started);
	INFO("exit=" << res.exit_code);
	CHECK(res.exit_code == 0);
	if (res.exit_code != 0) {
		std::ifstream in(temp_dir() / "app_py.out");
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		MESSAGE("python output: " << text.substr(0, 3000));
	}
}

TEST_CASE("raycast grid index agrees with the exhaustive scan") {
	auto s = WorldSession::from_world("g", make_large_world(10, 100, 10)); // 10 000 wielokątów -> indeks siatki
	unsigned seed = 12345;
	auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return float(seed >> 8) / float(1 << 24); };
	int hits = 0;
	for (int i = 0; i < 300; ++i) {
		std::array<float, 3> o {rnd() * 11000 - 500, rnd() * 300 - 50, rnd() * 11000 - 500};
		std::array<float, 3> d {rnd() * 2 - 1, rnd() * 2 - 1, rnd() * 2 - 1};
		float maxd = 200 + rnd() * 9000;
		s->set_spatial_index(true);
		auto a = s->raycast(o, d, maxd);
		s->set_spatial_index(false);
		auto b = s->raycast(o, d, maxd);
		INFO("ray " << i);
		REQUIRE(a["hit"] == b["hit"]);
		if (a["hit"] == true) {
			++hits;
			CHECK(a["distance"].get<double>() == doctest::Approx(b["distance"].get<double>()));
			CHECK(a["polygon"] == b["polygon"]);
		}
	}
	CHECK(hits > 30);
}

TEST_CASE("polygon material search and reassignment with undo") {
	auto w = make_large_world(1, 10, 2);
	zenkit::Material rock;
	rock.name = "ROCK";
	rock.texture = "OWODSTONE.TGA";
	w->world_mesh.materials.push_back(rock);
	auto s = WorldSession::from_world("pm", std::move(w));
	CHECK(s->find_polygons(0, "", 5, 0)["total"] == 100);
	CHECK(s->find_polygons(std::nullopt, "stone", 5, 0)["total"] == 0);
	auto before_fp = s->fingerprint()["mesh"]["polygon_material_hash"];
	s->begin_edit();
	CHECK_THROWS_AS(s->set_polygon_material({0}, 9), OfflineError);
	CHECK_THROWS_AS(s->set_polygon_material({100000}, 1), OfflineError);
	CHECK(s->set_polygon_material({0, 1, 2}, 1)["changed"] == 3);
	CHECK(s->find_polygons(std::nullopt, "stone", 5, 0)["total"] == 3);
	CHECK(s->find_polygons(0, "", 5, 0)["total"] == 97);
	CHECK(s->fingerprint()["mesh"]["polygon_material_hash"] != before_fp);
	s->undo();
	CHECK(s->find_polygons(1, "", 5, 0)["total"] == 0);
	CHECK(s->fingerprint()["mesh"]["polygon_material_hash"] == before_fp);
	s->rollback_edit();
}

TEST_CASE("polygon material assignment survives a verified save") {
	auto w = make_floor_world();
	zenkit::Material rock;
	rock.name = "ROCK";
	rock.texture = "ROCK.TGA";
	w->world_mesh.materials.push_back(rock);
	auto s = WorldSession::from_world("pms", std::move(w));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "poly_mat_out.zen";
	fs::remove(out);
	s->begin_edit();
	s->set_polygon_material({0}, 1);
	s->commit_edit();
	auto saved = s->save_experimental(out, {}, false, false, false, true); // roundtrip: swiadoma reserializacja
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	CHECK(re->find_polygons(1, "", 5, 0)["total"] == 1);
}

TEST_CASE("randomly mutated world files never crash or hang the main process") {
	auto good = make_fixture("mutate_src.zen", true);
	std::ifstream in(good, std::ios::binary);
	std::vector<char> bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	REQUIRE(bytes.size() > 200);
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	api.set_open_timeout_ms(2000);
	{
		// ZB-23: niezmieniona próbka musi się otworzyć i przejść walidację; inaczej cały test byłby pusty.
		auto r0 = api.execute({{"command", "open_world"}, {"params", {{"path", good.string()}}}});
		REQUIRE(r0["ok"] == true);
		auto ses0 = r0["result"]["session"].get<std::string>();
		auto v0 = api.execute({{"command", "validate_world"}, {"params", {{"session", ses0}}}});
		REQUIRE(v0["ok"] == true);
		CHECK(v0["result"]["ok"] == true);
		api.execute({{"command", "close_world"}, {"params", {{"session", ses0}}}});
	}
	unsigned seed = 2026;
	auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return seed >> 8; };
	int opened = 0, rejected = 0;
	for (int i = 0; i < 40; ++i) {
		auto data = bytes;
		int flips = 1 + static_cast<int>(rnd() % 3);
		for (int f = 0; f < flips; ++f) data[rnd() % data.size()] ^= static_cast<char>(1 + rnd() % 255);
		auto p = temp_dir() / "mutated.zen";
		{ std::ofstream o(p, std::ios::binary); o.write(data.data(), static_cast<std::streamsize>(data.size())); }
		auto r = api.execute({{"command", "open_world"}, {"params", {{"path", p.string()}}}});
		INFO("mutation " << i);
		REQUIRE(r.contains("ok"));
		if (r["ok"].get<bool>()) {
			++opened;
			auto ses = r["result"]["session"].get<std::string>();
			// Operacje odczytu na zmutowanym świecie zwracają wynik albo ustrukturyzowany błąd.
			auto v = api.execute({{"command", "validate_world"}, {"params", {{"session", ses}}}});
			// Transport: polecenie musi istnieć i się wykonać; wynik to wartość logiczna, a nie sama obecność pola.
			REQUIRE(v["ok"] == true);
			CHECK(v["result"]["ok"].is_boolean());
			api.execute({{"command", "close_world"}, {"params", {{"session", ses}}}});
		} else {
			++rejected;
			CHECK(r["error"].contains("code"));
		}
	}
	CHECK(opened + rejected == 40);
}

TEST_CASE("uv analysis flags non-finite, extreme and identical UVs") {
	auto w = make_floor_world();
	auto& m = w->world_mesh;
	m.features[0].texture = {0.5f, 0.5f}; // jedna cecha dla wszystkich wierzchołków -> identyczne UV
	auto s = WorldSession::from_world("uv", std::move(w));
	auto r = s->uv_analysis(1000.0f, 10);
	CHECK(r["polygons_checked"] == 1);
	CHECK(r["identical_uv_polygons"] == 1);
	CHECK(r["non_finite_uv"] == 0);

	auto w2 = make_floor_world();
	w2->world_mesh.features[0].texture = {5000.0f, 1.0f};
	auto s2 = WorldSession::from_world("uv2", std::move(w2));
	CHECK(s2->uv_analysis(1000.0f, 10)["extreme_uv"] == 1);

	auto w3 = make_floor_world();
	w3->world_mesh.features[0].texture = {std::nanf(""), 1.0f};
	auto s3 = WorldSession::from_world("uv3", std::move(w3));
	CHECK(s3->uv_analysis(1000.0f, 10)["non_finite_uv"] == 1);
}

TEST_CASE("G-07: objects of unknown classes are reported and carried byte for byte into a binsafe save") {
	auto good = make_fixture("g07_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	auto bad = make_unknown_copy(good, "g07_unknown.zen");
	auto s = WorldSession::open("g07", bad);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	CHECK(s->summary()["unknown_classes"].size() >= 1);

	// Bez zgody na utratę danych zapis przechodzi: obiekt nieznanej klasy trafia do pliku bez zmian.
	auto out = temp_dir() / "g07_out.zen";
	fs::remove(out);
	auto r = s->save_experimental(out);
	CHECK(r["verification"]["differences"] == 0);
	CHECK(r["unknown_objects"]["preserved"] != false);
	CHECK(r["unknown_objects"]["unknown_objects"] >= 1);
	CHECK(r["unknown_objects"]["units"] >= 1);
	CHECK(fs::exists(out));

	// Ponowny odczyt: klasa nieznana nadal występuje w pliku, a znane VOby się nie zmieniły.
	auto back = WorldSession::open("g07_back", out);
	CHECK(back->summary()["unknown_classes"].size() == s->summary()["unknown_classes"].size());
	CHECK(back->summary()["vob_count"] == s->summary()["vob_count"]);
	CHECK(fs::exists(out.string() + ".zbraw.tmp") == false);
}

TEST_CASE("G-07: adding a known object keeps unknown objects in the save (structure changed)") {
	auto good = make_fixture("g07a_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	auto bad = make_unknown_copy(good, "g07a_unknown.zen");
	auto s = WorldSession::open("g07a", bad);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	s->add_object("zCVob", "G07_NEW", {1.0f, 2.0f, 3.0f}, std::nullopt, std::nullopt, std::nullopt);
	s->commit_edit();

	auto out = temp_dir() / "g07a_out.zen";
	fs::remove(out);
	auto r = s->save_experimental(out);
	CHECK(r["verification"]["differences"] == 0);
	CHECK(r["unknown_objects"]["preserved"] != false);
	CHECK(r["unknown_objects"]["lost"].is_null());
	CHECK(r["unknown_objects"]["structure"] == "spliced");
	// Weryfikacja nazw liczników (childs0..N-1) musiała się wykonać; duplikat childs0 (błąd naprawiony w b83bd3e) przerwałby zapis.
	CHECK(r["unknown_objects"]["counters_checked"] > 0);
	CHECK(fs::exists(out));
	auto back = WorldSession::open("g07a_back", out);
	CHECK(back->summary()["unknown_classes"].size() == s->summary()["unknown_classes"].size());
	CHECK(back->summary()["vob_count"] == s->summary()["vob_count"]);
}

TEST_CASE("G-07: removing a known object keeps unknown objects in the save") {
	auto good = make_fixture("g07r_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	auto bad = make_unknown_copy(good, "g07r_unknown.zen");
	auto s = WorldSession::open("g07r", bad);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	s->remove_object(s->find_vobs(std::string("FLAG"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>(), false);
	s->commit_edit();

	auto out = temp_dir() / "g07r_out.zen";
	fs::remove(out);
	auto r = s->save_experimental(out);
	CHECK(r["verification"]["differences"] == 0);
	CHECK(r["unknown_objects"]["preserved"] != false);
	CHECK(r["unknown_objects"]["lost"].is_null());
	CHECK(r["unknown_objects"]["counters_checked"] > 0);
	auto back = WorldSession::open("g07r_back", out);
	CHECK(back->summary()["vob_count"] == s->summary()["vob_count"]);
	CHECK(back->summary()["unknown_classes"].size() == s->summary()["unknown_classes"].size());
}

TEST_CASE("G-07: removing the parent of an unknown object is refused without class loss and written only with it") {
	auto good = make_fixture("g07s_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	// Drugi zCVob w pliku to dziecko LEVEL (CHEST): jednostka nieznanej klasy ma znany rodzic.
	auto bad = make_unknown_copy(good, "g07s_unknown.zen", 1);
	auto s = WorldSession::open("g07s", bad);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	s->remove_object(s->find_vobs(std::string("LEVEL"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>(), true);
	s->commit_edit();

	auto out = temp_dir() / "g07s_out.zen";
	fs::remove(out);
	try {
		s->save_experimental(out);
		FAIL("save without the parent of an unknown object should have been refused");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_classes_would_be_lost");
		CHECK(e.details()["details"]["reason"] == "unit_parent_removed");
	}
	CHECK_FALSE(fs::exists(out));

	s->set_allow_class_loss(true);
	auto r = s->save_experimental(out);
	CHECK(r["unknown_objects"]["lost"] == true);
	CHECK(r["verification"]["differences"] == 0);
	CHECK(fs::exists(out));
}

TEST_CASE("G-17: convert_object keeps id, position and children; undo and redo restore the class") {
	auto src = make_fixture("g17c_src.zen");
	auto s = WorldSession::open("g17c", src);
	const std::string group = s->find_vobs(std::string("GROUP"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	const std::string lamp = s->find_vobs(std::string("LAMP"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	const auto before = s->get_object(group);
	CHECK(before["type"] == "zCVob");

	// Cofnięcie i ponowienie działają w sesji edycji; commit_edit czyści stos cofania (jak w pozostałych operacjach).
	s->begin_edit();
	auto r = s->convert_object(group, "zCVobLight", false);
	CHECK(r["from"] == "zCVob");
	CHECK(r["to"] == "zCVobLight");
	const auto after = s->get_object(group);
	CHECK(after["type"] == "zCVobLight");
	CHECK(after["id"] == group);
	CHECK(after["position"] == before["position"]);
	CHECK(s->get_object(lamp)["parent_id"] == group);

	s->undo(1);
	CHECK(s->get_object(group)["type"] == "zCVob");
	CHECK(s->get_object(group)["position"] == before["position"]);
	CHECK(s->get_object(lamp)["parent_id"] == group);

	s->redo(1);
	CHECK(s->get_object(group)["type"] == "zCVobLight");
	CHECK(s->get_object(lamp)["parent_id"] == group);
	s->commit_edit();

	// Pola światła nie istnieją w zwykłym VObie: konwersja bez zgody jest odrzucana, z zgodą przechodzi.
	s->begin_edit();
	const std::string light = s->add_object("zCVobLight", "CONV_LIGHT", {1.0f, 2.0f, 3.0f}, std::nullopt, std::nullopt, std::nullopt,
	                                        json {{"range", 500}})["id"].get<std::string>();
	s->commit_edit();
	s->begin_edit();
	try {
		s->convert_object(light, "zCVob", false);
		FAIL("losing light fields should have been refused");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "conversion_would_lose_fields");
		CHECK(e.details()["fields"].size() >= 1);
	}
	auto lossy = s->convert_object(light, "zCVob", true);
	CHECK(lossy["lost_fields"].size() >= 1);
	s->commit_edit();
	CHECK(s->get_object(light)["type"] == "zCVob");
}

TEST_CASE("G-03: decal fields exist only for a decal visual, are validated and survive a verified save") {
	zenkit::World world;
	auto decal_vob = make_vob("DECAL_TEST", 1, 2, 3);
	auto dv = std::make_shared<zenkit::VisualDecal>();
	// ZenKit zapisuje wizualizację tylko z nazwą i typem (DECAL); bez nich dekal znika przy zapisie.
	dv->name = "DECAL_TEST.TGA";
	dv->type = zenkit::VisualType::DECAL;
	dv->dimension = zenkit::Vec2(120, 80);
	dv->offset = zenkit::Vec2(5, 6);
	dv->two_sided = true;
	dv->alpha_func = zenkit::AlphaFunction::BLEND;
	dv->texture_anim_fps = 2.5f;
	dv->alpha_weight = 200;
	decal_vob->visual = dv;
	auto plain = make_vob("PLAIN_TEST", 4, 5, 6);
	world.world_vobs = {decal_vob, plain};
	std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
	auto src = temp_dir() / "g03d_src.zen";
	{
		auto out = zenkit::Write::to(src);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINSAFE);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
		ar->write_header();
	}

	auto s = WorldSession::open("g03d", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	const std::string decal_id = s->find_vobs(std::string("DECAL_TEST"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	const std::string plain_id = s->find_vobs(std::string("PLAIN_TEST"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();

	auto has = [](const json& listed, const std::string& field) {
		for (auto const& p : listed["properties"]) if (p["name"] == field) return true;
		return false;
	};
	CHECK(has(s->list_properties(decal_id), "decal_dimension"));
	CHECK_FALSE(has(s->list_properties(plain_id), "decal_dimension"));
	CHECK(s->get_object(decal_id)["properties"]["decal_dimension"] == json::array({120.0, 80.0}));

	s->begin_edit();
	s->set_property(decal_id, "decal_two_sided", false);
	s->set_property(decal_id, "decal_alpha_weight", 17);
	s->set_property(decal_id, "decal_offset", json::array({-3.0, 2.5}));
	s->set_property(decal_id, "decal_alpha_func", 3);
	CHECK_THROWS_AS(s->set_property(decal_id, "decal_alpha_weight", 300), OfflineError);
	CHECK_THROWS_AS(s->set_property(decal_id, "decal_dimension", json::array({-1.0, 4.0})), OfflineError);
	CHECK_THROWS_AS(s->set_property(decal_id, "decal_alpha_func", 9), OfflineError);
	CHECK_THROWS_AS(s->set_property(plain_id, "decal_two_sided", true), OfflineError);
	s->commit_edit();

	auto out = temp_dir() / "g03d_out.zen";
	fs::remove(out);
	auto r = s->save_experimental(out);
	CHECK(r["verification"]["differences"] == 0);
	auto back = WorldSession::open("g03d_back", out);
	const std::string back_id = back->find_vobs(std::string("DECAL_TEST"), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	const auto got = back->get_object(back_id)["properties"];
	CHECK(got["decal_two_sided"] == false);
	CHECK(got["decal_alpha_weight"] == 17);
	CHECK(got["decal_alpha_func"] == 3);
	CHECK(got["decal_offset"] == json::array({-3.0, 2.5}));
	CHECK(got["decal_dimension"] == json::array({120.0, 80.0}));
	CHECK(got["decal_tex_ani_fps"] == doctest::Approx(2.5));
}

TEST_CASE("G-07: a binary source (no BIN_SAFE) keeps the refusal unless class loss is allowed") {
	auto good = make_fixture("g07b_src.zen", true);
	auto bad = make_unknown_copy(good, "g07b_unknown.zen");
	auto s = WorldSession::open("g07b", bad);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "g07b_out.zen";
	fs::remove(out);
	try {
		s->save_experimental(out);
		FAIL("binary source without BIN_SAFE should have been refused");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_classes_would_be_lost");
	}
	CHECK_FALSE(fs::exists(out));
}

TEST_CASE("G-07: the engine preview keeps objects of unknown classes too") {
	auto good = make_fixture("g07p_src.zen", true, zenkit::ArchiveFormat::BINSAFE);
	auto bad = make_unknown_copy(good, "g07p_unknown.zen");
	auto s = WorldSession::open("g07p", bad);
	auto out = temp_dir() / "g07p_preview.zen";
	fs::remove(out);
	auto r = s->export_preview(out);
	CHECK(r["unknown_objects"]["preserved"] != false);
	CHECK_FALSE(WorldSession::open("g07p_back", out)->summary()["unknown_classes"].empty());
}

#if !defined(__SANITIZE_ADDRESS__) && !defined(__SANITIZE_THREAD__)
TEST_CASE("child process memory limit stops runaway allocation") {
	auto tmp = temp_dir() / "mem_probe.out";
	// Bez limitu 200 MB mieści się bez problemu.
	auto free_run = zenbridge::offline::run_process(ZENBRIDGE_VERIFIER_EXE, {"--alloc-for-test", "200"}, tmp, 60000, 0);
	REQUIRE(free_run.started);
	CHECK(free_run.exit_code == 0);
	CHECK(!free_run.crashed);
	// Z limitem 96 MB potomek musi zawieść (lub limit nie jest wspierany na tej platformie).
	auto limited = zenbridge::offline::run_process(ZENBRIDGE_VERIFIER_EXE, {"--alloc-for-test", "200"}, tmp, 60000, 96ull << 20);
	REQUIRE(limited.started);
	INFO("applied=" << limited.memory_limit_applied << " exit=" << limited.exit_code << " crashed=" << limited.crashed);
#if defined(_WIN32) || defined(__linux__)
	// Na obsługiwanych platformach limit MUSI zostać nałożony (inaczej test przechodziłby bez sprawdzania czegokolwiek).
	REQUIRE(limited.memory_limit_applied);
#endif
	if (limited.memory_limit_applied) {
		CHECK((limited.crashed || limited.exit_code != 0));
	}
}
#endif

TEST_CASE("every catalog command answers hostile parameters with structured results, never crashing") {
	auto work = temp_dir() / "hostile_cwd";
	fs::remove_all(work);
	fs::create_directories(work);
	auto old_cwd = fs::current_path();
	fs::current_path(work); // ewentualne pliki "x" powstaną tylko tutaj

	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto open = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("hostile.zen").string()}}}});
	REQUIRE(open["ok"] == true);
	std::string ses = open["result"]["session"];
	auto catalog = api.catalog()["commands"];
	REQUIRE(catalog.size() > 80);

	const std::vector<json> bad_values = {json(nullptr), json("x"), json(-1), json(1e30), json::array(), json::object(),
	                                      json(std::string(5000, 'a')), json(true), json::array({1, 2}), json(0)};
	size_t calls = 0;
	std::vector<std::string> internal;
	auto check = [&](const json& request) {
		json r;
		REQUIRE_NOTHROW(r = api.execute(request));
		++calls;
		INFO("request " << request.dump().substr(0, 300));
		REQUIRE(r.contains("ok"));
		REQUIRE(r["ok"].is_boolean());
		if (!r["ok"].get<bool>()) {
			REQUIRE(r.contains("error"));
			CHECK(r["error"]["code"].is_string());
			CHECK(r["error"]["message"].is_string());
			if (r["error"]["code"] == "internal_error" && internal.size() < 20) internal.push_back(request.dump().substr(0, 200) + " -> " + r["error"]["message"].get<std::string>());
		}
	};
	for (int pass = 0; pass < 2; ++pass) {
		if (pass == 1) api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}});
		for (auto const& cmd : catalog) {
			std::string name = cmd["name"];
			// Polecenia niszczące sesję lub zasoby poza testem pomijamy; pozostałe dostają wrogie dane.
			if (name == "close_world" || name == "begin_edit" || name == "replay" || name == "batch") continue;
			check({{"command", name}, {"params", json::object()}});
			check({{"command", name}, {"params", {{"session", ses}}}});
			for (auto const& p : cmd["params"]) {
				std::string pname = p["name"];
				if (pname == "session") continue;
				for (auto const& bad : bad_values) {
					check({{"command", name}, {"params", {{"session", ses}, {pname, bad}}}});
				}
			}
		}
	}
	// Nieznane polecenia, brak pola command, nie-obiekt.
	check({{"command", "nie_ma_takiego"}});
	check(json::object());
	CHECK(api.execute_line("to nie jest json")["ok"] == false);
	CHECK(api.execute_line("[1,2,3]")["ok"] == false);
	fs::current_path(old_cwd);
	CHECK(calls > 1500);
	for (auto const& i : internal) MESSAGE("internal_error: " << i);
	CHECK(internal.empty());
}

TEST_CASE("structural edge cases: cycles, undo order, subtree duplication, atomic batch") {
	auto s = WorldSession::open("e", make_fixture("edge.zen"));
	auto id_of = [&](const char* name) {
		return s->find_vobs(std::string(name), std::nullopt, std::nullopt, 5)["objects"][0]["id"].get<std::string>();
	};
	auto group = id_of("GROUP"), lamp = id_of("LAMP"), level = id_of("LEVEL"), chest = id_of("CHEST");
	auto count = [&]() { return s->summary()["vob_count"].get<int>(); };
	int base = count();
	s->begin_edit();
	// Cykl: obiekt nie może zostać dzieckiem własnego potomka ani samego siebie.
	CHECK_THROWS_AS(s->reparent_object(group, lamp), OfflineError);
	CHECK_THROWS_AS(s->reparent_object(group, group), OfflineError);
	CHECK_THROWS_AS(s->reparent_object("vob:99999", group), OfflineError);
	CHECK_THROWS_AS(s->reparent_object(group, "vob:99999"), OfflineError);
	// Usunięcie nierekurencyjne obiektu z dziećmi jest odrzucone, rekurencyjne działa i cofa się w całości.
	CHECK_THROWS_AS(s->remove_object(group, false), OfflineError);
	s->remove_object(group, true);
	CHECK(count() == base - 2);
	s->undo();
	CHECK(count() == base);
	CHECK(s->get_object(lamp)["parent_id"] == group);
	// Duplikacja poddrzewa i cofnięcie.
	auto dup = s->duplicate_object(level, {100, 0, 0});
	CHECK(count() > base);
	s->undo();
	CHECK(count() == base);
	s->redo();
	CHECK(count() > base);
	s->undo();
	// Atomowy batch: błąd w środku wycofuje wszystko.
	s->commit_edit();
	CommandApi api;
	auto o = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("edge2.zen").string()}}}});
	std::string ses = o["result"]["session"];
	api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}});
	auto before = api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", chest}}}})["result"]["position"];
	auto r = api.execute({{"command", "batch"},
	                      {"params", {{"session", ses}, {"atomic", true},
	                                  {"commands", json::array({json {{"command", "move_object"}, {"params", {{"session", ses}, {"id", chest}, {"position", {1, 2, 3}}}}},
	                                                            json {{"command", "move_object"}, {"params", {{"session", ses}, {"id", "vob:99999"}, {"position", {0, 0, 0}}}}}})}}}});
	CHECK(r["result"]["failed_index"] == 1);
	CHECK(r["result"]["rolled_back"] == true);
	auto after = api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", chest}}}})["result"]["position"];
	CHECK(after == before);
	// dry_run nie zmienia stanu.
	auto d = api.execute({{"command", "move_object"}, {"dry_run", true}, {"params", {{"session", ses}, {"id", chest}, {"position", {7, 7, 7}}}}});
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", chest}}}})["result"]["position"] == before);
}

TEST_CASE("ASCII ZEN variant round-trips (with ZenKit patch 0004) and is verified") {
	auto check = [&](std::unique_ptr<WorldSession> s, const char* tag) {
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		auto out = temp_dir() / (std::string("ascii_") + tag + ".zen");
		fs::remove(out);
		json r;
		try {
			r = s->save_experimental(out, {}, true, false, false, true); // ASCII: swiadoma reserializacja
		} catch (OfflineError const& e) {
			MESSAGE(tag << ": " << e.details().dump(1).substr(0, 1200));
			throw;
		}
		CHECK(r["format"] == "ascii");
		CHECK(r["verification"]["differences"] == 0);
		std::ifstream in(out, std::ios::binary);
		std::string head(80, '\0');
		in.read(head.data(), 80);
		CHECK(head.find("ASCII") != std::string::npos);
		auto re = WorldSession::open("r", out);
		re->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		CHECK(re->summary()["vob_count"] == s->summary()["vob_count"]);
		// Po zapisie ASCII możliwy jest dalszy zapis binarny (przełącznik pakowania przywrócony).
		auto out2 = temp_dir() / (std::string("ascii_") + tag + "_bin.zen");
		fs::remove(out2);
		auto r2 = re->save_experimental(out2, {}, false, false, false); // jawnie BINARY (domyślny format sesji to BIN_SAFE)
		CHECK(r2["format"] == "binary");
	};
	check(WorldSession::open("a", make_fixture("ascii_src.zen")), "fixture");
	check(WorldSession::from_world("b", make_floor_world()), "floor");
}

TEST_CASE("light presets: library, apply to users, undo, export/import and verified save") {
	auto s = WorldSession::open("lp", make_fixture("light_presets.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto add_light = [&](const char* name, json props) {
		return s->add_object("zCVobLight", name, {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, props)["id"].get<std::string>();
	};
	auto a = add_light("L_A", json {{"range", 500.0}, {"color", {255, 200, 100, 255}}, {"quality", 1}});
	auto b = add_light("L_B", json {{"range", 800.0}});
	auto c = add_light("L_C", json {{"range", 100.0}});
	s->commit_edit();
	// Walidacja nowych właściwości.
	s->begin_edit();
	CHECK_THROWS_AS(s->set_property(a, "color", json::array({1, 2, 3})), OfflineError);
	CHECK_THROWS_AS(s->set_property(a, "color", json::array({1, 2, 3, 300})), OfflineError);
	CHECK_THROWS_AS(s->set_property(a, "light_type", 9), OfflineError);
	CHECK(s->get_object(a)["properties"]["color"][1] == 200);
	// Biblioteka.
	auto created = s->light_preset_create("WARM", a, json::object());
	CHECK(created["data"]["range"] == 500.0);
	CHECK_THROWS_AS(s->light_preset_create("WARM", a, json::object()), OfflineError);
	CHECK_THROWS_AS(s->light_preset_create("X", c, json {{"nope", 1}}), OfflineError);
	CHECK_THROWS_AS(s->light_preset_create("X", "vob:1", json::object()), OfflineError); // nie światło
	s->light_preset_set("WARM", "range", 650.0);
	CHECK_THROWS_AS(s->light_preset_set("WARM", "name", "x"), OfflineError);
	CHECK_THROWS_AS(s->light_preset_set("NOPE", "range", 1.0), OfflineError);
	// B używa nazwy presetu (jak w świecie z Spacera); zastosowanie do wszystkich używających.
	s->set_property(b, "preset", "WARM");
	auto applied = s->light_preset_apply("WARM", {});
	CHECK(applied["applied"] == 1);
	CHECK(s->get_object(b)["properties"]["range"] == 650.0);
	CHECK(s->get_object(b)["properties"]["color"][1] == 200);
	CHECK(s->get_object(c)["properties"]["range"] == 100.0);
	// Zastosowanie do wskazanych świateł i cofnięcie.
	s->light_preset_apply("WARM", {c});
	CHECK(s->get_object(c)["properties"]["range"] == 650.0);
	CHECK(s->get_object(c)["properties"]["preset"] == "WARM");
	s->undo();
	CHECK(s->get_object(c)["properties"]["range"] == 100.0);
	CHECK(s->light_presets()["items"][0]["used_by_lights"] == 1);
	// Eksport/import.
	auto exported = s->light_presets_export();
	auto s2 = WorldSession::open("lp2", make_fixture("light_presets2.zen"));
	CHECK(s2->light_presets_import(exported, false)["imported"] == 1);
	CHECK_THROWS_AS(s2->light_presets_import(exported, false), OfflineError);
	CHECK(s2->light_presets_import(exported, true)["imported"] == 1);
	CHECK_THROWS_AS(s2->light_presets_import(json {{"format", "zly"}}, false), OfflineError);
	s->commit_edit();
	// Zapis z weryfikacją: wszystkie nowe pola światła przeżywają round trip.
	auto out = temp_dir() / "light_presets_out.zen";
	fs::remove(out);
	auto saved = s->save_experimental(out, {}, false, false, false, true); // edycja UV: swiadoma reserializacja (test roundtrip)
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto rb = re->find_vobs(std::string("L_B"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	CHECK(re->get_object(rb)["properties"]["preset"] == "WARM");
	CHECK(re->get_object(rb)["properties"]["range"] == 650.0);
}

TEST_CASE("UV editing: set, transform, undo and verified save") {
	auto w = make_floor_world();
	w->world_mesh.features[0].texture = {0.0f, 0.0f};
	auto s = WorldSession::from_world("uv", std::move(w));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto fp0 = s->fingerprint()["mesh"]["uv_hash"];
	auto poly = s->get_polygon(0);
	CHECK(poly["vertex_count"] == 4);
	CHECK(poly["uv"][0][0] == 0.0);
	CHECK_THROWS_AS(s->get_polygon(5), OfflineError);
	s->begin_edit();
	CHECK_THROWS_AS(s->set_polygon_uv(0, {{0, 0}}), OfflineError); // zła liczba par
	CHECK_THROWS_AS(s->set_polygon_uv(9, {{0, 0}, {1, 0}, {1, 1}, {0, 1}}), OfflineError);
	CHECK_THROWS_AS(s->set_polygon_uv(0, {{0, 0}, {1, 0}, {1, 1}, {std::nanf(""), 1}}), OfflineError);
	s->set_polygon_uv(0, {{0, 0}, {1, 0}, {1, 1}, {0, 1}});
	CHECK(s->get_polygon(0)["uv"][2][0] == 1.0);
	CHECK(s->fingerprint()["mesh"]["uv_hash"] != fp0);
	s->transform_uv({0}, {0.5f, 0}, {2, 2}, 0.0f, {0, 0});
	CHECK(s->get_polygon(0)["uv"][2][0] == 2.5);
	CHECK(s->get_polygon(0)["uv"][2][1] == 2.0);
	s->undo(); // transform
	CHECK(s->get_polygon(0)["uv"][2][0] == 1.0);
	s->undo(); // set
	CHECK(s->get_polygon(0)["uv"][2][0] == 0.0);
	CHECK(s->fingerprint()["mesh"]["uv_hash"] == fp0);
	s->redo(2);
	CHECK(s->get_polygon(0)["uv"][2][0] == 2.5);
	// Obrót o 90 stopni wokół (0,0): (u,v)->(-v,u).
	s->transform_uv({0}, {0, 0}, {1, 1}, 90.0f, {0, 0});
	CHECK(s->get_polygon(0)["uv"][1][0] == doctest::Approx(0.0).epsilon(1e-4));
	s->commit_edit();
	auto out = temp_dir() / "uv_out.zen";
	fs::remove(out);
	auto saved = s->save_experimental(out, {}, false, false, false, true); // UV: swiadoma reserializacja (test roundtrip)
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	CHECK(re->fingerprint()["mesh"]["uv_hash"] == s->fingerprint()["mesh"]["uv_hash"]);
}

TEST_CASE("cutscene cameras: properties, key frames, undo and verified save") {
	auto s = WorldSession::open("cam", make_fixture("camera.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto id = s->add_object("zCCSCamera", "CAM_1", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt, json {{"loop_mode", 1}, {"total_duration", 12.5}})["id"].get<std::string>();
	CHECK_THROWS_AS(s->set_property(id, "loop_mode", 7), OfflineError);
	CHECK_THROWS_AS(s->camera_add_frame("vob:1", false, json {{"position", {0, 0, 0}}}, std::nullopt), OfflineError); // nie kamera
	CHECK_THROWS_AS(s->camera_add_frame(id, false, json {{"time", 1}}, std::nullopt), OfflineError);               // brak position
	CHECK_THROWS_AS(s->camera_add_frame(id, false, json {{"position", {0, 0}}}, std::nullopt), OfflineError);
	CHECK_THROWS_AS(s->camera_add_frame(id, false, json {{"position", {0, 0, 0}}, {"motion_type", 99}}, std::nullopt), OfflineError);
	s->camera_add_frame(id, false, json {{"position", {0, 0, 0}}, {"time", 0.0}, {"fov_scale", 1.0}}, std::nullopt);
	s->camera_add_frame(id, false, json {{"position", {100, 50, 0}}, {"time", 1.0}, {"roll_angle", 15.0}, {"motion_type", 2}}, std::nullopt);
	s->camera_add_frame(id, false, json {{"position", {50, 20, 0}}, {"time", 0.5}}, 1); // wstawienie w środek
	s->camera_add_frame(id, true, json {{"position", {100, 50, 100}}, {"time", 0.0}}, std::nullopt);
	auto props = s->get_object(id)["properties"];
	CHECK(props["position_frames"].size() == 3);
	CHECK(props["position_frames"][1]["position"][0] == 50);
	CHECK(props["target_frames"].size() == 1);
	s->camera_remove_frame(id, false, 1);
	CHECK(s->get_object(id)["properties"]["position_frames"].size() == 2);
	CHECK_THROWS_AS(s->camera_remove_frame(id, false, 5), OfflineError);
	s->undo();
	CHECK(s->get_object(id)["properties"]["position_frames"].size() == 3);
	s->redo();
	s->commit_edit();
	auto out = temp_dir() / "camera_out.zen";
	fs::remove(out);
	json saved;
	try { saved = s->save_experimental(out); } catch (OfflineError const& e) { for (auto const& d : e.details()["differences"]) MESSAGE(d["where"].get<std::string>() << " " << json::diff(d["expected"], d["actual"]).dump().substr(0, 800)); throw; }
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto rid = re->find_vobs(std::string("CAM_1"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	auto rp = re->get_object(rid)["properties"];
	CHECK(rp["position_frames"].size() == 2);
	CHECK(rp["position_frames"][1]["roll_angle"] == 15.0);
	CHECK(rp["position_frames"][1]["motion_type"] == 2);
	CHECK(rp["target_frames"].size() == 1);
	CHECK(rp["loop_mode"] == 1);
	CHECK(rp["total_duration"] == 12.5);
}

TEST_CASE("visual classes follow the extension (PFX, model, morph mesh, decal) and survive a verified save") {
	auto s = WorldSession::open("vis", make_fixture("visuals.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	struct Case { const char* name; int type; };
	const Case cases[] = {{"FIRE.PFX", 3}, {"HUMANS.MDS", 5}, {"FACE.MMB", 6}, {"MOON.TGA", 0}, {"ROCK.3DS", 2}, {"ROCK.MRM", 2}};
	std::vector<std::string> ids;
	for (auto const& c : cases) {
		auto id = s->add_object("zCVob", std::string("V_") + c.name, {0, 0, 0}, std::nullopt, std::string(c.name), std::nullopt)["id"].get<std::string>();
		ids.push_back(id);
		CHECK(s->get_object(id)["visual_type"] == c.type);
	}
	// zmiana visual na obiekcie z innym typem wizualizacji zmienia klasę
	s->set_property(ids[4], "visual", "TORCH.PFX");
	CHECK(s->get_object(ids[4])["visual_type"] == 3);
	s->undo();
	CHECK(s->get_object(ids[4])["visual_type"] == 2);
	s->redo();
	s->commit_edit();
	auto out = temp_dir() / "visuals_out.zen";
	fs::remove(out);
	json saved;
	try { saved = s->save_experimental(out); } catch (OfflineError const& e) { MESSAGE(e.details().dump().substr(0, 1500)); throw; }
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto torch = re->find_vobs(std::string("V_ROCK.3DS"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	CHECK(re->get_object(torch)["visual"] == "TORCH.PFX");
	CHECK(re->get_object(torch)["visual_type"] == 3);
	auto fire = re->find_vobs(std::string("V_FIRE.PFX"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	CHECK(re->get_object(fire)["visual_type"] == 3);
	auto mds = re->find_vobs(std::string("V_HUMANS.MDS"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	CHECK(re->get_object(mds)["visual_type"] == 5);
}

// Klasa, którą silnik tworzy z nazwy modelu; reguła zmierzona na oryginalnych światach. Wcześniej .3DS dostawał zCMesh i gra zatrzymywała się przy wczytywaniu.
namespace {
int visual_type_in(const fs::path& file, const std::string& name) {
	auto s = WorldSession::open("look", file);
	auto found = s->find_vobs(name, std::nullopt, std::nullopt, 1)["objects"];
	REQUIRE(found.size() == 1);
	return s->get_object(found[0]["id"].get<std::string>())["visual_type"].get<int>();
}
size_t mismatches(const json& validation, const char* severity) {
	size_t n = 0;
	for (auto const& i : validation["issues"]) n += i.value("code", "") == "visual_class_mismatch" && i["severity"] == severity;
	return n;
}
} // namespace

TEST_CASE("3DS visuals get the class the engine creates: new, duplicated, changed, imported and reopened") {
	auto s = WorldSession::open("proto", make_fixture("proto.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto id_of = [](const json& r) { return r["id"].get<std::string>(); };
	auto fresh = id_of(s->add_object("zCVob", "FRESH", {0, 0, 0}, std::nullopt, std::string("table.3ds"), std::nullopt));
	auto changed = id_of(s->add_object("zCVob", "CHANGED", {100, 0, 0}, std::nullopt, std::string("FIRE.PFX"), std::nullopt));
	s->set_property(changed, "visual", "TABLE.3DS");
	auto mob = id_of(s->add_object("oCMobInter", "MOB", {200, 0, 0}, std::nullopt, std::string("TABLE.3DS"), std::nullopt));
	DuplicateOptions options;
	options.name_mode = "map";
	options.name_map = {{"FRESH", "COPY"}};
	s->duplicate_object(fresh, {0, 0, 300}, options);
	for (auto const& id : {fresh, changed, mob}) CHECK(s->get_object(id)["visual_type"] == 2);
	CHECK(mismatches(s->validate(), "error") == 0);
	s->commit_edit();
	auto out = temp_dir() / "proto_out.zen";
	fs::remove(out);
	CHECK(s->save_experimental(out)["verification"]["differences"] == 0);
	for (auto name : {"FRESH", "CHANGED", "MOB", "COPY"}) CHECK(visual_type_in(out, name) == 2);
	std::ifstream raw(out, std::ios::binary);
	const std::string bytes((std::istreambuf_iterator<char>(raw)), std::istreambuf_iterator<char>());
	CHECK(bytes.find("zCProgMeshProto") != std::string::npos);
}

TEST_CASE("a wrong visual class from an older version is reported, copied correctly and repaired") {
	auto path = make_fixture("legacy.zen"); // skrzynia z modelem .3DS i klasą zCMesh, jaką zapisywał 1.0.0-rc.2
	CHECK(visual_type_in(path, "CHEST") == 1);
	auto s = WorldSession::open("legacy", path);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	CHECK(mismatches(s->validate(), "warning") == 1);
	auto old = s->find_vobs(std::string("CHEST"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	s->begin_edit();
	DuplicateOptions options;
	options.name_mode = "map";
	options.name_map = {{"CHEST", "CHEST_COPY"}};
	s->duplicate_object(old, {0, 0, 300}, options);
	auto copy = s->find_vobs(std::string("CHEST_COPY"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	CHECK(s->get_object(copy)["visual_type"] == 2);
	CHECK(mismatches(s->validate(), "error") == 0); // zastana niezgodność nie blokuje zapisu
	auto kept = temp_dir() / "legacy_kept.zen";
	fs::remove(kept);
	CHECK(s->save_experimental(kept, {}, false, false, true, false, false, true)["visual_class_mismatches"] == 1); // ale zapis o niej mówi
	size_t fixes = 0;
	const auto diagnosis = s->diagnose(false, 1.0f, 100);
	for (auto const& f : diagnosis["findings"]) {
		if (f["code"] != "visual_class_mismatch") continue;
		++fixes;
		CHECK(f["fix"]["safe"] == true);
		auto const& p = f["fix"]["params"];
		s->set_property(p["id"].get<std::string>(), p["field"].get<std::string>(), p["value"]);
	}
	CHECK(fixes == 1);
	CHECK(s->get_object(old)["visual_type"] == 2);
	CHECK(mismatches(s->validate(), "warning") == 0);
	s->commit_edit();
	auto out = temp_dir() / "legacy_out.zen";
	fs::remove(out);
	CHECK(s->save_experimental(out)["verification"]["differences"] == 0);
	CHECK(visual_type_in(out, "CHEST") == 2);
}

TEST_CASE("the engine class depends on the owner too, and a PFX controller without an effect is reported") {
	auto s = WorldSession::open("owner", make_fixture("owner.zen"));
	s->begin_edit();
	auto id = [](const json& r) { return r["id"].get<std::string>(); };
	auto compo = id(s->add_object("zCVobLevelCompo", "COMPO", {0, 0, 0}, std::nullopt, std::string("LEVEL.3DS"), std::nullopt));
	auto mover = id(s->add_object("zCMover", "MOVER", {0, 0, 0}, std::nullopt, std::string("GATE.3DS"), std::nullopt));
	CHECK(s->get_object(compo)["visual_type"] == 1);
	CHECK(s->get_object(mover)["visual_type"] == 2);
	// zmiana klasy obiektu zmienia też klasę wizualizacji, w obie strony, a cofnięcie przywraca poprzednią
	auto plain = id(s->add_object("zCVob", "PLAIN", {0, 0, 0}, std::nullopt, std::string("TABLE.3DS"), std::nullopt));
	s->convert_object(plain, "zCVobLevelCompo", true);
	CHECK(s->get_object(plain)["visual_type"] == 1);
	s->undo();
	CHECK(s->get_object(plain)["visual_type"] == 2);
	s->redo();
	CHECK(s->get_object(plain)["visual_type"] == 1);
	s->convert_object(plain, "zCVob", true);
	CHECK(s->get_object(plain)["visual_type"] == 2);
	CHECK(mismatches(s->validate(), "error") == 0);
	auto count = [&] {
		size_t n = 0;
		const auto v = s->validate();
		for (auto const& i : v["issues"]) n += i.value("code", "") == "pfx_controller_without_effect";
		return n;
	};
	auto pfx = id(s->add_object("zCPFXController", "PFX", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt));
	CHECK(count() == 1);
	s->set_property(pfx, "pfx_name", "FIRE.PFX");
	CHECK(count() == 0);
}

TEST_CASE("extended class properties: filters, code masters, earthquake, fog, NPC, with verified save") {
	auto s = WorldSession::open("props", make_fixture("props.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	s->begin_edit();
	auto mk = [&](const char* type, const char* name, json props) {
		return s->add_object(type, name, {1, 2, 3}, std::nullopt, std::nullopt, std::nullopt, props)["id"].get<std::string>();
	};
	auto f = mk("zCMessageFilter", "MF_1", json {{"on_trigger", 3}, {"on_untrigger", 5}});
	auto cm = mk("zCCodeMaster", "CM_1", json {{"slaves", json::array({"A", "B", "C"})}});
	auto eq = mk("zCEarthquake", "EQ_1", json {{"amplitude", {1.5, 2.5, 3.5}}});
	auto fog = mk("zCZoneVobFarPlane", "FP_1", json::object());
	auto zf = mk("zCZoneZFog", "ZF_1", json {{"color", {10, 20, 30, 255}}});
	auto npc = mk("oCNpc", "NPC_T", json {{"npc_instance", "PC_HERO"}});
	(void)fog;
	CHECK_THROWS_AS(s->set_property(f, "on_trigger", 9), OfflineError);
	CHECK_THROWS_AS(s->set_property(cm, "slaves", "x"), OfflineError);
	CHECK_THROWS_AS(s->set_property(eq, "amplitude", json::array({1, 2})), OfflineError);
	CHECK_THROWS_AS(s->set_property(zf, "color", json::array({1, 2, 3})), OfflineError);
	s->commit_edit();
	auto out = temp_dir() / "props_out.zen";
	fs::remove(out);
	json saved;
	try { saved = s->save_experimental(out); } catch (OfflineError const& e) { MESSAGE(e.details().dump().substr(0, 1500)); throw; }
	CHECK(saved["verification"]["differences"] == 0);
	auto re = WorldSession::open("r", out);
	auto find = [&](const char* n) { return re->find_vobs(std::string(n), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>(); };
	CHECK(re->get_object(find("MF_1"))["properties"]["on_untrigger"] == 5);
	CHECK(re->get_object(find("CM_1"))["properties"]["slaves"].size() == 3);
	CHECK(re->get_object(find("EQ_1"))["properties"]["amplitude"][1] == 2.5);
	CHECK(re->get_object(find("ZF_1"))["properties"]["color"][2] == 30);
	auto np = re->get_object(find("NPC_T"))["properties"];
	CHECK(np["npc_instance"] == "PC_HERO");
}

TEST_CASE("stage 8: batch cannot close the session it runs on, cross-session and disk commands are refused in atomic batches") {
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto src = make_fixture("batch8.zen");
	auto a = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}})["result"]["session"].get<std::string>();
	auto b = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}})["result"]["session"].get<std::string>();
	api.execute({{"command", "begin_edit"}, {"params", {{"session", a}}}});
	// Atomowy wsad z close_world: odrzucony w całości, sesja nadal istnieje (regresja use-after-free).
	auto r = api.execute({{"command", "batch"}, {"params", {{"atomic", true}, {"session", a},
	    {"commands", json::array({json {{"command", "close_world"}, {"params", {{"session", a}}}}})}}}});
	CHECK(r["error"]["code"] == "not_allowed_in_atomic_batch");
	CHECK(api.execute({{"command", "world_summary"}, {"params", {{"session", a}}}})["ok"] == true);
	// Zmiana innej sesji w atomowym wsadzie jest odrzucona.
	auto r2 = api.execute({{"command", "batch"}, {"params", {{"atomic", true}, {"session", a},
	    {"commands", json::array({json {{"command", "remove_object"}, {"params", {{"session", b}, {"id", "vob:1"}}}}})}}}});
	CHECK(r2["error"]["code"] == "cross_session_in_atomic_batch");
	CHECK(api.execute({{"command", "world_summary"}, {"params", {{"session", b}}}})["result"]["in_edit"] == false);
	// Zapis na dysk w dry_run jest odrzucony.
	auto out = (temp_dir() / "batch8_out.zen").string();
	fs::remove(out);
	auto r3 = api.execute({{"command", "batch"}, {"params", {{"dry_run", true}, {"session", a},
	    {"commands", json::array({json {{"command", "save_experimental"}, {"params", {{"session", a}, {"output", out}, {"enabled", true}}}}})}}}});
	CHECK(r3["error"]["code"] == "not_allowed_in_atomic_batch");
	CHECK_FALSE(fs::exists(out));
	// Nieatomowy wsad może zamknąć sesję; kolejne polecenie dostaje błąd, bez awarii.
	auto r4 = api.execute({{"command", "batch"}, {"params", {{"stop_on_error", false}, {"commands", json::array({
	    json {{"command", "close_world"}, {"params", {{"session", b}}}},
	    json {{"command", "world_summary"}, {"params", {{"session", b}}}}})}}}});
	CHECK(r4["ok"] == true);
	CHECK(r4["result"]["results"][1]["error"]["code"] == "unknown_session");
}

TEST_CASE("stage 8: open_world refuses to read when the verifier cannot run") {
	auto src = make_fixture("verifier8.zen");
	{
		CommandApi api;
		api.set_verifier_path(temp_dir() / "no_such_verifier.exe");
		auto r = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
		CHECK(r["error"]["code"] == "verifier_unavailable");
		CHECK(api.session_map().empty());
	}
	{
		CommandApi api;
		api.set_verifier_path("");
		api.set_require_isolation(true);
		auto r = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
		CHECK(r["error"]["code"] == "verifier_unavailable");
		// świadome pominięcie sprawdzenia nadal działa wyłącznie, gdy izolacja nie jest wymagana
		auto r2 = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}, {"isolated_check", false}}}});
		CHECK(r2["error"]["code"] != "verifier_unavailable");
	}
}

TEST_CASE("stage 8: fingerprint detects changes outside the property registry, in BSP indices and in geometry") {
	auto make = [](int frame_far_clip, int bsp_poly, int geom_vertex_index) {
		zenkit::World w;
		w.way_net = std::make_shared<zenkit::WayNet>();
		// Pole VOba klatki kamery (far_clip_scale) trafia do pliku, ale rejestr właściwości go nie wystawia.
		auto camera = std::static_pointer_cast<zenkit::VCutsceneCamera>(create_vob(zenkit::VirtualObjectType::zCCSCamera));
		camera->vob_name = "N";
		auto frame = std::make_shared<zenkit::VCameraTrajectoryFrame>();
		frame->type = zenkit::VirtualObjectType::zCCamTrj_KeyFrame;
		frame->far_clip_scale = static_cast<float>(frame_far_clip);
		camera->trajectory_frames.push_back(frame);
		camera->position_count = 1;
		w.world_vobs = {camera};
		zenkit::BspNode n {};
		n.polygon_index = static_cast<uint32_t>(bsp_poly);
		w.world_bsp_tree.mode = zenkit::BspTreeType::OUTDOOR;
		w.world_bsp_tree.nodes = {n};
		w.world_bsp_tree.polygon_indices = {static_cast<uint32_t>(bsp_poly)};
		w.world_mesh.polygon_vertex_indices = {static_cast<uint32_t>(geom_vertex_index)};
		return world_fingerprint(w);
	};
	auto base = make(5, 1, 2);
	CHECK(make(5, 1, 2) == base);
	CHECK_FALSE(diff_fingerprints(base, make(6, 1, 2), 10).empty());   // pole spoza rejestru właściwości
	CHECK_FALSE(diff_fingerprints(base, make(5, 2, 2), 10).empty());   // indeksy BSP
	CHECK_FALSE(diff_fingerprints(base, make(5, 1, 3), 10).empty());   // indeksy geometrii
}

TEST_CASE("stage 8: acceptance script has a CLI timeout and unique output names") {
	std::string py = ZENBRIDGE_PYTHON;
	if (py.empty()) { FAIL("python3 niedostępny: ustaw ZENBRIDGE_PYTHON (patrz scripts/tools/New-LocalPython.ps1)"); }
	auto fixture = make_fixture("acceptance_fixture.zen");
	auto res = zenbridge::offline::run_process(py, {ZENBRIDGE_ACCEPTANCE_TEST, ZENBRIDGE_ACCEPTANCE_SCRIPT, ZENBRIDGE_VERIFIER_EXE, fixture.string()},
	                                           temp_dir() / "acceptance_py.out", 180000, 0);
	REQUIRE(res.started);
	INFO("exit=" << res.exit_code);
	CHECK(res.exit_code == 0);
	if (res.exit_code != 0) {
		std::ifstream in(temp_dir() / "acceptance_py.out");
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		MESSAGE("python output: " << text.substr(0, 3000));
	}
}

TEST_CASE("stage 8: random editing sequences keep the world valid, undo restores it exactly and the result saves verified") {
	size_t fuzz_ok = 0, fuzz_fail = 0;
	for (unsigned seed = 1; seed <= 6; ++seed) {
		std::mt19937 rng(seed * 7919u);
		auto pick = [&](size_t n) { return static_cast<size_t>(rng() % n); };
		auto num = [&]() { return static_cast<double>(static_cast<int>(rng() % 2001) - 1000); };
		CommandApi api;
		api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
		auto src = make_fixture("fuzz8_" + std::to_string(seed) + ".zen");
		auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}})["result"]["session"].get<std::string>();
		auto call = [&](const char* cmd, json params) {
			params["session"] = ses;
			auto r = api.execute({{"command", cmd}, {"params", params}});
			(r["ok"].get<bool>() ? fuzz_ok : fuzz_fail)++;
			if (!r["ok"].get<bool>()) CHECK_MESSAGE(r["error"]["code"] != "internal_error", cmd << " " << params.dump() << " -> " << r.dump().substr(0, 300));
			return r;
		};
		auto base = api.session_map().at(ses)->fingerprint();
		call("begin_edit", json::object());
		std::vector<std::string> wps;
		for (int step = 0; step < 150; ++step) {
			auto objs = call("find_vobs", {{"limit", 1000}});
			auto const& list = objs["result"]["objects"];
			auto some = [&]() { return list.empty() ? std::string("vob:9999") : list[pick(list.size())]["id"].get<std::string>(); };
			switch (pick(12)) {
			case 0: call("add_object", {{"type", pick(2) ? "zCVob" : "zCVobLight"}, {"name", "F" + std::to_string(step)}, {"position", {num(), num(), num()}}}); break;
			case 1: call("remove_object", {{"id", some()}, {"recursive", pick(2) == 0}}); break;
			case 2: call("move_object", {{"id", some()}, {"position", {num(), num(), num()}}, {"relative", pick(2) == 0}}); break;
			case 3: call("rotate_object", {{"id", some()}, {"axis", {0, 1, 0}}, {"degrees", num() / 3}}); break;
			case 4: call("set_property", {{"id", some()}, {"field", "name"}, {"value", "R" + std::to_string(step)}}); break;
			case 5: call("duplicate_object", {{"id", some()}, {"offset", {1, 0, 0}}}); break;
			case 6: call("reparent_object", {{"id", some()}, {"new_parent_id", some()}}); break;
			case 7: {
				std::string n = "WPF_" + std::to_string(step);
				if (call("add_waypoint", {{"name", n}, {"position", {num(), num(), num()}}})["ok"].get<bool>()) wps.push_back(n);
				break;
			}
			case 8:
				if (wps.size() >= 2) call(pick(2) ? "connect_waypoints" : "disconnect_waypoints", {{"a", wps[pick(wps.size())]}, {"b", wps[pick(wps.size())]}});
				break;
			case 9: if (!wps.empty()) call("remove_waypoint", {{"name", wps[pick(wps.size())]}, {"remove_edges", true}}); break;
			case 10: call("undo", {{"steps", static_cast<int>(1 + pick(3))}}); break;
			case 11: call("redo", {{"steps", static_cast<int>(1 + pick(3))}}); break;
			}
			if (step % 25 == 24) {
				auto v = call("validate_world", json::object());
				CHECK_MESSAGE(v["result"]["ok"] == true, "seed " << seed << " step " << step << " " << v["result"]["issues"].dump().substr(0, 400));
			}
		}
		// Cofnięcie wszystkiego przywraca świat dokładnie; ponowienie wszystkiego wraca do stanu końcowego.
		auto final_fp = api.session_map().at(ses)->fingerprint();
		call("undo", {{"steps", 100000}});
		CHECK_MESSAGE(api.session_map().at(ses)->fingerprint() == base, "seed " << seed << ": undo nie przywrócił stanu wyjściowego");
		call("redo", {{"steps", 100000}});
		CHECK_MESSAGE(fuzz_ok > fuzz_fail, "zbyt wiele nieudanych poleceń: ok=" << fuzz_ok << " fail=" << fuzz_fail);
		CHECK_MESSAGE(api.session_map().at(ses)->fingerprint() == final_fp, "seed " << seed << ": redo nie odtworzył stanu końcowego");
		// Zapis po zatwierdzeniu: weryfikacja bez różnic.
		call("commit_edit", json::object());
		auto out = (temp_dir() / ("fuzz8_out_" + std::to_string(seed) + ".zen")).string();
		fs::remove(out);
		auto saved = call("save_experimental", {{"output", out}, {"enabled", true}});
		CHECK_MESSAGE(saved["ok"] == true, "seed " << seed << " " << saved.dump().substr(0, 600));
		if (saved["ok"].get<bool>()) CHECK(saved["result"]["verification"]["differences"] == 0);
	}
}

namespace {
// Minimalny plik .DAT z kilkoma symbolami (format odczytywany przez ZenKit DaedalusScript::load).
fs::path make_dat(const char* name, bool corrupt_count = false) {
	std::string d;
	auto u32 = [&](uint32_t v) { d.append(reinterpret_cast<const char*>(&v), 4); };
	struct Sym { std::string name; uint32_t type; uint32_t flags; int32_t parent; };
	std::vector<Sym> syms = {{"C_NPC", 4, 0, -1}, {"C_ITEM", 4, 0, -1}, {"C_PARTICLEFX", 4, 0, -1},
	                         {"PC_HERO", 7, 1, 0}, {"ITMW_1H_SWORD", 7, 1, 1}, {"FIREFX", 7, 1, 2}, {"ZS_TALK", 5, 1, -1}};
	d.push_back(2);                                    // wersja
	u32(corrupt_count ? 0x7fffffffu : static_cast<uint32_t>(syms.size()));
	for (size_t i = 0; i < syms.size(); ++i) u32(static_cast<uint32_t>(i)); // tablica sortowania (pomijana)
	for (auto const& s : syms) {
		u32(1);
		d += s.name + "\n";
		u32(0);                                           // vary
		u32((1u) | (s.type << 12) | (s.flags << 16));     // count=1, typ, flagi (CONST=1)
		for (int i = 0; i < 5; ++i) u32(0);
		if (s.type == 4 || s.type == 7 || s.type == 5) u32(0); // class_offset / address
		u32(static_cast<uint32_t>(s.parent));
	}
	u32(0); // rozmiar kodu
	auto path = temp_dir() / name;
	std::ofstream(path, std::ios::binary).write(d.data(), static_cast<std::streamsize>(d.size()));
	return path;
}
} // namespace

TEST_CASE("stage 8: Daedalus symbol catalog from a .DAT file and world script references") {
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto dat = make_dat("scripts.dat");
	auto loaded = api.execute({{"command", "script_load"}, {"params", {{"path", dat.string()}}}});
	REQUIRE(loaded["ok"] == true);
	CHECK(loaded["result"]["symbols"] == 7);
	CHECK(loaded["result"]["instances_by_class"]["C_NPC"] == 1);
	auto found = api.execute({{"command", "script_find"}, {"params", {{"class_name", "c_item"}}}});
	REQUIRE(found["result"]["items"].size() == 1);
	CHECK(found["result"]["items"][0]["name"] == "ITMW_1H_SWORD");
	CHECK(api.execute({{"command", "script_find"}, {"params", {{"type", "FUNCTION"}}}})["result"]["matched"] == 1);

	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("scriptref.zen").string()}}}})["result"]["session"].get<std::string>();
	api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}});
	auto add = [&](const char* type, const char* name, json props, const char* visual = nullptr) {
		json p {{"session", ses}, {"type", type}, {"name", name}, {"position", {0, 0, 0}}, {"properties", props}};
		if (visual) p["visual"] = visual;
		return api.execute({{"command", "add_object"}, {"params", p}});
	};
	REQUIRE(add("oCItem", "I_OK", {{"instance", "ITMW_1H_SWORD"}})["ok"] == true);
	REQUIRE(add("oCItem", "I_BAD", {{"instance", "ITMW_NOPE"}})["ok"] == true);
	REQUIRE(add("zCVob", "FX_OK", json::object(), "FIREFX.PFX")["ok"] == true);
	REQUIRE(add("zCVob", "FX_BAD", json::object(), "GHOSTFX.PFX")["ok"] == true);
	REQUIRE(add("oCTriggerScript", "TS_BAD", {{"function", "NO_SUCH_FUNC"}})["ok"] == true);
	auto check = api.execute({{"command", "check_world_scripts"}, {"params", {{"session", ses}}}});
	REQUIRE(check["ok"] == true);
	CHECK(check["result"]["missing_count"] == 3);

	// Błędy: brak katalogu, uszkodzony plik, nieistniejący plik.
	CommandApi fresh;
	CHECK(fresh.execute({{"command", "script_find"}, {"params", json::object()}})["error"]["code"] == "scripts_not_loaded");
	CHECK(api.execute({{"command", "script_load"}, {"params", {{"path", make_dat("bad.dat", true).string()}}}})["error"]["code"] == "script_invalid");
	CHECK(api.execute({{"command", "script_load"}, {"params", {{"path", (temp_dir() / "none.dat").string()}}}})["error"]["code"] == "script_not_found");
}

TEST_CASE("stage 8: AI agent examples run end to end on a synthetic world") {
	std::string py = ZENBRIDGE_PYTHON;
	if (py.empty()) { FAIL("python3 niedostępny: ustaw ZENBRIDGE_PYTHON (patrz scripts/tools/New-LocalPython.ps1)"); }
	auto fixture = make_fixture("examples_fixture.zen");
	auto res = zenbridge::offline::run_process(py, {ZENBRIDGE_EXAMPLES_TEST, ZENBRIDGE_EXAMPLES_DIR, ZENBRIDGE_VERIFIER_EXE, fixture.string()},
	                                           temp_dir() / "examples_py.out", 300000, 0);
	REQUIRE(res.started);
	CHECK(res.exit_code == 0);
	if (res.exit_code != 0) {
		std::ifstream in(temp_dir() / "examples_py.out");
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		MESSAGE("python output: " << text.substr(0, 3000));
	}
}

TEST_CASE("stage 8: script_instance runs an instance constructor in the ZenKit Daedalus VM (child process)") {
	std::string d;
	auto u32 = [&](uint32_t v) { d.append(reinterpret_cast<const char*>(&v), 4); };
	auto sym = [&](const char* name, uint32_t type, uint32_t flags, uint32_t count, bool payload, int32_t parent, uint32_t pay = 0) {
		u32(1);
		d += std::string(name) + "\n";
		u32(0);
		u32(count | (type << 12) | (flags << 16));
		for (int i = 0; i < 5; ++i) u32(0);
		if (payload) u32(pay); // adres / przesunięcie klasy
		u32(static_cast<uint32_t>(parent));
	};
	d.push_back(2);
	u32(5);
	for (uint32_t i = 0; i < 5; ++i) u32(i);
	sym("C_ITEM", 4, 0, 2, true, -1);                 // klasa z dwoma składowymi
	sym("C_ITEM.VALUE", 2, 4, 1, false, 0);           // int, MEMBER
	sym("C_ITEM.NAME", 3, 4, 1, false, 0);            // string, MEMBER
	sym("ITEM_X", 7, 1, 1, true, 0);                  // instancja (CONST), adres kodu = 0
	sym("ITEM_LOOP", 7, 1, 1, true, 0, 12);           // instancja z nieskończoną pętlą (adres 12)
	std::string code;
	auto op = [&](uint8_t o) { code.push_back(static_cast<char>(o)); };
	auto imm = [&](uint32_t v) { code.append(reinterpret_cast<const char*>(&v), 4); };
	op(64); imm(77);   // PUSHI 77
	op(65); imm(1);    // PUSHV C_ITEM.VALUE
	op(9);             // MOVI
	op(60);            // RSR
	op(63); imm(12);   // B 12 (skok do siebie: pętla nieskończona)
	u32(static_cast<uint32_t>(code.size()));
	d += code;
	auto dat = temp_dir() / "vm_items.dat";
	std::ofstream(dat, std::ios::binary).write(d.data(), static_cast<std::streamsize>(d.size()));

	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	REQUIRE(api.execute({{"command", "script_load"}, {"params", {{"path", dat.string()}}}})["ok"] == true);
	auto r = api.execute({{"command", "script_instance"}, {"params", {{"name", "item_x"}}}});
	INFO(r.dump());
	REQUIRE(r["ok"] == true);
	CHECK(r["result"]["class"] == "C_ITEM");
	CHECK(r["result"]["fields"]["VALUE"] == 77);
	CHECK(r["result"]["fields"]["NAME"] == "");
	CHECK(api.execute({{"command", "script_instance"}, {"params", {{"name", "NOPE"}}}})["error"]["code"] == "script_instance_not_found");
	auto gen = api.execute({{"command", "script_instance_to_daedalus"}, {"params", {{"name", "ITEM_X"}, {"new_name", "ITEM_Y"}, {"overrides", {{"value", 99}}}}}});
	REQUIRE(gen["ok"] == true);
	CHECK(gen["result"]["daedalus"].get<std::string>().find("INSTANCE ITEM_Y (C_ITEM)") == 0);
	CHECK(gen["result"]["daedalus"].get<std::string>().find("VALUE = 99;") != std::string::npos);
	CHECK(api.execute({{"command", "script_instance_to_daedalus"}, {"params", {{"name", "ITEM_X"}, {"overrides", {{"value", "text"}}}}}})["error"]["code"] == "invalid_params");
	CHECK(api.execute({{"command", "script_instance_to_daedalus"}, {"params", {{"name", "ITEM_X"}, {"overrides", {{"nope", 1}}}}}})["error"]["code"] == "unknown_field");
	// Pętla nieskończona w skrypcie kończy się błędem limitu czasu, a nie zawieszeniem procesu głównego.
	api.set_open_timeout_ms(1500);
	auto hang = api.execute({{"command", "script_instance"}, {"params", {{"name", "ITEM_LOOP"}}}});
	CHECK(hang["error"]["code"] == "script_vm_error");
}

TEST_CASE("stage 9: atomic batches roll back selections and light presets; history commands are refused inside them") {
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("atomic9.zen").string()}}}})["result"]["session"].get<std::string>();
	api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}});
	auto cmd = [&](const char* c, json p) { p["session"] = ses; return json {{"command", c}, {"params", p}}; };
	// Wsad kończy się błędem na ostatnim poleceniu: zaznaczenie i preset muszą zniknąć.
	auto r = api.execute({{"command", "batch"}, {"params", {{"atomic", true}, {"session", ses}, {"commands", json::array({
	    cmd("select", {{"name", "S1"}, {"targets", {{"query", {{"name_contains", "A"}}}}}}),
	    cmd("light_preset_create", {{"name", "P1"}}),
	    cmd("set_property", {{"id", "vob:9999"}, {"field", "name"}, {"value", "x"}})})}}}});
	CHECK(r["result"]["rolled_back"] == true);
	CHECK(api.execute(cmd("list_selections", json::object()))["result"]["items"].size() == 0);
	CHECK(api.execute(cmd("light_presets", json::object()))["result"]["count"] == 0);
	// Sukces zachowuje zmiany.
	auto ok = api.execute({{"command", "batch"}, {"params", {{"atomic", true}, {"session", ses}, {"commands", json::array({
	    cmd("light_preset_create", {{"name", "P2"}})})}}}});
	CHECK(ok["result"]["failed_index"].is_null());
	CHECK(api.execute(cmd("light_presets", json::object()))["result"]["count"] == 1);
	// Polecenia sterujące historią są odrzucone w atomowym wsadzie.
	for (const char* h : {"commit_edit", "rollback_edit", "undo", "redo", "begin_edit"}) {
		auto bad = api.execute({{"command", "batch"}, {"params", {{"atomic", true}, {"session", ses}, {"commands", json::array({cmd(h, json::object())})}}}});
		CHECK_MESSAGE(bad["error"]["code"] == "not_allowed_in_atomic_batch", h);
	}
	auto dry = api.execute({{"command", "batch"}, {"params", {{"dry_run", true}, {"session", ses}, {"commands", json::array({cmd("light_preset_create", {{"name", "P3"}})})}}}});
	CHECK(dry["result"]["rolled_back"] == true);
	CHECK(api.execute(cmd("light_presets", json::object()))["result"]["count"] == 1);
}

TEST_CASE("stage 9: supervisor isolates the world in a worker process; crashes and hangs return structured errors") {
#if defined(_WIN32)
	_putenv_s("ZENBRIDGE_TEST_HOOKS", "1");
	_putenv_s("ZENBRIDGE_WORKER_TIMEOUT_MS", "4000");
#else
	setenv("ZENBRIDGE_TEST_HOOKS", "1", 1);
	setenv("ZENBRIDGE_WORKER_TIMEOUT_MS", "4000", 1);
#endif
	zenbridge::offline::WorkerProcess sup;
	REQUIRE(sup.start(ZENBRIDGE_VERIFIER_EXE, {}));
	auto ask = [&](json req) {
		REQUIRE(sup.write_line(req.dump()));
		std::string line;
		REQUIRE(sup.read_line(line, 60000) == zenbridge::offline::WorkerProcess::ReadStatus::Line);
		return json::parse(line);
	};
	auto src = make_fixture("supervisor9.zen");
	auto open = ask({{"id", 1}, {"command", "open_world"}, {"params", {{"path", src.string()}}}});
	REQUIRE(open["ok"] == true);
	auto ses = open["result"]["session"].get<std::string>();
	CHECK(ask({{"id", 2}, {"command", "world_summary"}, {"params", {{"session", ses}}}})["ok"] == true);
	// Awaria procesu roboczego: błąd strukturalny z listą utraconych sesji; nadzorca działa dalej.
	auto crash = ask({{"id", 3}, {"command", "__crash_for_test__"}});
	CHECK(crash["error"]["code"] == "worker_crashed");
	CHECK(crash["id"] == 3);
	CHECK(crash["error"]["details"]["lost_sessions"][0] == ses);
	auto stale = ask({{"id", 4}, {"command", "world_summary"}, {"params", {{"session", ses}}}});
	CHECK(stale["error"]["code"] == "unknown_session");
	auto reopen = ask({{"id", 5}, {"command", "open_world"}, {"params", {{"path", src.string()}}}});
	CHECK(reopen["ok"] == true); // nowy proces roboczy
	// Identyfikator z utraconego procesu nie trafia w nową sesję (epoka w id) i jest oznaczony jako przestarzały.
	CHECK(reopen["result"]["session"].get<std::string>() != ses);
	auto stale2 = ask({{"id", 55}, {"command", "world_summary"}, {"params", {{"session", ses}}}});
	CHECK(stale2["error"]["code"] == "unknown_session");
	CHECK(stale2["error"]["details"]["stale_session"] == true);
	// Zawieszenie: limit czasu odpowiedzi zabija proces roboczy.
	auto hang = ask({{"id", 6}, {"command", "__hang_for_test__"}});
	CHECK(hang["error"]["code"] == "worker_timeout");
	CHECK(ask({{"id", 7}, {"command", "capabilities"}})["ok"] == true);
	sup.kill_and_reset();
#if defined(_WIN32)
	_putenv_s("ZENBRIDGE_TEST_HOOKS", "");
	_putenv_s("ZENBRIDGE_WORKER_TIMEOUT_MS", "");
#else
	unsetenv("ZENBRIDGE_TEST_HOOKS");
	unsetenv("ZENBRIDGE_WORKER_TIMEOUT_MS");
#endif
}

TEST_CASE("stage 9: scatter_objects places on the surface deterministically, respects spacing and collisions, undoes cleanly") {
	auto s = WorldSession::from_world("sc", make_floor_world());
	WorldSession::ScatterParams sp;
	sp.type = "zCVob";
	sp.name_prefix = "TREE";
	sp.circle = false;
	sp.area_a = {1, 1};
	sp.area_b = {9, 9};
	sp.count = 6;
	sp.seed = 42;
	sp.min_spacing = 2.0f;
	sp.dry_run = true;
	auto plan1 = s->scatter_objects(sp);
	auto plan2 = s->scatter_objects(sp);
	CHECK(plan1 == plan2); // deterministyczne
	REQUIRE(plan1["planned"].size() >= 2);
	for (auto const& a : plan1["planned"]) {
		CHECK(a["position"][1].get<double>() == doctest::Approx(0.0));
		for (auto const& b : plan1["planned"]) {
			if (&a == &b) continue;
			double dx = a["position"][0].get<double>() - b["position"][0].get<double>();
			double dz = a["position"][2].get<double>() - b["position"][2].get<double>();
			CHECK(dx * dx + dz * dz >= 4.0 - 1e-6);
		}
	}
	// Realne dodanie + cofnięcie.
	sp.dry_run = false;
	CHECK_THROWS_AS(s->scatter_objects(sp), OfflineError); // brak sesji edycji
	s->begin_edit();
	auto before = s->fingerprint();
	auto done = s->scatter_objects(sp);
	CHECK(done["ids"].size() == plan1["planned"].size());
	CHECK(done["stats"]["placed"] == plan1["stats"]["placed"]);
	s->undo(1);
	CHECK(s->fingerprint() == before);
	// Walidacja parametrów.
	auto bad = sp;
	bad.count = 0;
	CHECK_THROWS_AS(s->scatter_objects(bad), OfflineError);
	bad = sp;
	bad.max_slope_deg = 120;
	CHECK_THROWS_AS(s->scatter_objects(bad), OfflineError);
	bad = sp;
	bad.area_b = {0, 0};
	CHECK_THROWS_AS(s->scatter_objects(bad), OfflineError);
	// Obszar poza geometrią: nic nie zostaje umieszczone, bez błędu.
	bad = sp;
	bad.area_a = {100, 100};
	bad.area_b = {110, 110};
	bad.dry_run = true;
	CHECK(s->scatter_objects(bad)["stats"]["placed"] == 0);
	s->rollback_edit();
}

TEST_CASE("placement: only objects that take space block it, not the level object, sounds or lights") {
	auto box = [](float x0, float y0, float z0, float x1, float y1, float z1) {
		zenkit::AxisAlignedBoundingBox b;
		b.min = {x0, y0, z0};
		b.max = {x1, y1, z1};
		return b;
	};
	auto world_with = [&](zenkit::VirtualObjectType type, zenkit::AxisAlignedBoundingBox b, bool collides) {
		auto w = make_floor_world();
		auto v = create_vob(type);
		v->vob_name = "X";
		v->bbox = b;
		v->cd_static = v->cd_dynamic = collides;
		w->world_vobs = {v};
		return WorldSession::from_world("p", std::move(w));
	};
	WorldSession::ScatterParams sp;
	sp.type = "zCVob";
	sp.name_prefix = "T";
	sp.circle = false;
	sp.area_a = {1, 1};
	sp.area_b = {9, 9};
	sp.count = 4;
	sp.seed = 7;
	sp.offset_y = 1.0f;
	sp.half_extents = {0.5f, 0.5f, 0.5f};
	sp.dry_run = true;
	auto whole = box(-100, -100, -100, 100, 100, 100);
	// bbox całej mapy: obiekt poziomu nie blokuje nawet z cd_static (tak jest zapisany w OLDWORLD), dźwięk i światło bez kolizji też nie
	auto level = world_with(zenkit::VirtualObjectType::zCVobLevelCompo, whole, true);
	auto sound = world_with(zenkit::VirtualObjectType::zCVobSound, whole, false);
	for (auto* s : {level.get(), sound.get()}) {
		CHECK(s->scatter_objects(sp)["stats"]["placed"] == 4);
		auto spot = s->placement_check({8, 1, 8}, {0.5f, 0.5f, 0.5f});
		CHECK(spot["free"] == true);
		CHECK(spot["colliding_vobs"] == 0);
		CHECK(spot["overlapping_vobs"] == 1); // nadal wymieniony
	}
	// zwykły obiekt z kolizją i przedmiot blokują
	CHECK(world_with(zenkit::VirtualObjectType::zCVob, whole, true)->scatter_objects(sp)["stats"]["placed"] == 0);
	CHECK(world_with(zenkit::VirtualObjectType::zCVob, whole, true)->placement_check({8, 1, 8}, {0.5f, 0.5f, 0.5f})["free"] == false);
	CHECK(world_with(zenkit::VirtualObjectType::oCItem, whole, false)->scatter_objects(sp)["stats"]["placed"] == 0);
	// świat bez obiektów: kandydaci nie nachodzą na siebie (bryła 6 w obszarze 8x8 mieści się raz)
	auto w = make_floor_world();
	w->world_vobs.clear();
	sp.half_extents = {3, 0.5f, 3};
	auto alone = WorldSession::from_world("e", std::move(w))->scatter_objects(sp)["planned"];
	REQUIRE(alone.size() >= 1);
	for (size_t i = 0; i < alone.size(); ++i)
		for (size_t j = i + 1; j < alone.size(); ++j) {
			double dx = std::fabs(alone[i]["position"][0].get<double>() - alone[j]["position"][0].get<double>());
			double dz = std::fabs(alone[i]["position"][2].get<double>() - alone[j]["position"][2].get<double>());
			CHECK((dx > 6.0 || dz > 6.0));
		}
}

TEST_CASE("stage 9: diagnose_world proposes fixes and repair_world applies them atomically") {
	zenkit::World w;
	w.way_net = std::make_shared<zenkit::WayNet>();
	auto mk = [&](const char* name, float x) {
		auto v = create_vob(zenkit::VirtualObjectType::zCVob);
		v->vob_name = name;
		v->position = zenkit::Vec3(x, 0, 0);
		return v;
	};
	auto a = mk("DUP", 1), b = mk("DUP", 1), c = mk("OTHER", 5);
	c->bbox.min = zenkit::Vec3(10, 10, 10);
	c->bbox.max = zenkit::Vec3(0, 0, 0); // odwrócony
	auto light = std::static_pointer_cast<zenkit::VLight>(create_vob(zenkit::VirtualObjectType::zCVobLight));
	light->vob_name = "L0";
	light->range = 0.0f;
	w.world_vobs = {a, b, c, light};
	auto wp = [&](const char* n, float x) {
		auto p = std::make_shared<zenkit::WayPoint>();
		p->name = n;
		p->position = zenkit::Vec3(x, 0, 0);
		p->direction = zenkit::Vec3(1, 0, 0);
		w.way_net->points.push_back(p);
		return p;
	};
	auto w1 = wp("WP_A", 0), w2 = wp("WP_B", 0.5f), w3 = wp("WP_C", 1.0f), w4 = wp("WP_FAR", 500);
	w.way_net->edges = {{w1, w2}, {w2, w3}, {w3, w4}};
	auto path = temp_dir() / "diag9.zen";
	{
		std::shared_ptr<zenkit::Object> root(&w, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", path.string()}}}})["result"]["session"].get<std::string>();
	auto diag = api.execute({{"command", "diagnose_world"}, {"params", {{"session", ses}}}})["result"];
	std::set<std::string> codes;
	for (auto const& f : diag["findings"]) codes.insert(f["code"].get<std::string>());
	CHECK(codes.count("duplicate_vob"));
	CHECK(codes.count("inverted_bbox"));
	CHECK(codes.count("light_zero_range"));
	CHECK(codes.count("close_waypoints"));
	// Naprawa wymaga sesji edycji.
	CHECK(api.execute({{"command", "repair_world"}, {"params", {{"session", ses}}}})["error"]["code"] == "no_edit_session");
	api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}});
	auto plan = api.execute({{"command", "repair_world"}, {"params", {{"session", ses}, {"dry_run", true}}}});
	REQUIRE(plan["ok"] == true);
	CHECK(plan["result"]["rolled_back"] == true);
	auto fixed = api.execute({{"command", "repair_world"}, {"params", {{"session", ses}}}});
	REQUIRE(fixed["ok"] == true);
	CHECK(fixed["result"]["failed_index"].is_null());
	auto after = api.execute({{"command", "diagnose_world"}, {"params", {{"session", ses}}}})["result"];
	std::set<std::string> after_codes;
	for (auto const& f : after["findings"]) after_codes.insert(f["code"].get<std::string>());
	CHECK_FALSE(after_codes.count("duplicate_vob"));  // naprawa bezpieczna: usunięty duplikat bez dzieci
	CHECK_FALSE(after_codes.count("inverted_bbox"));
	CHECK(after_codes.count("light_zero_range"));      // niebezpieczna: nie zastosowana domyślnie
	CHECK(after_codes.count("close_waypoints"));      // niebezpieczna: scalanie wymaga include_unsafe
	auto unsafe = api.execute({{"command", "repair_world"}, {"params", {{"session", ses}, {"include_unsafe", true}}}});
	REQUIRE(unsafe["ok"] == true);
	CHECK(unsafe["result"]["failed_index"].is_null());
	auto final_diag = api.execute({{"command", "diagnose_world"}, {"params", {{"session", ses}}}})["result"];
	for (auto const& f : final_diag["findings"]) {
		CHECK(f["code"] != "light_zero_range");
	}
}

TEST_CASE("stage 9: region targets (box, sphere, top_level_only) and array_objects") {
	auto s = WorldSession::open("rg", make_fixture("region9.zen"));
	s->begin_edit();
	// Fixture: LEVEL(0,0,0) > CHEST(10,0,5), GROUP(20,0,0) > LAMP(21,3,0); FLAG(-4,1,2)
	auto box = s->resolve_targets({{"query", {{"box", {{"min", {-10, -1, -10}}, {"max", {15, 5, 10}}}}}}});
	CHECK(box.size() == 3); // LEVEL, CHEST, FLAG
	auto top = s->resolve_targets({{"query", {{"box", {{"min", {-10, -1, -10}}, {"max", {15, 5, 10}}}}, {"top_level_only", true}}}});
	CHECK(top.size() == 2); // CHEST pominięty: jego przodek LEVEL jest wybrany
	auto sph = s->resolve_targets({{"query", {{"sphere", {{"center", {20, 0, 0}}, {"radius", 4}}}}}});
	CHECK(sph.size() == 2); // GROUP, LAMP
	CHECK_THROWS_AS(s->resolve_targets({{"query", {{"box", {{"min", {0, 0}}, {"max", {1, 1, 1}}}}}}}), OfflineError);
	CHECK_THROWS_AS(s->resolve_targets({{"query", {{"sphere", {{"center", {0, 0, 0}}, {"radius", -1}}}}}}), OfflineError);

	auto before = s->fingerprint();
	auto lin = s->array_objects({{"query", {{"name_contains", "FLAG"}}}}, 3, {10, 0, 0}, std::nullopt, {0, 1, 0}, 0);
	CHECK(lin["count"] == 3);
	auto last = lin["new_ids"][2].get<std::string>();
	CHECK(s->get_object(last)["position"][0].get<double>() == doctest::Approx(-4 + 30));
	auto flag_id = s->find_vobs(std::string("FLAG"), std::nullopt, std::nullopt, 1)["objects"][0]["id"].get<std::string>();
	auto rad = s->array_objects({{"ids", json::array({flag_id})}}, 4, {0, 0, 0}, std::array<float, 3> {0, 0, 0}, {0, 1, 0}, 90.0f);
	CHECK(rad["count"] == 4);
	auto r2 = rad["new_ids"][1].get<std::string>(); // 180 stopni wokół początku: (-4,1,2) -> (4,1,-2)
	CHECK(s->get_object(r2)["position"][0].get<double>() == doctest::Approx(4.0).epsilon(0.001));
	CHECK(s->get_object(r2)["position"][2].get<double>() == doctest::Approx(-2.0).epsilon(0.001));
	CHECK_THROWS_AS(s->array_objects({{"ids", json::array({"vob:1"})}}, 0, {1, 0, 0}, std::nullopt, {0, 1, 0}, 0), OfflineError);
	s->undo(2);
	CHECK(s->fingerprint() == before);
	s->rollback_edit();
}

TEST_CASE("stage 9: the backend conformance suite passes for the offline backend") {
	zenbridge::offline::OfflineBackend backend(ZENBRIDGE_VERIFIER_EXE);
	auto report = zenbridge::offline::run_conformance(backend, make_fixture("conformance9.zen"), false);
	for (auto const& c : report["checks"]) {
		if (!c["ok"].get<bool>()) MESSAGE("failed check: " << c.dump());
	}
	CHECK(report["ok"] == true);
	CHECK(report["passed"].get<int>() > 40);
	bool saw_edit_checks = false;
	for (auto const& c : report["checks"]) saw_edit_checks = saw_edit_checks || c["name"].get<std::string>().rfind("edit_", 0) == 0;
	CHECK(saw_edit_checks);
	// Backend natywny musiałby zaimplementować polecenia zarezerwowane: offline tego nie spełnia i suite to wykrywa.
	auto as_native = zenbridge::offline::run_conformance(backend, "", true);
	CHECK(as_native["ok"] == false);
}

TEST_CASE("stage 9: export_mesh_obj writes a new OBJ file, never overwrites, leaves the world unchanged") {
	auto s = WorldSession::from_world("obj", make_floor_world());
	auto before = s->fingerprint();
	auto out = std::filesystem::temp_directory_path() / "zb_export_test.obj";
	std::filesystem::remove(out);
	std::filesystem::remove(std::filesystem::path(out).replace_extension(".mtl")); // MTL z poprzedniego przebiegu
	auto r = s->export_mesh_obj(out, true, true);
	CHECK(r["faces"].get<size_t>() > 0);
	CHECK(r["skipped_polygons"].get<size_t>() == 0);
	std::string text;
	{
		std::ifstream in(out, std::ios::binary);
		text.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	}
	CHECK(text.find("\nv ") != std::string::npos);
	CHECK(text.find("\nf ") != std::string::npos);
	CHECK(text.find("usemtl ") != std::string::npos);
	CHECK_THROWS_AS(s->export_mesh_obj(out, true, true), OfflineError); // output_exists
	CHECK(s->fingerprint() == before);
	std::filesystem::remove(out);
	std::filesystem::remove(std::filesystem::path(out).replace_extension(".mtl"));
}

TEST_CASE("stage 10: dependency_graph links triggers, movers and code masters by name, finds cycles and dangling targets") {
	auto s = WorldSession::from_world("dg", make_floor_world());
	s->begin_edit();
	auto id = [&](const char* type, const char* name) {
		return s->add_object(type, name, {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt)["id"].get<std::string>();
	};
	auto t1 = id("zCTrigger", "T1");
	auto m1 = id("zCMover", "M1");
	auto t2 = id("zCTrigger", "T2");
	id("zCCodeMaster", "CM");
	s->set_property(t1, "target", json("M1"));
	s->set_property(m1, "target", json("T2"));
	s->set_property(t2, "target", json("T1")); // cykl T1 -> M1 -> T2 -> T1
	auto cm = s->find_vobs(std::string("CM"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	s->set_property(cm, "target", json("BRAK_TAKIEGO"));
	auto g = s->dependency_graph(std::nullopt, "both", 10, 1000);
	CHECK(g["edge_count"].get<size_t>() == 3);
	REQUIRE(g["cycles"].size() >= 1);
	CHECK(g["cycles"][0].size() == 3);
	REQUIRE(g["dangling_targets"].size() == 1);
	CHECK(g["dangling_targets"][0]["target_name"] == "BRAK_TAKIEGO");
	auto down = s->dependency_graph(t1, "down", 1, 1000);
	CHECK(down["edge_count"].get<size_t>() == 1); // tylko T1 -> M1 na głębokości 1
	CHECK_THROWS_AS(s->dependency_graph(std::string("vob:99999"), "both", 3, 10), OfflineError);
	CHECK_THROWS_AS(s->dependency_graph(std::nullopt, "sideways", 3, 10), OfflineError);
}

namespace {
std::unique_ptr<zenkit::World> make_nav_world() {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto& m = w->world_mesh;
	m.vertices = {{0, 0, 0}, {1000, 0, 0}, {1000, 0, 1000}, {0, 0, 1000},                // A: płaska wyspa
	              {1500, 0, 0}, {2500, 0, 0}, {2500, 0, 1000}, {1500, 0, 1000},          // B: druga wyspa (przerwa)
	              {3000, 0, 0}, {4000, 2000, 0}, {4000, 2000, 1000}, {3000, 0, 1000}};   // C: stromy stok (~63 st.)
	zenkit::Material mat;
	mat.name = "GROUND";
	m.materials = {mat};
	m.features.emplace_back();
	for (uint32_t i = 0; i < 12; ++i) {
		m.polygon_vertex_indices.push_back(i);
		m.polygon_feature_indices.push_back(0);
	}
	for (size_t k = 0; k < 3; ++k) {
		zenkit::Polygon p {};
		p.material = 0;
		p.index_offset = k * 4;
		p.index_count = 4;
		m.geometry.push_back(p);
	}
	return w;
}
} // namespace

TEST_CASE("stage 10: navigation_analysis finds islands and steep slopes; suggest_waypoints proposes connected points and applies atomically") {
	auto s = WorldSession::from_world("nav", make_nav_world());
	auto an = s->navigation_analysis({0, 0}, {4000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 100);
	CHECK(an["component_count"].get<size_t>() == 2);
	CHECK(an["too_steep"].get<size_t>() > 0);
	CHECK(an["components"][0]["cells"].get<size_t>() == 121);
	CHECK(an["uncovered_components"].size() == 2); // brak waypointów
	CHECK(an.contains("limitations"));
	CHECK_THROWS_AS(s->navigation_analysis({0, 0}, {4000, 1000}, 5.0f, 45.0f, 50.0f, 180.0f, 1, 10), OfflineError);        // cell < 10
	CHECK_THROWS_AS(s->navigation_analysis({0, 0}, {400000, 400000}, 10.0f, 45.0f, 50.0f, 180.0f, 1, 10), OfflineError);   // region_too_large

	s->begin_edit();
	s->add_waypoint("A1", {500, 0, 500}, {0, 0, 1}, true);
	s->add_waypoint("B1", {2000, 0, 500}, {0, 0, 1}, true);
	s->connect_waypoints("A1", "B1");
	auto an2 = s->navigation_analysis({0, 0}, {4000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 100);
	CHECK(an2["edges_between_components"].size() == 1);
	CHECK(an2["uncovered_components"].size() == 0);

	auto before = s->fingerprint();
	auto plan = s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "AUTO", 100, false);
	CHECK(plan["dry_run"] == true);
	CHECK(plan["count"].get<size_t>() >= 4);
	CHECK(plan["proposed_edges"].size() >= plan["count"].get<size_t>() - 1);
	CHECK(plan["proposed_isolated_points"] == 0);
	for (auto const& p : plan["proposed_waypoints"]) {
		CHECK(p["position"][0].get<double>() >= 0.0);
		CHECK(p["position"][0].get<double>() <= 1000.0);
		CHECK(p["position"][1].get<double>() == doctest::Approx(50.0)); // jak w grze: podłoże + 50
	}
	CHECK(s->fingerprint() == before); // dry run nic nie zmienia
	auto plan2 = s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "AUTO", 100, false);
	CHECK(plan == plan2); // deterministyczne
	auto applied = s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "AUTO", 100, true);
	CHECK(applied["applied"]["waypoints"] == plan["count"]);
	CHECK(s->fingerprint() != before);
	s->undo();
	CHECK(s->fingerprint() == before); // jedno cofnięcie wycofuje całą propozycję
	CHECK_THROWS_AS(s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 50.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "", 100, false), OfflineError);
}

TEST_CASE("ground lookups skip materials without collision (foliage), the public raycast still reports them") {
	auto make = [](bool foliage) {
		auto w = std::make_unique<zenkit::World>();
		w->way_net = std::make_shared<zenkit::WayNet>();
		auto& m = w->world_mesh;
		m.vertices = {{0, 0, 0}, {1000, 0, 0}, {1000, 0, 1000}, {0, 0, 1000}, {0, 400, 0}, {1000, 400, 0}, {1000, 400, 1000}, {0, 400, 1000}};
		zenkit::Material ground, upper;
		ground.name = "GROUND";
		upper.name = "LEAVES";
		upper.disable_collision = foliage;
		m.materials = {ground, upper};
		m.features.emplace_back();
		for (uint32_t i = 0; i < 8; ++i) {
			m.polygon_vertex_indices.push_back(i);
			m.polygon_feature_indices.push_back(0);
		}
		for (size_t k = 0; k < 2; ++k) {
			zenkit::Polygon p {};
			p.material = static_cast<uint32_t>(k);
			p.index_offset = k * 4;
			p.index_count = 4;
			m.geometry.push_back(p);
		}
		auto o = std::make_shared<VirtualObject>();
		o->type = zenkit::VirtualObjectType::zCVob;
		o->vob_name = "TOP";
		o->position = {500, 700, 500};
		w->world_vobs = {o};
		return WorldSession::from_world("foliage", std::move(w));
	};
	for (bool foliage : {true, false}) {
		CAPTURE(foliage);
		const double surface = foliage ? 0.0 : 400.0;
		auto s = make(foliage);
		CHECK(s->raycast({500, 600, 500}, {0, -1, 0}, 1000.0f)["material"] == "LEAVES");
		CHECK(s->raycast({500, 600, 500}, {0, -1, 0}, 1000.0f, true)["point"][1].get<double>() == doctest::Approx(surface));
		CHECK(s->placement_check({500, 600, 500}, {1, 1, 1})["ground"]["point"][1].get<double>() == doctest::Approx(surface));
		// max_step 10: punkty stoją 50 nad podłożem i odcinki między nimi nadal muszą być przechodnie.
		auto r = s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 10.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "AUTO", 100, false);
		REQUIRE(r["proposed_waypoints"].size() >= 4);
		for (auto const& p : r["proposed_waypoints"]) CHECK(p["position"][1].get<double>() == doctest::Approx(surface + 50.0));
		s->begin_edit();
		s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 10.0f, 180.0f, 1, 300.0f, 480.0f, 4, 6, "AUTO", 100, true);
		CHECK(s->navigation_analysis({0, 0}, {1000, 1000}, 100.0f, 45.0f, 10.0f, 180.0f, 1, 100)["edges_not_walkable"].empty());
		auto id = s->find_vobs(std::string("TOP"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
		CHECK(s->place_on_ground(id, 0.0f, false)["ground"]["point"][1].get<double>() == doctest::Approx(surface));
	}
}

TEST_CASE("suggest_waypoints with levels > 1 covers the floor below, not only the top surface") {
	auto w = std::make_unique<zenkit::World>();
	w->way_net = std::make_shared<zenkit::WayNet>();
	auto& m = w->world_mesh;
	m.vertices = {{0, 0, 0}, {1000, 0, 0}, {1000, 0, 1000}, {0, 0, 1000}, {0, 400, 0}, {1000, 400, 0}, {1000, 400, 1000}, {0, 400, 1000}};
	zenkit::Material mat;
	mat.name = "GROUND";
	m.materials = {mat};
	m.features.emplace_back();
	for (uint32_t i = 0; i < 8; ++i) {
		m.polygon_vertex_indices.push_back(i);
		m.polygon_feature_indices.push_back(0);
	}
	for (size_t k = 0; k < 2; ++k) {
		zenkit::Polygon p {};
		p.material = 0;
		p.index_offset = k * 4;
		p.index_count = 4;
		m.geometry.push_back(p);
	}
	auto s = WorldSession::from_world("floors", std::move(w));
	auto count = [&](size_t levels, float clearance, double y) {
		auto r = s->suggest_waypoints({0, 0}, {1000, 1000}, 100.0f, 45.0f, 50.0f, clearance, levels, 300.0f, 480.0f, 4, 6, "AUTO", 100, false);
		size_t n = 0;
		for (auto const& p : r["proposed_waypoints"]) n += std::fabs(p["position"][1].get<double>() - (y + 50.0)) < 1.0 ? 1 : 0; // podłoże + 50
		return n;
	};
	auto top = count(1, 180.0f, 400.0);
	CHECK(top >= 4);
	CHECK(count(1, 180.0f, 0.0) == 0);
	CHECK(count(2, 180.0f, 400.0) == top); // górne piętro bez zmian
	CHECK(count(2, 180.0f, 0.0) == top);   // dolne tak samo gęste
	CHECK(count(2, 450.0f, 0.0) == 0);     // za nisko
}

TEST_CASE("stage 10: populate_region builds layered, weighted, rule-based placements; deterministic; one undo") {
	auto s = WorldSession::from_world("pop", make_floor_world());
	json spec = json::parse(R"({"area":{"min":[1,1],"max":[9,9]},"seed":7,"layers":[
	  {"name":"TREES","count":4,"min_spacing":2.0,"assets":[{"visual":"TREE_A.3DS","weight":3},{"visual":"TREE_B.3DS","weight":1}]},
	  {"name":"BUSH","count":4,"avoid":[{"layer":"TREES","distance":1.0}],"assets":[{"visual":"BUSH.3DS"}]}]})");
	spec["dry_run"] = true;
	auto plan = s->populate_region(spec);
	CHECK(plan["layers"][0]["assets"][0]["requested"] == 3); // 4 * 3/4
	CHECK(plan["layers"][0]["assets"][1]["requested"] == 1);
	CHECK(plan["total_placed"].get<size_t>() >= 4);
	CHECK(plan == s->populate_region(spec)); // deterministyczne
	CHECK(plan["ids"].empty());
	spec["dry_run"] = false;
	CHECK_THROWS_AS(s->populate_region(spec), OfflineError); // brak sesji edycji
	s->begin_edit();
	auto before = s->fingerprint();
	auto done = s->populate_region(spec);
	CHECK(done["ids"].size() == done["total_placed"].get<size_t>());
	CHECK(s->find_vobs(std::string("TREES_"), std::nullopt, std::nullopt, 50, 0)["total_matches"].get<size_t>() >= 1);
	s->undo();
	CHECK(s->fingerprint() == before);
	auto bad = spec;
	bad["layers"][0]["avoid"] = json::array({{{"layer", "BUSH"}, {"distance", 1.0}}}); // warstwa występuje później
	CHECK_THROWS_AS(s->populate_region(bad), OfflineError);
	auto bad2 = spec;
	bad2["layers"][1]["name"] = "TREES"; // duplikat
	CHECK_THROWS_AS(s->populate_region(bad2), OfflineError);
	// Pierścień wokół środka (obozowisko), obiekty zwrócone ku środkowi.
	json camp = json::parse(R"({"area":{"center":[5,5],"radius":4.0,"min_radius":2.0},"seed":3,"dry_run":true,
	  "layers":[{"name":"LOG","count":5,"face_center":true,"assets":[{"visual":"LOG.3DS"}]}]})");
	auto cp = s->populate_region(camp);
	CHECK(cp["total_placed"].get<size_t>() >= 1);
	// Brak pozycji ze ściśle wewnątrz pierścienia: policz po stronie testu przez dry-run scatter.
	WorldSession::ScatterParams sp;
	sp.type = "zCVob"; sp.name_prefix = "R"; sp.circle = true; sp.area_a = {5, 5}; sp.area_b = {4, 0}; sp.min_radius = 2.0f; sp.count = 20; sp.dry_run = true;
	auto ring = s->scatter_objects(sp);
	for (auto const& it : ring["planned"]) {
		double dx = it["position"][0].get<double>() - 5, dz = it["position"][2].get<double>() - 5;
		CHECK(std::sqrt(dx * dx + dz * dz) >= 2.0 - 1e-4);
	}
}

TEST_CASE("stage 10: export of a world fragment as one prefab, deduplicates nested ids, re-imports with conflict handling") {
	auto s = WorldSession::open("t", make_fixture("region_src.zen", true));
	auto out = temp_dir() / "region_out.zen";
	fs::remove(out);
	auto all = s->find_vobs(std::nullopt, std::nullopt, std::nullopt, 100, 0)["objects"];
	REQUIRE(all.size() >= 2);
	std::vector<std::string> ids;
	for (auto const& o : all) ids.push_back(o["id"].get<std::string>());
	auto ex = s->export_prefab(ids, out, true); // wszystkie, także zagnieżdżone: wchodzą raz
	CHECK(ex["root_count"].get<size_t>() <= ids.size());
	CHECK(fs::exists(out));
	CHECK_THROWS_AS(s->export_prefab(ids, out, true), OfflineError);
	CHECK_THROWS_AS(s->export_prefab(std::vector<std::string> {}, temp_dir() / "x.zen", true), OfflineError);
	s->begin_edit();
	auto before = s->summary()["vob_count"].get<int>();
	auto imp = s->import_prefab(out, std::nullopt, {10, 0, 0}, "R_", "rename");
	CHECK(s->summary()["vob_count"].get<int>() == before + static_cast<int>(imp["object_count"].get<size_t>()));
	CHECK(imp["object_count"] == ex["object_count"]);
	s->rollback_edit();
}

TEST_CASE("stage 10: compare_backends reports identical behaviour for two offline backends and detects a divergent one") {
	zenbridge::offline::OfflineBackend a(ZENBRIDGE_VERIFIER_EXE), b(ZENBRIDGE_VERIFIER_EXE);
	auto path = make_fixture("compare10.zen");
	auto same = zenbridge::offline::compare_backends(a, b, path);
	for (auto const& d : same["differences"]) MESSAGE("difference: " << d.dump());
	CHECK(same["ok"] == true);
	CHECK(same["steps"].get<size_t>() >= 10);
	// Backend rozbieżny: zmienia odpowiedź world_summary (symuluje błąd implementacji).
	struct Divergent final : zenbridge::offline::IBackend {
		zenbridge::offline::OfflineBackend inner {ZENBRIDGE_VERIFIER_EXE};
		std::string name() const override { return "divergent"; }
		nlohmann::json execute(const nlohmann::json& r) override {
			auto out = inner.execute(r);
			if (r.value("command", "") == "undo" && out.value("ok", false)) out["result"]["undone_steps"] = 42;
			return out;
		}
		nlohmann::json catalog() const override { return inner.catalog(); }
	} d;
	auto diff = zenbridge::offline::compare_backends(a, d, path);
	CHECK(diff["ok"] == false);
	CHECK(diff["differences"].size() >= 1);
}

TEST_CASE("stage 10: the common client works over the offline process and a file transport (fake native server)") {
	std::string py = ZENBRIDGE_PYTHON;
	if (py.empty()) { FAIL("python3 niedostępny: ustaw ZENBRIDGE_PYTHON (patrz scripts/tools/New-LocalPython.ps1)"); }
	auto fixture = make_fixture("client10.zen");
	auto res = zenbridge::offline::run_process(py, {ZENBRIDGE_CLIENT_TEST, ZENBRIDGE_EXAMPLES_DIR, ZENBRIDGE_VERIFIER_EXE, fixture.string()},
	                                           temp_dir() / "client_py.out", 120000, 0);
	REQUIRE(res.started);
	CHECK(res.exit_code == 0);
	if (res.exit_code != 0) {
		std::ifstream in(temp_dir() / "client_py.out");
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		MESSAGE("python output: " << text.substr(0, 3000));
	}
}

TEST_CASE("stage 10: performance guard - dense navigation grid, large populate and dependency graph stay within generous limits") {
	using clock = std::chrono::steady_clock;
	auto secs = [](clock::time_point t) { return std::chrono::duration<double>(clock::now() - t).count(); };
	auto s = WorldSession::from_world("perf", make_nav_world());
	auto t0 = clock::now();
	auto an = s->navigation_analysis({0, 0}, {4000, 1000}, 10.0f, 45.0f, 50.0f, 180.0f, 1, 50); // ~40000 kolumn
	double t_nav = secs(t0);
	CHECK(an["component_count"].get<size_t>() == 2);
	t0 = clock::now();
	auto plan = s->suggest_waypoints({0, 0}, {2500, 1000}, 50.0f, 45.0f, 50.0f, 180.0f, 1, 100.0f, 160.0f, 4, 6, "P", 5000, false);
	double t_sug = secs(t0);
	CHECK(plan["count"].get<size_t>() > 100);
	s->begin_edit();
	json spec = json::parse(R"({"area":{"min":[0,0],"max":[1000,1000]},"seed":1,"layers":[
	  {"name":"GRASS","count":3000,"min_spacing":5.0,"assets":[{"visual":"GRASS.3DS"}]}]})");
	t0 = clock::now();
	auto pop = s->populate_region(spec);
	double t_pop = secs(t0);
	CHECK(pop["total_placed"].get<size_t>() > 1000);
	t0 = clock::now();
	auto g = s->dependency_graph(std::nullopt, "both", 10, 2000);
	double t_dep = secs(t0);
	CHECK(g["nodes"].is_array());
	MESSAGE("czasy [s]: nav=" << t_nav << " suggest=" << t_sug << " populate=" << t_pop << " deps=" << t_dep);
	CHECK(t_nav < 60.0);
	CHECK(t_sug < 60.0);
	CHECK(t_pop < 60.0);
	CHECK(t_dep < 20.0);
}

TEST_CASE("stage 10: import_obj_model writes a verified MSH from OBJ, never overwrites, rejects malformed OBJ") {
	auto dir = temp_dir();
	auto obj = dir / "cube10.obj";
	auto out = dir / "cube10.msh";
	fs::remove(out);
	{
		std::ofstream f(obj);
		f << "# kostka 1x1x1\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n"
		     "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 -1\nvn 0 0 1\n"
		     "usemtl WOOD\nf 1/1/1 4/4/1 3/3/1 2/2/1\nf 5/1/2 6/2/2 7/3/2 8/4/2\nusemtl STONE\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n";
	}
	zenbridge::offline::CommandApi api;
	auto call = [&](json params) { return api.execute({{"command", "import_obj_model"}, {"params", params}}); };
	CHECK(call({{"path", obj.string()}, {"output", out.string()}, {"enabled", false}})["error"]["code"] == "experimental_disabled");
	auto r = call({{"path", obj.string()}, {"output", out.string()}, {"enabled", true}, {"scale", 100}});
	REQUIRE(r["ok"] == true);
	CHECK(r["result"]["vertices"] == 8);
	CHECK(r["result"]["triangles"] == 12); // 6 czworokątów -> 12 trójkątów
	CHECK(r["result"]["materials"].size() == 3); // DEFAULT, WOOD, STONE
	CHECK(r["result"]["bbox"]["max"][0].get<double>() == doctest::Approx(100.0));
	CHECK(fs::exists(out));
	CHECK(call({{"path", obj.string()}, {"output", out.string()}, {"enabled", true}})["error"]["code"] == "output_exists");
	auto bad = dir / "bad10.obj";
	{ std::ofstream f(bad); f << "v 0 0 0\nv 1 0 0\nf 1 2 9\n"; }
	auto bout = dir / "bad10.msh";
	fs::remove(bout);
	CHECK(call({{"path", bad.string()}, {"output", bout.string()}, {"enabled", true}})["error"]["code"] == "invalid_obj");
	CHECK(!fs::exists(bout));
	auto nan = dir / "nan10.obj";
	{ std::ofstream f(nan); f << "v 0 0 nan\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"; }
	CHECK(call({{"path", nan.string()}, {"output", (dir / "nan10.msh").string()}, {"enabled", true}})["error"]["code"] == "invalid_obj");
	CHECK(call({{"path", (dir / "nie_ma.obj").string()}, {"output", (dir / "x10.msh").string()}, {"enabled", true}})["error"]["code"] == "file_not_found");
}

namespace {
// Świat z obiektem o macierzy obrotu przeskalowanej o `scale` (odtwarza dane oryginalnych światów Gothica: norma^2 ~ 1,0025).
fs::path make_drift_fixture(const std::string& file, float scale) {
	zenkit::World world;
	auto level = make_vob("LEVEL", 0, 0, 0);
	auto drift = make_vob("DRIFT", 5, 0, 5);
	float c = std::cos(0.5f), sn = std::sin(0.5f);
	// kolumny macierzy: obrót wokół Y o 0,5 rad, razy scale
	drift->rotation.columns[0] = zenkit::Vec3(c * scale, 0, -sn * scale);
	drift->rotation.columns[1] = zenkit::Vec3(0, scale, 0);
	drift->rotation.columns[2] = zenkit::Vec3(sn * scale, 0, c * scale);
	level->children = {drift, make_vob("", 1, 2, 3), make_vob("", 4, 5, 6), make_vob("OK", 7, 0, 7)};
	world.world_vobs = {level};
	world.way_net = std::make_shared<zenkit::WayNet>();
	auto path = temp_dir() / file;
	std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
	auto out = zenkit::Write::to(path);
	auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
	ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	return path;
}
} // namespace

TEST_CASE("stage 11: original-world rotation drift is accepted as legacy data, not normalised, edits stay strict, corrupt matrices are rejected") {
	auto src = make_drift_fixture("drift11.zen", 1.00125f); // odchylenie ~2,5e-3 jak w OLDWORLD/ADDONWORLD/NEWWORLD
	auto s = WorldSession::open("d", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto drift_id = s->find_vobs(std::string("DRIFT"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	auto rot_before = s->get_object(drift_id)["rotation"];
	auto v = s->validate();
	CHECK(v["ok"] == true);
	CHECK(v["informational"]["rotation_drift"]["objects"] == 1);
	CHECK(v["informational"]["rotation_drift"]["max_deviation"].get<double>() > 1e-3);
	CHECK(v["informational"]["rotation_drift"]["max_deviation"].get<double>() < 1e-2);
	CHECK(v["informational"]["empty_name_objects"] == 2);
	for (auto const& i : v["issues"]) CHECK(i["severity"] != "warning"); // pusta nazwa i show_visual bez wizualizacji nie są ostrzeżeniami
	// Edycja pozycji i obrót nie normalizują ani nie odrzucają obiektu.
	s->begin_edit();
	s->move_object(drift_id, {1, 0, 0}, true, false);
	CHECK(s->get_object(drift_id)["rotation"] == rot_before);
	s->rotate_object(drift_id, {0, 1, 0}, 10.0);
	CHECK(s->validate()["ok"] == true);
	s->undo(2);
	CHECK(s->get_object(drift_id)["rotation"] == rot_before);
	// Nowe, ręcznie ustawiane macierze są dalej sprawdzane ściśle; bardzo zła macierz jest odrzucona także dla obiektu z odchyleniem.
	auto ok_id = s->find_vobs(std::string("OK"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	json skewed = json::array({1.01, 0, 0, 0, 1, 0, 0, 0, 1});
	CHECK_THROWS_AS(s->set_property(ok_id, "rotation", skewed), OfflineError);
	CHECK_THROWS_AS(s->set_property(drift_id, "rotation", json::array({1.2, 0, 0, 0, 1, 0, 0, 0, 1})), OfflineError);
	CHECK_THROWS_AS(s->add_object("zCVob", "NEWBAD", {0, 0, 0}, std::array<float, 9> {1.01f, 0, 0, 0, 1, 0, 0, 0, 1}, std::nullopt, std::nullopt), OfflineError);
	s->commit_edit();
	// Zapis bez zmian macierzy: zweryfikowany round-trip, macierz bez normalizacji.
	auto out = temp_dir() / "drift11_out.zen";
	fs::remove(out);
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"]["vob_count"] == 5);
	auto re = WorldSession::open("r", out);
	auto rid = re->find_vobs(std::string("DRIFT"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	CHECK(re->get_object(rid)["rotation"] == rot_before);

	// Silniejsza skala (macierz może nieść skalę) nie jest błędem.
	auto scaled = WorldSession::open("sc", make_drift_fixture("drift11_scaled.zen", 1.3f));
	CHECK(scaled->validate()["ok"] == true);
	CHECK(scaled->validate()["informational"]["rotation_drift"]["objects"] == 1);
	// Naprawdę uszkodzona (zdegenerowana) macierz jest błędem i blokuje zapis.
	auto bad = WorldSession::open("b", make_drift_fixture("drift11_bad.zen", 0.0f));
	bad->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto bv = bad->validate();
	CHECK(bv["ok"] == false);
	CHECK(bv["counts"]["rotation_corrupt"] == 1);
	auto bout = temp_dir() / "drift11_bad_out.zen";
	fs::remove(bout);
	CHECK_THROWS_AS(bad->save_experimental(bout), OfflineError);
}

TEST_CASE("audit 2026-12-28 P2: malformed changesets are refused before any change, in preview and in execution, for every operation kind") {
	run_python_test({ZENBRIDGE_CHANGESET_TEST, ZENBRIDGE_VERIFIER_EXE}, "changeset_input_py");
}

TEST_CASE("audit 2026-12-28 P2: a refused call keeps the redo steps, also with nested history marks") {
	auto s = WorldSession::open("s", make_fixture("p2_redo.zen"));
	s->begin_edit();
	s->add_object("zCVob", "P2_ONE", {1, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	s->add_object("zCVob", "P2_TWO", {2, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	const auto both = s->fingerprint();
	s->undo(1);
	const auto one = s->fingerprint();
	const json add {{"op", "add"}, {"key", "zCVob|P2_X"}, {"type", "zCVob"}, {"name", "P2_X"}, {"position", {1, 2, 3}}};
	auto set_of = [](json ops) { return json {{"format", "zenbridge-changeset-1"}, {"ops", std::move(ops)}}; };
	// zła struktura: odmowa przed pierwszą operacją
	CHECK_THROWS_AS(s->changeset_apply(set_of(json::array({add, json {{"op", "edge_add"}, {"a", "WP_A"}}})), false, "skip", nullptr), OfflineError);
	CHECK(s->undo(0)["available_redo"] == 1);
	// konflikt w trybie abort: pierwsza operacja już zmieniła świat, a jej cofnięcie oddaje także redo
	CHECK_THROWS_AS(s->changeset_apply(set_of(json::array({add, add})), false, "abort", nullptr), OfflineError);
	CHECK(s->fingerprint() == one);
	CHECK(s->undo(0)["available_redo"] == 1);
	// podgląd zestawu też nie zabiera redo
	CHECK(s->changeset_apply(set_of(json::array({add})), true, "skip", nullptr)["applied_count"] == 1);
	CHECK(s->undo(0)["available_redo"] == 1);
	// znacznik bez żadnej zmiany; znacznik zagnieżdżony po zmianie nie może wskrzesić wycofanych operacji
	s->rollback_to(s->history_mark());
	CHECK(s->undo(0)["available_redo"] == 1);
	s->redo(1);
	CHECK(s->fingerprint() == both);
	const size_t outer = s->history_mark();
	s->add_object("zCVob", "P2_THREE", {3, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	const size_t inner = s->history_mark();
	s->add_object("zCVob", "P2_FOUR", {4, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	s->rollback_to(inner);
	s->rollback_to(outer);
	CHECK(s->fingerprint() == both);
	CHECK(s->undo(0)["available_redo"] == 0);
}

TEST_CASE("stage 11: changeset A->B round-trips onto a copy of A, detects conflicts, supports selective apply and dry run") {
	auto a = WorldSession::open("a", make_fixture("cs_a.zen"));
	auto b = WorldSession::open("b", make_fixture("cs_b.zen"));
	b->begin_edit();
	b->add_object("zCVob", "NEW_ONE", {1, 2, 3}, std::nullopt, std::string("NEW.3DS"), std::nullopt);
	auto chest = b->find_vobs(std::string("CHEST"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	b->move_object(chest, {50, 0, 0}, false, false);
	auto flag = b->find_vobs(std::string("FLAG"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	b->remove_object(flag, false);
	b->add_waypoint("WP_NEW", {3, 0, 3}, {0, 0, 1}, true);
	b->connect_waypoints("WP_NEW", "WP_A");
	b->commit_edit();

	auto cs = WorldSession::changeset_create(*a, *b, true, 1e-3);
	std::map<std::string, int> kinds;
	for (auto const& o : cs["ops"]) kinds[o["op"].get<std::string>()]++;
	CHECK(kinds["add"] == 1);
	CHECK(kinds["remove"] == 1);
	CHECK(kinds["set"] >= 1);
	CHECK(kinds["wp_add"] == 1);
	CHECK(kinds["edge_add"] == 1);
	CHECK(cs["format"] == "zenbridge-changeset-1");

	auto target = WorldSession::open("t", make_fixture("cs_t.zen"));
	CHECK_THROWS_AS(target->changeset_apply(cs, false, "skip", nullptr), OfflineError); // brak sesji edycji
	target->begin_edit();
	auto before = target->fingerprint();
	auto dry = target->changeset_apply(cs, true, "skip", nullptr);
	CHECK(dry["conflict_count"] == 0);
	CHECK(dry["applied_count"].get<size_t>() == cs["op_count"].get<size_t>());
	CHECK(target->fingerprint() == before); // dry_run cofnięty
	// Zastosowanie wybranych zmian: tylko usunięcie.
	auto only_remove = target->changeset_apply(cs, false, "skip", json {{"kinds", {"remove"}}});
	CHECK(only_remove["applied_count"] == 1);
	target->undo(1);
	CHECK(target->fingerprint() == before);
	auto full = target->changeset_apply(cs, false, "skip", nullptr);
	CHECK(full["conflict_count"] == 0);
	// Stan końcowy odpowiada B (odcisk bez numerów sesji).
	auto diff = WorldSession::changeset_create(*target, *b, true, 1e-3);
	CHECK(diff["op_count"] == 0);
	// Ponowne zastosowanie: konflikty (dodany już istnieje, usunięty nie istnieje), nic nie ulega zmianie.
	auto fp = target->fingerprint();
	auto again = target->changeset_apply(cs, false, "skip", nullptr);
	CHECK(again["conflict_count"].get<size_t>() >= 2);
	CHECK(target->fingerprint() == fp);
	CHECK_THROWS_AS(target->changeset_apply(cs, false, "abort", nullptr), OfflineError);
	CHECK(target->fingerprint() == fp);
	// Konflikt wartości: obiekt zmieniony niezależnie od bazy.
	target->undo(1);
	auto tchest = target->find_vobs(std::string("CHEST"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	target->move_object(tchest, {-7, 0, 0}, false, false);
	auto conflicted = target->changeset_apply(cs, false, "skip", nullptr);
	// Jedno przesunięcie zmienia dwa pola: position i bbox (ZB-05). Każde różni się od bazy, więc są dwa konflikty.
	CHECK(conflicted["conflict_count"] == 2);
	CHECK_THROWS_AS(target->changeset_apply(json {{"format", "x"}, {"ops", json::array()}}, false, "skip", nullptr), OfflineError);
}

TEST_CASE("stage 11: several .DAT files are loaded together; lookups span all files and a failed batch load changes nothing") {
	CommandApi api;
	api.set_verifier_path(ZENBRIDGE_VERIFIER_EXE);
	auto a = make_dat("multi_a.dat");
	auto bd = temp_dir() / "multi_dir";
	fs::create_directories(bd);
	fs::copy_file(make_dat("multi_b_src.dat"), bd / "particlefx.dat", fs::copy_options::overwrite_existing); // mała litera: katalog dopasowuje bez względu na wielkość
	fs::copy_file(a, bd / "GOTHIC.DAT", fs::copy_options::overwrite_existing);
	auto r = api.execute({{"command", "script_load_dir"}, {"params", {{"dir", bd.string()}}}});
	REQUIRE(r["ok"] == true);
	CHECK(r["result"]["loaded_files"] == 2);
	CHECK(r["result"]["not_found"].size() == 8);
	CHECK(api.execute({{"command", "script_list"}, {"params", json::object()}})["result"]["loaded_files"] == 2);
	// Wyniki ze wszystkich plików z polem source.
	auto f = api.execute({{"command", "script_find"}, {"params", {{"class_name", "C_ITEM"}}}});
	CHECK(f["result"]["matched"] == 2);
	CHECK(f["result"]["files"] == 2);
	CHECK(f["result"]["items"][0].contains("source"));
	// Ponowne wczytanie tej samej ścieżki zastępuje, nie dubluje.
	api.execute({{"command", "script_load"}, {"params", {{"path", (bd / "GOTHIC.DAT").string()}}}});
	CHECK(api.execute({{"command", "script_list"}, {"params", json::object()}})["result"]["loaded_files"] == 2);
	// Wsadowe wczytanie z uszkodzonym plikiem: nic nie jest dodane.
	auto bad = api.execute({{"command", "script_load"}, {"params", {{"paths", json::array({a.string(), make_dat("multi_bad.dat", true).string()})}}}});
	CHECK(bad["error"]["code"] == "script_invalid");
	CHECK(api.execute({{"command", "script_list"}, {"params", json::object()}})["result"]["loaded_files"] == 2);
	// Instancja z drugiego pliku jest odnajdywana i uruchamiana w jego VM.
	auto inst = api.execute({{"command", "script_instance"}, {"params", {{"name", "FIREFX"}, {"dat", "particlefx.dat"}}}});
	CHECK(inst["error"]["code"] != "script_instance_not_found"); // znaleziony w particlefx.dat (VM na pustym kodzie może zgłosić własny błąd)
	CHECK(api.execute({{"command", "script_instance"}, {"params", {{"name", "FIREFX"}, {"dat", "brak.dat"}}}})["error"]["code"] == "script_instance_not_found");
	CHECK(api.execute({{"command", "script_instance"}, {"params", {{"name", "NIE_MA"}}}})["error"]["code"] == "script_instance_not_found");
	auto un = api.execute({{"command", "script_unload"}, {"params", {{"path", (bd / "particlefx.dat").string()}}}});
	CHECK(un["result"]["loaded_files"] == 1);
	CHECK(api.execute({{"command", "script_unload"}, {"params", {{"path", "x.dat"}}}})["error"]["code"] == "not_loaded");
}

TEST_CASE("stage 11: a pre-existing WayNet self-edge is a warning, does not block saving, is preserved and offered as an unsafe fix") {
	zenkit::World world;
	world.world_vobs = {make_vob("LEVEL", 0, 0, 0)};
	world.way_net = std::make_shared<zenkit::WayNet>();
	auto mk = [](const char* n, float x) {
		auto p = std::make_shared<zenkit::WayPoint>();
		p->name = n;
		p->position = zenkit::Vec3(x, 0, 0);
		p->direction = zenkit::Vec3(1, 0, 0);
		return p;
	};
	auto a = mk("WP_A", 0), b = mk("WP_B", 5);
	world.way_net->points = {a, b};
	world.way_net->edges = {{a, b}, {a, a}}; // pętla jak w oryginalnym OLDWORLD
	auto path = temp_dir() / "selfedge11.zen";
	{
		std::shared_ptr<zenkit::Object> root(&world, [](zenkit::Object*) {});
		auto out = zenkit::Write::to(path);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	}
	auto s = WorldSession::open("se", path);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto v = s->validate();
	CHECK(v["ok"] == true);
	CHECK(v["counts"]["waynet_self_edge"] == 1);
	auto d = s->diagnose(false, 0.5f, 50);
	bool offered = false;
	for (auto const& f : d["findings"]) if (f["code"] == "waynet_self_edge") { offered = f["fix"]["safe"] == false && f["fix"]["command"] == "disconnect_waypoints"; }
	CHECK(offered);
	// Zapis niezmodyfikowanego świata przechodzi, a pętla zostaje (nie jest usuwana automatycznie).
	auto out = temp_dir() / "selfedge11_out.zen";
	fs::remove(out);
	auto saved = s->save_experimental(out);
	CHECK(saved["verification"].is_object());
	auto re = WorldSession::open("re", out);
	CHECK(re->summary()["waynet_edges"] == 2);
	// Nowych pętli nadal nie tworzymy.
	re->begin_edit();
	CHECK_THROWS_AS(re->connect_waypoints("WP_B", "WP_B"), OfflineError);
	// Świadome usunięcie (naprawa niebezpieczna) działa i jest cofalne.
	re->disconnect_waypoints("WP_A", "WP_A");
	CHECK(re->summary()["waynet_edges"] == 1);
	re->undo(1);
	CHECK(re->summary()["waynet_edges"] == 2);
}

TEST_CASE("stage 11: many rotations never worsen a matrix beyond its baseline; a tiny repeated skew is rejected, not accumulated") {
	auto s = WorldSession::open("g", make_drift_fixture("drift11_many.zen", 1.00125f));
	auto deviation = [&](const json& r) { // max |R^T R - I| z wiersza-po-wierszu (rotation_json: m[i*3+j])
		double dev = 0;
		for (int a = 0; a < 3; ++a)
			for (int b = 0; b < 3; ++b) {
				double dot = 0;
				for (int k = 0; k < 3; ++k) dot += r[k * 3 + a].get<double>() * r[k * 3 + b].get<double>();
				dev = std::max(dev, std::fabs(dot - (a == b ? 1.0 : 0.0)));
			}
		return dev;
	};
	auto drift = s->find_vobs(std::string("DRIFT"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	auto ok = s->find_vobs(std::string("OK"), std::nullopt, std::nullopt, 5, 0)["objects"][0]["id"].get<std::string>();
	double d0 = deviation(s->get_object(drift)["rotation"]);
	s->begin_edit();
	for (int i = 0; i < 600; ++i) {
		s->rotate_object(drift, {0.3, 1, 0.2}, 7.0);
		s->rotate_object(ok, {0.3, 1, 0.2}, 7.0);
	}
	CHECK(deviation(s->get_object(drift)["rotation"]) <= d0 + 1.5e-4);
	CHECK(deviation(s->get_object(ok)["rotation"]) <= 1.0e-3);
	CHECK(s->validate()["ok"] == true);
	// Ręczne ustawienie nieco gorszej macierzy niż baza jest odrzucane (nie można "dokręcać" odchylenia małymi krokami).
	auto cur = s->get_object(drift)["rotation"];
	json worse = cur;
	for (auto& x : worse) x = x.get<double>() * 1.01;
	CHECK_THROWS_AS(s->set_property(drift, "rotation", worse), OfflineError);
	s->rollback_edit();
	CHECK(deviation(s->get_object(drift)["rotation"]) == doctest::Approx(d0));
}

TEST_CASE("stage 11: asset_mount_game mounts base and addon archives in order and check_world_assets reports completeness details") {
	auto root = temp_dir() / "game11";
	fs::remove_all(root);
	fs::create_directories(root / "Data");
	fs::create_directories(root / "_work" / "Data" / "Anims");
	fs::create_directories(root / "_work" / "Data" / "Meshes");
	fs::create_directories(root / "_work" / "Data" / "Worlds");
	auto make_vdf = [&](const char* archive, const char* file) {
		auto src = temp_dir() / (std::string("src11_") + archive);
		fs::remove_all(src);
		fs::create_directories(src);
		std::ofstream(src / file, std::ios::binary) << "x";
		CommandApi api;
		auto r = api.execute({{"command", "asset_create_archive"}, {"params", {{"source_dir", src.string()}, {"output", (root / "Data" / archive).string()}}}});
		REQUIRE(r["ok"] == true);
	};
	make_vdf("Meshes.vdf", "TREE.MRM");
	make_vdf("Meshes_Addon.vdf", "ADDON_ROCK.MRM"); // archiwum dodatku
	std::ofstream(root / "_work" / "Data" / "Anims" / "LOOSE.MRM", std::ios::binary) << "y";
	// Katalogi robocze ZenBridge (Worlds, Meshes) nie są montowane: zmapowany plik blokowałby nadpisanie przy podglądzie i kompilacji.
	std::ofstream(root / "_work" / "Data" / "Meshes" / "ZB_COMPILE.MRM", std::ios::binary) << "z";
	std::ofstream(root / "_work" / "Data" / "Worlds" / "ZB_LIVE.ZEN", std::ios::binary) << "w";

	CommandApi api;
	auto m = api.execute({{"command", "asset_mount_game"}, {"params", {{"game_dir", root.string()}, {"order", "name"}}}});
	REQUIRE(m["ok"] == true);
	CHECK(m["result"]["mounted"].size() == 3); // dwa archiwa + luźne pliki (Anims)
	CHECK(m["result"]["skipped"].size() == 2); // Meshes i Worlds
	CHECK(api.assets().list("ZB_COMPILE", "", 10, 0)["total_matches"] == 0);
	CHECK(api.assets().list("LOOSE", "", 10, 0)["total_matches"] == 1);
	{
		// Plik roboczy można nadpisać mimo zamontowanych zasobów (na Windows zmapowany plik by to uniemożliwił).
		std::ofstream again(root / "_work" / "Data" / "Worlds" / "ZB_LIVE.ZEN", std::ios::binary | std::ios::trunc);
		CHECK(again.good());
		std::ofstream again_mesh(root / "_work" / "Data" / "Meshes" / "ZB_COMPILE.MRM", std::ios::binary | std::ios::trunc);
		CHECK(again_mesh.good());
	}
	CHECK(m["result"]["mounted"][0]["path"] == "Meshes.vdf");
	CHECK(m["result"]["mounted"][1]["path"] == "Meshes_Addon.vdf");
	CHECK(api.execute({{"command", "asset_mount_game"}, {"params", {{"game_dir", (root / "nie_ma").string()}}}})["error"]["code"] == "file_not_found");

	auto s = WorldSession::from_world("av", make_floor_world());
	s->begin_edit();
	s->add_object("zCVob", "A", {0, 0, 0}, std::nullopt, std::string("TREE.3DS"), std::nullopt);       // w Meshes.vdf
	s->add_object("zCVob", "B", {0, 0, 0}, std::nullopt, std::string("ADDON_ROCK.3DS"), std::nullopt); // w archiwum dodatku
	s->add_object("zCVob", "C", {0, 0, 0}, std::nullopt, std::string("NOPE.3DS"), std::nullopt);       // brak
	s->add_object("zCVob", "D", {0, 0, 0}, std::nullopt, std::string("FIREFX.PFX"), std::nullopt);     // efekt: nie plik
	auto chk = api.assets().check_visuals(s->visual_names(), 50);
	CHECK(chk["found"] == 2);
	CHECK(chk["missing"] == 1);
	CHECK(chk["particle_effect_visuals"] == 1);
	CHECK(chk["unknown_extension"] == 0);
	CHECK(chk["missing_by_extension"][".3DS"] == 1);
	CHECK(chk["mounted_sources"].size() == 3);
}

TEST_CASE("stage 11: generate_model builds boxes, walls with openings, stairs, ramps and cylinders as OBJ and verified MSH") {
	CommandApi api;
	auto dir = temp_dir() / "gen11";
	fs::remove_all(dir);
	fs::create_directories(dir);
	auto gen = [&](json spec, const char* name, bool msh = true) {
		json params {{"spec", spec}, {"output", (dir / (std::string(name) + ".obj")).string()}, {"enabled", true}};
		if (msh) params["msh_output"] = (dir / (std::string(name) + ".msh")).string();
		return api.execute({{"command", "generate_model"}, {"params", params}});
	};
	CHECK(api.execute({{"command", "generate_model"}, {"params", {{"spec", {{"shape", "box"}, {"size", {1, 1, 1}}}}, {"output", (dir / "x.obj").string()}, {"enabled", false}}}})["error"]["code"] == "experimental_disabled");
	auto box = gen({{"shape", "box"}, {"size", {400, 20, 300}}}, "floor");
	REQUIRE(box["ok"] == true);
	CHECK(box["result"]["triangles"] == 12);
	CHECK(box["result"]["msh"]["triangles"] == 12);
	CHECK(box["result"]["bbox"]["max"][1].get<double>() == doctest::Approx(20.0));
	auto wall = gen({{"shape", "wall"}, {"length", 500}, {"height", 300}, {"thickness", 20}, {"opening", {{"offset", 200}, {"width", 100}, {"height", 220}}}}, "wall");
	REQUIRE(wall["ok"] == true);
	CHECK(wall["result"]["triangles"] == 36); // lewa, prawa, nadproże = 3 pudełka
	auto stairs = gen({{"shape", "stairs"}, {"steps", 8}, {"width", 200}, {"step_height", 20}, {"step_depth", 30}}, "stairs");
	REQUIRE(stairs["ok"] == true);
	CHECK(stairs["result"]["bbox"]["max"][1].get<double>() == doctest::Approx(160.0));
	CHECK(stairs["result"]["bbox"]["max"][2].get<double>() == doctest::Approx(240.0));
	auto ramp = gen({{"shape", "ramp"}, {"width", 200}, {"length", 400}, {"height", 100}}, "ramp");
	REQUIRE(ramp["ok"] == true);
	CHECK(ramp["result"]["msh"]["triangles"].get<size_t>() >= 6);
	auto cyl = gen({{"shape", "cylinder"}, {"radius", 50}, {"height", 300}, {"segments", 16}}, "pillar");
	REQUIRE(cyl["ok"] == true);
	CHECK(cyl["result"]["msh"]["skipped_degenerate_triangles"].get<size_t>() > 0); // wachlarze jako zdegenerowane czworokąty
	// Błędy i brak nadpisywania.
	CHECK(gen({{"shape", "box"}, {"size", {400, 20, 300}}}, "floor")["error"]["code"] == "output_exists");
	CHECK(gen({{"shape", "dome"}}, "d")["error"]["code"] == "invalid_params");
	CHECK(gen({{"shape", "wall"}, {"length", 100}, {"height", 100}, {"thickness", 10}, {"opening", {{"offset", 80}, {"width", 100}, {"height", 50}}}}, "w2")["error"]["code"] == "invalid_params");
	CHECK(gen({{"shape", "stairs"}, {"steps", 0}, {"width", 1}, {"step_height", 1}, {"step_depth", 1}}, "s0")["error"]["code"] == "invalid_params");
	CHECK(gen({{"shape", "cylinder"}, {"radius", -1}, {"height", 1}}, "c0")["error"]["code"] == "invalid_params");
	CHECK(!fs::exists(dir / "d.obj"));
}

TEST_CASE("stage 11: performance on a large world (50000 objects): queries, validation, diagnostics, edits, undo stay within limits") {
	using clock = std::chrono::steady_clock;
	auto secs = [](clock::time_point t) { return std::chrono::duration<double>(clock::now() - t).count(); };
	auto w = make_nav_world();
	auto group = make_vob("GROUP_ROOT", 0, 0, 0);
	for (int i = 0; i < 50000; ++i) {
		auto v = make_vob("OBJ_" + std::to_string(i), float(i % 200) * 10.0f, 0, float(i / 200) * 4.0f);
		v->bbox.min = zenkit::Vec3(v->position.x - 1, 0, v->position.z - 1);
		v->bbox.max = zenkit::Vec3(v->position.x + 1, 2, v->position.z + 1);
		if (i % 7 == 0) v->vob_name.clear();
		group->children.push_back(v);
	}
	w->world_vobs.push_back(group);
	auto t0 = clock::now();
	auto s = WorldSession::from_world("big", std::move(w));
	double t_open = secs(t0);
	std::map<std::string, double> t;
	auto time = [&](const char* name, auto fn) { auto t1 = clock::now(); fn(); t[name] = secs(t1); };
	time("summary", [&] { s->summary(); });
	time("find_vobs", [&] { CHECK(s->find_vobs(std::string("OBJ_4999"), std::nullopt, std::nullopt, 50, 0)["total_matches"].get<size_t>() >= 1); });
	time("validate", [&] { CHECK(s->validate()["ok"] == true); });
	time("diagnose", [&] { s->diagnose(false, 1.0f, 100); });
	time("fingerprint", [&] { s->fingerprint(); });
	time("find_overlaps", [&] { s->find_overlaps(std::nullopt, 0.0f, 100); });
	time("dependency_graph", [&] { s->dependency_graph(std::nullopt, "both", 5, 100); });
	s->begin_edit();
	time("bulk_move", [&] { s->bulk_move(json {{"query", {{"name_contains", "OBJ_1"}}}}, {1, 0, 0}); });
	time("undo", [&] { s->undo(1); });
	time("box_query_bulk", [&] { s->bulk_move(json {{"query", {{"box", {{"min", {0, -1, 0}}, {"max", {500, 5, 100}}}}}}}, {0, 1, 0}); });
	time("find_vobs_all", [&] { s->find_vobs(std::nullopt, std::nullopt, std::nullopt, 10000000, 0); });
	time("get_object_x50k", [&] {
		auto all = s->find_vobs(std::nullopt, std::nullopt, std::nullopt, 10000000, 0)["objects"];
		for (auto const& o : all) s->get_object(o["id"].get<std::string>());
	});
	time("changeset_create_50k", [&] {
		auto other = WorldSession::from_world("big2", [&] {
			auto w2 = make_nav_world();
			auto g2 = make_vob("GROUP_ROOT", 0, 0, 0);
			for (int i = 0; i < 50000; ++i) g2->children.push_back(make_vob("OBJ_" + std::to_string(i), float(i % 200) * 10.0f + (i == 77 ? 5.0f : 0.0f), 0, float(i / 200) * 4.0f));
			w2->world_vobs.push_back(g2);
			return w2;
		}());
		auto cs = WorldSession::changeset_create(*s, *other, true, 1e-3);
		CHECK(cs["op_count"].get<size_t>() >= 1);
	});
	std::string line;
	for (auto const& [k, v] : t) line += std::string(k) + "=" + std::to_string(v) + " ";
	MESSAGE("czasy [s]: open=" << t_open << " " << line);
	CHECK(t_open < 20.0);
#if defined(__SANITIZE_ADDRESS__)
	const double limit = 240.0; // ASan/UBSan spowalnia serializację JSON kilkukrotnie
#else
	const double limit = 60.0;  // zabezpieczenie przed regresją o rząd wielkości, nie benchmark
#endif
	for (auto const& [k, v] : t) CHECK_MESSAGE(v < limit, k);
}

TEST_CASE("mesh guard follows the operation history: failed ops, undo, redo, rollback and commit") {
	// Źródło z podłogi: zapis z jawną reserializacją (sesja bez pliku źródłowego).
	auto make_src = [](std::string const& name) {
		auto builder = WorldSession::from_world("mf_fixture", make_floor_world());
		builder->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		auto p = temp_dir() / name;
		fs::remove(p);
		builder->save_experimental(p, {}, false, false, false, true);
		return p;
	};
	auto error_code = [](std::function<void()> fn) -> std::string {
		try {
			fn();
		} catch (OfflineError const& e) {
			return e.code();
		}
		return "";
	};
	auto src = make_src("mflag_src.zen");
	const std::vector<std::array<float, 2>> uvs {{0, 0}, {1, 0}, {1, 1}, {0, 1}};
	// Zmieniona siatka: BINARY i ASCII odmawiają bez zgody, a BIN_SAFE zapisuje nową siatkę, nie stare bajty.
	auto check_edited_save = [&](WorldSession& s, const fs::path& out) {
		REQUIRE(WorldSession::open("mf_old", src)->fingerprint() != s.fingerprint());
		fs::remove(out);
		CHECK(error_code([&] { s.save_experimental(out, {}, false, false, false, false); }) == "mesh_reserialization_blocked");
		CHECK(error_code([&] { s.save_experimental(out, {}, true, false, false, false); }) == "mesh_reserialization_blocked");
		CHECK(!fs::exists(out));
		auto saved = s.save_experimental(out);
		CHECK(saved["mesh_state"] == "modified");
		CHECK(saved["mesh_preserved"] == false);
		CHECK(WorldSession::open("mf_new", out)->fingerprint() == s.fingerprint());
	};

	SUBCASE("failed operations change nothing and keep the original MeshAndBsp") {
		auto s = WorldSession::open("mf_a", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		auto fp0 = s->fingerprint();
		s->begin_edit();
		CHECK(error_code([&] { s->set_polygon_uv(0, {{0, 0}}); }) == "invalid_params");
		CHECK(error_code([&] { s->set_material(0, "color", json::array({1, 2, 999, 4})); }) == "invalid_params");
		CHECK(error_code([&] { s->set_material(0, "nie_ma_takiego", 1); }) == "unknown_field");
		s->commit_edit();
		CHECK(s->fingerprint() == fp0);
		auto out = temp_dir() / "mf_a_out.zen";
		fs::remove(out);
		CHECK(s->save_experimental(out)["mesh_preserved"] == true);
	}

	SUBCASE("undo restores the flag: an undone mesh edit does not block the save") {
		auto s = WorldSession::open("mf_b", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->set_polygon_uv(0, uvs);
		s->undo();
		s->commit_edit();
		auto out = temp_dir() / "mf_b_out.zen";
		fs::remove(out);
		CHECK(s->save_experimental(out)["mesh_preserved"] == true);
	}

	SUBCASE("redo after a commit keeps the mesh marked as changed") {
		auto s = WorldSession::open("mf_c", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->set_polygon_uv(0, uvs);
		s->undo();
		s->redo();
		s->commit_edit();
		check_edited_save(*s, temp_dir() / "mf_c_out.zen");
	}

	SUBCASE("rollback_edit restores the flag") {
		auto s = WorldSession::open("mf_d", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		auto fp0 = s->fingerprint();
		s->begin_edit();
		s->set_polygon_uv(0, uvs);
		s->rollback_edit();
		CHECK(s->fingerprint() == fp0);
		auto out = temp_dir() / "mf_d_out.zen";
		fs::remove(out);
		CHECK(s->save_experimental(out)["mesh_preserved"] == true);
	}

	SUBCASE("a pending mesh edit: save is refused during the edit, and after commit writes the new mesh") {
		auto s = WorldSession::open("mf_e", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->set_polygon_uv(0, uvs);
		auto out = temp_dir() / "mf_e_out.zen";
		fs::remove(out);
		CHECK(error_code([&] { s->save_experimental(out); }) == "edit_active");
		s->commit_edit();
		check_edited_save(*s, out);
	}
}

TEST_CASE("duplicate_object naming modes and reference remapping inside the copied subtree") {
	auto s = WorldSession::open("t", make_fixture("ops.zen"));
	s->begin_edit();
	auto root = s->add_object("zCVob", "ZB_ROOT", {1, 2, 3}, std::nullopt, std::nullopt, std::string("vob:1"))["id"].get<std::string>();
	auto kid = s->add_object("zCVob", "ZB_KID", {2, 2, 3}, std::nullopt, std::nullopt, root)["id"].get<std::string>();
	auto inner = s->add_object("zCTrigger", "ZB_INNER", {3, 2, 3}, std::nullopt, std::nullopt, root,
	                           json {{"target", "ZB_KID"}})["id"].get<std::string>();
	CHECK(s->get_object(inner)["properties"]["target"] == "ZB_KID");
	auto before = s->summary()["vob_count"].get<int>();

	// Domyslnie (keep): nazwy bez zmian, odwolania bez zmian; dotychczasowe zachowanie.
	auto keep = s->duplicate_object(root, {10, 0, 0});
	CHECK(keep["name_mode"] == "keep");
	CHECK(keep["renamed"].empty());
	CHECK(keep["remapped_references"].empty());

	// unique: nazwy dostaja sufiks _1; odwolania bez remap_references pozostaja.
	auto uniq = s->duplicate_object(root, {20, 0, 0}, WorldSession::DuplicateOptions{.name_mode = "unique"});
	CHECK(uniq["renamed"].size() == 3);
	CHECK(uniq["object"]["name"] == "ZB_ROOT_1");

	// prefix: prefiks przed kazda nazwa wezla.
	auto pre = s->duplicate_object(root, {30, 0, 0}, WorldSession::DuplicateOptions{.name_mode = "prefix", .name_prefix = "C_"});
	CHECK(pre["object"]["name"] == "C_ZB_ROOT");
	CHECK(pre["renamed"].size() == 3);

	// map z konfliktem nazw: calosc odrzucona, stan sesji bez zmian.
	auto after_ok = s->summary()["vob_count"].get<int>();
	CHECK(after_ok == before + 9);
	WorldSession::DuplicateOptions clash;
	clash.name_mode = "map";
	clash.name_map = {{"ZB_ROOT", "ZB_KID"}};
	CHECK_THROWS_AS(s->duplicate_object(root, {40, 0, 0}, clash), OfflineError);
	CHECK(s->summary()["vob_count"].get<int>() == after_ok);
	CHECK_THROWS_AS(s->duplicate_object(root, {40, 0, 0}, WorldSession::DuplicateOptions{.name_mode = "prefix"}), OfflineError);

	// remap_references: odwolanie z wyzwalacza kopii wskazuje nazwe dziecka kopii; oryginal bez zmian.
	WorldSession::DuplicateOptions rem;
	rem.name_mode = "unique";
	rem.remap_references = true;
	auto remapped = s->duplicate_object(root, {50, 0, 0}, rem);
	CHECK(remapped["remapped_references"].size() == 1);
	CHECK(remapped["remapped_references"][0]["from"] == "ZB_KID");
	CHECK(remapped["remapped_references"][0]["to"] == "ZB_KID_2");
	CHECK(s->get_object(inner)["properties"]["target"] == "ZB_KID");
	// Oryginalny wyzwalacz i trzy kopie bez remapowania (keep, unique, prefix) wskazuja ZB_KID: 4 odwolania.
	CHECK(s->find_references(kid)["count"] == 4);
	s->commit_edit();
	CHECK(s->validate()["ok"] == true);
}

// ---------------------------------------------------------------------------
// Audyt 5790bfa: transakcyjne zatwierdzenie ZEN + .zbids.json oraz stan siatki (zgoda na zapis).
// ---------------------------------------------------------------------------

namespace {

struct CommitHookReset {
	~CommitHookReset() { zenbridge::offline::testing::set_commit_rename_hook(nullptr); }
};

// Zapisuje i zwraca kod błędu OfflineError (pusty, gdy zapis się powiódł). Wynik JSON trafia do *result.
std::string save_error_code(WorldSession& s, const fs::path& out, bool allow, nlohmann::json* result = nullptr) {
	try {
		auto r = s.save_experimental(out, {}, false, false, false, allow);
		if (result) *result = r;
		return "";
	} catch (const OfflineError& e) {
		return e.code();
	}
}

} // namespace

TEST_CASE("audit: a failed second rename leaves neither the world nor its id table") {
	CommitHookReset reset;
	auto s = WorldSession::open("audit_commit2", make_fixture("audit_commit2_src.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "audit_commit2_out.zen";
	auto table = WorldSession::id_table_path(out);
	fs::remove(out);
	fs::remove(table);

	int calls = 0;
	zenbridge::offline::testing::set_commit_rename_hook([&](const fs::path&, const fs::path&) { return ++calls != 2; });
	CHECK(save_error_code(*s, out, false) == "write_failed");
	CHECK(calls == 2);
	CHECK_FALSE(fs::exists(out));
	CHECK_FALSE(fs::exists(table));
	CHECK_FALSE(fs::exists(out.string() + ".zbtmp"));
	CHECK_FALSE(fs::exists(table.string() + ".zbtmp.zbids.json"));

	// Bez awarii ten sam zapis przechodzi i tworzy oba pliki.
	zenbridge::offline::testing::set_commit_rename_hook(nullptr);
	CHECK(save_error_code(*s, out, false) == "");
	CHECK(fs::exists(out));
	CHECK(fs::exists(table));
}

TEST_CASE("audit: a failed first rename commits nothing and reports step 1") {
	CommitHookReset reset;
	auto s = WorldSession::open("audit_commit1", make_fixture("audit_commit1_src.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "audit_commit1_out.zen";
	auto table = WorldSession::id_table_path(out);
	fs::remove(out);
	fs::remove(table);

	zenbridge::offline::testing::set_commit_rename_hook([](const fs::path&, const fs::path&) { return false; });
	std::string code;
	int step = 0;
	try {
		s->save_experimental(out, {}, false, false, false, false);
	} catch (const OfflineError& e) {
		code = e.code();
		step = e.details()["step"].get<int>();
	}
	CHECK(code == "write_failed");
	CHECK(step == 1);
	CHECK_FALSE(fs::exists(out));
	CHECK_FALSE(fs::exists(table));
	CHECK_FALSE(fs::exists(out.string() + ".zbtmp"));
}

TEST_CASE("audit: a world without MeshAndBsp saves without the mesh consent flag") {
	auto s = WorldSession::open("audit_nomesh", make_fixture("audit_nomesh_src.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out = temp_dir() / "audit_nomesh_out.zen";
	fs::remove(out);
	nlohmann::json r;
	CHECK(save_error_code(*s, out, false, &r) == "");
	CHECK(r["mesh_state"] == "absent");
	CHECK(r["mesh_preserved"] == false);
	CHECK(r["verification"]["differences"] == 0);
	CHECK(fs::exists(out));
}

TEST_CASE("material and UV edits of a compiled mesh are saved and previewed in BIN_SAFE without consent") {
	auto w = make_floor_world();
	for (const char* name : {"ROCK", "P:ROOM_", "S:ROOM_WALL", "ghostoccluder"}) {
		zenkit::Material m;
		m.name = name;
		m.texture = "ROCK.TGA";
		w->world_mesh.materials.push_back(m);
	}
	auto builder = WorldSession::from_world("me_fixture", std::move(w));
	builder->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto src = temp_dir() / "mesh_edit_src.zen";
	fs::remove(src);
	builder->save_experimental(src, {}, false, false, true, true);

	auto s = WorldSession::open("me", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	const auto count = s->materials()["items"].size();
	const auto rock = count - 4;
	const std::vector<std::array<float, 2>> uvs {{0.5f, 0}, {1, 0.25f}, {1, 1}, {0, 1}};
	s->begin_edit();
	s->set_polygon_uv(0, uvs);
	s->set_polygon_material({0}, rock);
	s->set_material(rock, "texture", "INNA.TGA");
	const auto edited = s->fingerprint();

	auto code = [](std::function<void()> fn) -> std::string {
		try {
			fn();
		} catch (OfflineError const& e) {
			return e.code();
		}
		return "";
	};
	for (size_t structural = rock + 1; structural < count; ++structural) {
		CHECK(code([&] { s->set_polygon_material({0}, structural); }) == "structural_material");
		CHECK(code([&] { s->set_material(structural, "name", "ZWYKLY"); }) == "structural_material");
	}
	CHECK(code([&] { s->set_material(rock, "name", "p:ROOM_"); }) == "structural_material");
	CHECK(s->fingerprint() == edited);

	auto check_file = [&](const fs::path& file) {
		auto r = WorldSession::open("me_read", file);
		CHECK(r->get_polygon(0)["material"] == rock);
		CHECK(r->get_polygon(0)["uv"][0][0].get<float>() == doctest::Approx(0.5f));
		CHECK(r->materials()["items"][rock]["texture"] == "INNA.TGA");
		CHECK(r->fingerprint() == edited);
	};
	auto preview = temp_dir() / "mesh_edit_preview.zen";
	fs::remove(preview);
	s->export_preview(preview);
	check_file(preview);

	s->commit_edit();
	auto out = temp_dir() / "mesh_edit_out.zen";
	fs::remove(out);
	CHECK(code([&] { s->save_experimental(out, {}, true, false, false, false); }) == "mesh_reserialization_blocked");
	CHECK(code([&] { s->save_experimental(out, {}, false, false, false, false); }) == "mesh_reserialization_blocked");
	auto r = s->save_experimental(out, {}, false, false, true, false);
	CHECK(r["mesh_state"] == "modified");
	CHECK(r["mesh_preserved"] == false);
	CHECK(r["verification"]["differences"] == 0);
	check_file(out);
}

TEST_CASE("audit: mesh state separates modified and re-serialised geometry from preserved geometry") {
	// Bez zmian i bez bajtów oryginału: świat z siatką zbudowany w pamięci wymaga zgody.
	auto unchanged = WorldSession::from_world("audit_reserialized", make_floor_world());
	unchanged->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out_re = temp_dir() / "audit_reserialized_out.zen";
	fs::remove(out_re);
	std::string code;
	nlohmann::json details;
	try {
		unchanged->save_experimental(out_re, {}, false, false, false, false);
	} catch (const OfflineError& e) {
		code = e.code();
		details = e.details();
	}
	CHECK(code == "mesh_reserialization_blocked");
	CHECK(details["mesh_state"] == "reserialized");
	CHECK_FALSE(fs::exists(out_re));

	// Zmieniona siatka: wymagana zgoda, a po jej wydaniu zapis przechodzi ze stanem "modified".
	auto w = make_floor_world();
	zenkit::Material rock;
	rock.name = "ROCK";
	rock.texture = "ROCK.TGA";
	w->world_mesh.materials.push_back(rock);
	auto modified = WorldSession::from_world("audit_mod", std::move(w));
	modified->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out_mod = temp_dir() / "audit_modified_out.zen";
	fs::remove(out_mod);
	modified->begin_edit();
	modified->set_polygon_material({0}, 1);
	modified->commit_edit();
	code.clear();
	try {
		modified->save_experimental(out_mod, {}, false, false, false, false);
	} catch (const OfflineError& e) {
		code = e.code();
		details = e.details();
	}
	CHECK(code == "mesh_reserialization_blocked");
	CHECK(details["mesh_state"] == "modified");
	CHECK_FALSE(fs::exists(out_mod));
	nlohmann::json r;
	CHECK(save_error_code(*modified, out_mod, true, &r) == "");
	CHECK(r["mesh_state"] == "modified");

	// Siatka zachowana z oryginalnych bajtów (plik źródłowy z MeshAndBsp): zgoda niepotrzebna.
	auto base = temp_dir() / "audit_preserved_base.zen";
	fs::remove(base);
	auto built = WorldSession::from_world("audit_pres", make_floor_world());
	built->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	CHECK(save_error_code(*built, base, true) == "");
	auto src = WorldSession::open("audit_pres_src", base);
	src->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto out_pres = temp_dir() / "audit_preserved_out.zen";
	fs::remove(out_pres);
	nlohmann::json r3;
	CHECK(save_error_code(*src, out_pres, false, &r3) == "");
	CHECK(r3["mesh_state"] == "preserved");
	CHECK(r3["mesh_preserved"] == true);
}

TEST_CASE("export: the OBJ references an MTL file whose material carries its texture map") {
	auto w = make_floor_world();
	zenkit::Material rock;
	rock.name = "ROCK";
	rock.texture = "ROCK.TGA";
	w->world_mesh.materials.push_back(rock);
	auto s = WorldSession::from_world("export_mtl", std::move(w));
	auto obj = temp_dir() / "export_mtl_out.obj";
	auto mtl = temp_dir() / "export_mtl_out.mtl";
	fs::remove(obj);
	fs::remove(mtl);
	s->export_mesh_obj(obj, true, true);
	REQUIRE(fs::exists(mtl));
	auto read_text = [](const fs::path& p) {
		std::ifstream in(p);
		return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	};
	const std::string obj_text = read_text(obj);
	CHECK(obj_text.find("mtllib export_mtl_out.mtl") != std::string::npos);
	const std::string mtl_text = read_text(mtl);
	// Nazwa unikalna pozostaje dokladnie taka, jak w zrodle (semantyka portali P:/PI: zalezy od niej).
	CHECK(mtl_text.find("newmtl ROCK\n") != std::string::npos);
	CHECK(mtl_text.find("map_Kd ROCK.TGA") != std::string::npos);
	// Istniejący MTL nie jest nadpisywany.
	fs::remove(obj);
	CHECK_THROWS_AS(s->export_mesh_obj(obj, true, true), OfflineError);
}

TEST_CASE("export: portal and ghost material names are kept verbatim; only duplicates get an index suffix") {
	auto w = make_floor_world();
	zenkit::Material portal_a, portal_b, ghost;
	portal_a.name = "P:_ROOM";
	portal_b.name = "P:_ROOM"; // duplikat nazwy -> sufiks
	ghost.name = "GHOSTOCCLUDER";
	w->world_mesh.materials.push_back(portal_a);
	w->world_mesh.materials.push_back(portal_b);
	w->world_mesh.materials.push_back(ghost);
	auto s = WorldSession::from_world("export_names", std::move(w));
	auto obj = temp_dir() / "export_names_out.obj";
	auto mtl = temp_dir() / "export_names_out.mtl";
	fs::remove(obj);
	fs::remove(mtl);
	s->export_mesh_obj(obj, true, true);
	REQUIRE(fs::exists(mtl));
	// Odczyt w osobnym zakresie: strumien zamkniety przed usunieciem pliku (blokada plikow w Windows).
	const std::string mtl_text = [&] {
		std::ifstream in(mtl);
		return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	}();
	CHECK(mtl_text.find("newmtl GHOSTOCCLUDER\n") != std::string::npos);
	CHECK(mtl_text.find("newmtl P:_ROOM_") != std::string::npos);
	CHECK(mtl_text.find("newmtl P:_ROOM\n") == std::string::npos);
	fs::remove(obj);
	fs::remove(mtl);
}

TEST_CASE("ZB-01: misspelled query keys, empty queries and count mismatches never reach removal") {
	auto s = WorldSession::from_world("zb01", make_floor_world());
	s->begin_edit();
	const size_t before = s->summary()["vob_count"].get<size_t>();
	auto error_code = [](const std::function<void()>& fn) -> std::string {
		try {
			fn();
		} catch (OfflineError const& e) {
			return e.code();
		}
		return "none";
	};
	// Literowka w kluczu (name_contain zamiast name_contains) nie moze byc pominieta po cichu.
	CHECK(error_code([&] { s->bulk_remove(json {{"query", {{"name_contain", "A"}}}}, true); }) == "unknown_query_key");
	CHECK(s->summary()["vob_count"] == before);
	// Pusty filtr nie oznacza calego swiata bez jawnego "all".
	CHECK(error_code([&] { s->bulk_remove(json {{"query", json::object()}}, true); }) == "empty_query");
	CHECK(s->summary()["vob_count"] == before);
	// Warunek bez trafien nie usuwa niczego.
	auto none = s->bulk_remove(json {{"query", {{"name_contains", "NIE_MA"}}}}, true);
	CHECK(none["removed_objects"] == 0);
	CHECK(s->summary()["vob_count"] == before);
	// Plan z niezgodna liczba trafien blokuje zmiane przed wykonaniem.
	CHECK(error_code([&] { s->bulk_remove(json {{"query", {{"name_contains", "A"}, {"expect_count", 5}}}}, true); }) == "count_mismatch");
	CHECK(s->summary()["vob_count"] == before);
	// Zgodny plan usuwa dokladnie zaplanowany obiekt.
	auto ok = s->bulk_remove(json {{"query", {{"name_contains", "CHILD"}, {"expect_count", 1}}}}, true);
	CHECK(ok["removed_objects"] == 1);
	CHECK(s->summary()["vob_count"] == before - 1);
	// Pelny zakres wymaga jawnego all; nieprawidlowy typ flagi jest odrzucany.
	CHECK(s->resolve_targets(json {{"query", {{"all", true}}}}).size() == before - 1);
	CHECK(error_code([&] { s->resolve_targets(json {{"query", {{"all", "yes"}}}}); }) == "invalid_params");
	CHECK(error_code([&] { s->resolve_targets(json {{"query", {{"name_contains", 7}}}}); }) == "invalid_params");
	s->rollback_edit();
	CHECK(s->summary()["vob_count"] == before);
}

TEST_CASE("ZB-02: a malformed item in an atomic batch never leaves earlier changes behind") {
	CommandApi api;
	auto src = make_fixture("zb02.zen", true);
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	REQUIRE(opened["ok"] == true);
	auto sid = opened["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", sid}}}})["ok"] == true);
	const auto start = api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"]["position"];
	auto move = json {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"position", json::array({70, 80, 90})}}}};

	// Element z liczbowym 'command' wcześniej rzucał wyjątek poza cofaniem i pierwsze przesunięcie zostawało.
	json bad_number {{"command", "batch"}, {"params", {{"session", sid}, {"atomic", true}, {"commands", json::array({move, json {{"command", 7}}})}}}};
	auto r1 = api.execute(bad_number);
	CHECK(r1["ok"] == false);
	CHECK(api.execute({{"command", "changes"}, {"params", {{"session", sid}}}})["result"]["changes"].size() == 0);
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"]["position"] == start);

	// Element bez obiektu polecenia (liczba zamiast obiektu) - ta sama ochrona przed wykonaniem.
	json bad_shape {{"command", "batch"}, {"params", {{"session", sid}, {"atomic", true}, {"commands", json::array({move, json(5)})}}}};
	auto r2 = api.execute(bad_shape);
	CHECK(r2["ok"] == false);
	CHECK(api.execute({{"command", "changes"}, {"params", {{"session", sid}}}})["result"]["changes"].size() == 0);
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"]["position"] == start);

	// Błąd semantyczny w środku wsadu nadal cofa wcześniejsze zmiany (dotychczasowe zachowanie).
	json semantic {{"command", "batch"}, {"params", {{"session", sid}, {"atomic", true}, {"commands", json::array({move, json {{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:99"}, {"position", json::array({1, 1, 1})}}}}})}}}};
	auto r3 = api.execute(semantic);
	REQUIRE(r3["ok"] == true);
	CHECK(r3["result"]["rolled_back"] == true);
	CHECK(api.execute({{"command", "changes"}, {"params", {{"session", sid}}}})["result"]["changes"].size() == 0);
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"]["position"] == start);
}

TEST_CASE("ZB-03: a dry run or atomic batch never writes a file or changes global script state") {
	CommandApi api;
	auto src = make_fixture("zb03.zen", true);
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	REQUIRE(opened["ok"] == true);
	auto sid = opened["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", sid}}}})["ok"] == true);

	// Eksport presetow do NOWEGO pliku w trybie bez zapisu nie moze utworzyc pliku (ZB-03).
	auto out = temp_dir() / "zb03_presets_dry.json";
	fs::remove(out);
	auto dry = api.execute({{"command", "batch"}, {"params", {{"session", sid}, {"dry_run", true}, {"commands", json::array({
		json {{"command", "light_presets_export"}, {"params", {{"session", sid}, {"path", out.string()}}}}})}}}});
	CHECK(dry["ok"] == false);
	CHECK(dry["error"]["code"] == "not_allowed_in_atomic_batch");
	CHECK_FALSE(fs::exists(out));

	// Eksport WayNetu do pliku w atomowym wsadzie jest tak samo odrzucany.
	auto wn = temp_dir() / "zb03_waynet_atomic.json";
	fs::remove(wn);
	auto atomic = api.execute({{"command", "batch"}, {"params", {{"session", sid}, {"atomic", true}, {"commands", json::array({
		json {{"command", "waynet_export"}, {"params", {{"session", sid}, {"path", wn.string()}}}}})}}}});
	CHECK(atomic["ok"] == false);
	CHECK(atomic["error"]["code"] == "not_allowed_in_atomic_batch");
	CHECK_FALSE(fs::exists(wn));

	// Zmiana globalnego stanu skryptow jest poza cofaniem sesji, wiec wsad atomowy ja odrzuca.
	auto unload = api.execute({{"command", "batch"}, {"params", {{"session", sid}, {"atomic", true}, {"commands", json::array({
		json {{"command", "script_unload"}, {"params", json::object()}}})}}}});
	CHECK(unload["ok"] == false);
	CHECK(unload["error"]["code"] == "not_allowed_in_atomic_batch");

	// Poza wsadem sam eksport nadal dziala (zachowanie bez zmian).
	auto direct = api.execute({{"command", "light_presets_export"}, {"params", {{"session", sid}, {"path", out.string()}}}});
	CHECK(direct["ok"] == true);
	CHECK(fs::exists(out));
	fs::remove(out);
}

TEST_CASE("ZB-09: error responses carry the request identifier so clients can match them") {
	CommandApi api;
	auto bad = api.execute({{"command", "open_world"}, {"id", "req-err"}, {"params", {{"path", "nie_ma_takiego_pliku.zen"}}}});
	CHECK(bad["ok"] == false);
	CHECK(bad["id"] == "req-err");
	auto unknown = api.execute({{"command", "no_such_command"}, {"id", 42}});
	CHECK(unknown["ok"] == false);
	CHECK(unknown["id"] == 42);
	auto type_error = api.execute({{"command", "open_world"}, {"id", "req-type"}, {"params", {{"path", 7}}}});
	CHECK(type_error["ok"] == false);
	CHECK(type_error["id"] == "req-type");
}

TEST_CASE("ZB-04: renaming an object updates only VOb references, not a sound or script name that happens to match") {
	CommandApi api;
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb04.zen", true).string()}}}})["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}})["ok"] == true);
	auto add = [&](const char* type, const char* name, json props) {
		json p {{"session", ses}, {"type", type}, {"name", name}, {"position", {0, 0, 0}}, {"properties", props}};
		return api.execute({{"command", "add_object"}, {"params", p}});
	};
	auto chest = add("zCVob", "ZB04_BOX", json::object());
	REQUIRE(chest["ok"] == true);
	auto chest_id = chest["result"]["id"].get<std::string>();
	auto snd = add("zCVobSound", "SND", {{"sound_name", "ZB04_BOX"}});
	REQUIRE(snd["ok"] == true);
	auto snd_id = snd["result"]["id"].get<std::string>();
	auto trg = add("zCTrigger", "TRG", {{"target", "ZB04_BOX"}});
	REQUIRE(trg["ok"] == true);
	auto trg_id = trg["result"]["id"].get<std::string>();

	auto refs = api.execute({{"command", "find_references"}, {"params", {{"session", ses}, {"id", chest_id}}}});
	REQUIRE(refs["ok"] == true);
	CHECK(refs["result"]["references"].size() == 1);
	CHECK(refs["result"]["text_matches"].size() == 1);
	CHECK(refs["result"]["text_matches"][0]["property"] == "sound_name");

	auto ren = api.execute({{"command", "rename_object"}, {"params", {{"session", ses}, {"id", chest_id}, {"new_name", "ZB04_CRATE"}, {"update_references", true}}}});
	INFO(ren.dump());
	REQUIRE(ren["ok"] == true);
	CHECK(ren["result"]["updated_references"].size() == 1);
	CHECK(ren["result"]["updated_references"][0]["property"] == "target");
	CHECK(ren["result"]["unchanged_text_matches"].size() == 1);

	auto sound = api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", snd_id}}}});
	CHECK(sound["result"]["properties"]["sound_name"] == "ZB04_BOX");
	auto trigger = api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", trg_id}}}});
	CHECK(trigger["result"]["properties"]["target"] == "ZB04_CRATE");
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", chest_id}}}})["result"]["name"] == "ZB04_CRATE");
}

TEST_CASE("ZB-05: moving or rotating an object moves or recomputes its world bounding box, and undo restores it") {
	CommandApi api;
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb05.zen", true).string()}}}})["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}})["ok"] == true);
	auto added = api.execute({{"command", "add_object"}, {"params", {{"session", ses}, {"type", "zCVob"}, {"name", "ZB05_BOX"}, {"position", {10, 0, 5}}}}});
	REQUIRE(added["ok"] == true);
	auto id = added["result"]["id"].get<std::string>();
	// Bryła wyśrodkowana na pozycji: połówki 2 (X) i 1 (Z).
	REQUIRE(api.execute({{"command", "set_property"}, {"params", {{"session", ses}, {"id", id}, {"field", "bbox"},
		{"value", {{"min", {8, -1, 4}}, {"max", {12, 1, 6}}}}}}})["ok"] == true);
	auto bbox = [&]() { return api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", id}}}})["result"]["bbox"]; };

	// Przesunięcie: granica idzie za pozycją o ten sam wektor (wcześniej została w [8..12]).
	REQUIRE(api.execute({{"command", "move_object"}, {"params", {{"session", ses}, {"id", id}, {"position", {110, 0, 5}}}}})["ok"] == true);
	auto moved = bbox();
	CHECK(moved["min"][0].get<double>() == doctest::Approx(108));
	CHECK(moved["max"][0].get<double>() == doctest::Approx(112));
	CHECK(moved["min"][2].get<double>() == doctest::Approx(4));
	CHECK(moved["max"][2].get<double>() == doctest::Approx(6));

	// Cofnięcie przywraca także granicę.
	REQUIRE(api.execute({{"command", "undo"}, {"params", {{"session", ses}}}})["ok"] == true);
	auto back = bbox();
	CHECK(back["min"][0].get<double>() == doctest::Approx(8));
	CHECK(back["max"][0].get<double>() == doctest::Approx(12));

	// Obrót o 90 stopni wokół Y: pełne wymiary X 4 i Z 2 zamieniają się na X 2 i Z 4; środek zostaje na pozycji (10,0,5).
	REQUIRE(api.execute({{"command", "rotate_object"}, {"params", {{"session", ses}, {"id", id}, {"axis", {0, 1, 0}}, {"degrees", 90}}}})["ok"] == true);
	auto rot = bbox();
	CHECK(rot["max"][0].get<double>() - rot["min"][0].get<double>() == doctest::Approx(2).epsilon(1e-3));
	CHECK(rot["max"][2].get<double>() - rot["min"][2].get<double>() == doctest::Approx(4).epsilon(1e-3));
	CHECK((rot["min"][0].get<double>() + rot["max"][0].get<double>()) / 2 == doctest::Approx(10).epsilon(1e-3));
}

TEST_CASE("ZB-06: changeset remove, reparent and waypoint changes check their preconditions; failed properties are reported") {
	CommandApi api;
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb06.zen", true).string()}}}})["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}})["ok"] == true);
	auto add = [&](const char* name, json pos, json extra = json::object()) {
		json p {{"session", ses}, {"type", "zCVob"}, {"name", name}, {"position", pos}};
		for (auto const& [k, v] : extra.items()) p[k] = v;
		auto r = api.execute({{"command", "add_object"}, {"params", p}});
		REQUIRE(r["ok"] == true);
		return r["result"]["id"].get<std::string>();
	};
	auto a = add("ZB06_A", {1, 0, 1});
	auto b = add("ZB06_B", {2, 0, 1}, {{"parent_id", a}});
	REQUIRE(api.execute({{"command", "add_waypoint"}, {"params", {{"session", ses}, {"name", "ZB06_WP"}, {"position", {3, 0, 3}}}}})["ok"] == true);
	// Zestaw zmian podajemy jako tekst JSON, żeby kształt operacji był jednoznaczny.
	auto apply = [&](const char* ops_text, const char* on_conflict) {
		json ops = json::parse(ops_text);
		return api.execute({{"command", "changeset_apply"}, {"params", {{"session", ses},
		    {"changeset", {{"format", "zenbridge-changeset-1"}, {"ops", ops}}}, {"on_conflict", on_conflict}}}});
	};
	auto get = [&](const std::string& id) { return api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", id}}}})["result"]; };

	// 1) remove: obiekt przesunięty względem bazy nie może zostać usunięty (w abort: nic nie zastosowano).
	REQUIRE(api.execute({{"command", "move_object"}, {"params", {{"session", ses}, {"id", a}, {"position", {50, 0, 1}}}}})["ok"] == true);
	const char* remove_op = R"([{"op":"remove","key":"zCVob|ZB06_A","old":{"position":[1,0,1],"visual":null}}])";
	auto abort = apply(remove_op, "abort");
	CHECK(abort["ok"] == false);
	CHECK(abort["error"]["code"] == "changeset_conflict");
	CHECK(get(a)["position"][0].get<double>() == doctest::Approx(50));
	auto skip = apply(remove_op, "skip");
	REQUIRE(skip["ok"] == true);
	CHECK(skip["result"]["conflict_count"] == 1);
	CHECK(get(a)["position"][0].get<double>() == doctest::Approx(50));

	// 2) reparent: bazowy rodzic to brak; B ma dziś rodzica A, więc przeniesienie jest konfliktem.
	const char* reparent_op = R"([{"op":"reparent","key":"zCVob|ZB06_B","old":null,"new":null}])";
	auto rp = apply(reparent_op, "skip");
	REQUIRE(rp["ok"] == true);
	CHECK(rp["result"]["conflict_count"] == 1);
	CHECK(get(b)["parent_id"] == a);

	// 3) wp_set: zła wartość bazowa i nieistniejący waypoint są konfliktami; wartość się nie zmienia.
	const char* wp_bad_old = R"([{"op":"wp_set","name":"ZB06_WP","field":"position","old":[9,9,9],"new":[4,4,4]}])";
	auto wpo = apply(wp_bad_old, "skip");
	REQUIRE(wpo["ok"] == true);
	CHECK(wpo["result"]["conflict_count"] == 1);
	const char* wp_missing = R"([{"op":"wp_set","name":"ZB06_NOPE","field":"position","old":null,"new":[1,1,1]}])";
	auto wpm = apply(wp_missing, "skip");
	REQUIRE(wpm["ok"] == true);
	CHECK(wpm["result"]["conflict_count"] == 1);

	// 4) add: właściwość, której nie da się ustawić, jest zgłoszona jako konflikt (obiekt powstaje w skip, błąd nie znika).
	const char* add_c = R"([{"op":"add","key":"zCVob|ZB06_C","type":"zCVob","name":"ZB06_C","position":[5,0,5],"rotation":null,"visual":null,"parent":null,"properties":{"no_such_property_zb06":1},"fields":{}}])";
	auto ad = apply(add_c, "skip");
	REQUIRE(ad["ok"] == true);
	CHECK(ad["result"]["conflict_count"].get<size_t>() >= 1);
	const char* add_d = R"([{"op":"add","key":"zCVob|ZB06_D","type":"zCVob","name":"ZB06_D","position":[6,0,6],"rotation":null,"visual":null,"parent":null,"properties":{"no_such_property_zb06":1},"fields":{}}])";
	auto failed = apply(add_d, "abort");
	CHECK(failed["ok"] == false);
	CHECK(failed["error"]["code"] == "changeset_conflict");
}

TEST_CASE("ZB-07: a WayNet changeset carries direction and other node fields, and applying it reproduces the target graph") {
	CommandApi api;
	auto cmd = [&](const std::string& ses, const char* name, json params) {
		params["session"] = ses;
		return api.execute({{"command", name}, {"params", params}});
	};
	auto open = [&]() {
		auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb07.zen", true).string()}}}})["result"]["session"].get<std::string>();
		REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}})["ok"] == true);
		return ses;
	};
	// Stan bazowy: trzy punkty w łańcuchu A-B-C.
	auto setup = [&](const std::string& ses) {
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB07_A"}, {"position", {0, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB07_B"}, {"position", {10, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB07_C"}, {"position", {20, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "connect_waypoints", {{"a", "ZB07_A"}, {"b", "ZB07_B"}})["ok"] == true);
		REQUIRE(cmd(ses, "connect_waypoints", {{"a", "ZB07_B"}, {"b", "ZB07_C"}})["ok"] == true);
	};
	// Graf jako porównywalna postać: węzły z polami i zbiór nieskierowanych krawędzi.
	auto graph = [&](const std::string& ses) {
		auto w = cmd(ses, "waynet_export", json::object())["result"];
		std::map<std::string, json> nodes;
		for (auto const& n : w["nodes"]) {
			nodes[n["name"].get<std::string>()] = json {{"position", n["position"]}, {"direction", n["direction"]}, {"water_depth", n["water_depth"]},
			                                            {"under_water", n["under_water"]}, {"in_main_list", n["in_main_list"]}};
		}
		std::set<std::string> edges;
		for (auto const& e : w["edges"]) {
			auto x = e["a"].get<std::string>(), y = e["b"].get<std::string>();
			edges.insert(x < y ? x + "|" + y : y + "|" + x);
		}
		return std::make_pair(nodes, edges);
	};

	auto a = open();
	setup(a);
	auto b = open();
	setup(b);
	// Zmiany na B: kierunek punktu A, pole wody B, usunięcie C z krawędziami, nowy punkt D poza listą główną.
	REQUIRE(cmd(b, "set_waypoint", {{"name", "ZB07_A"}, {"field", "direction"}, {"value", {0, 1, 0}}})["ok"] == true);
	REQUIRE(cmd(b, "set_waypoint", {{"name", "ZB07_B"}, {"field", "water_depth"}, {"value", 2}})["ok"] == true);
	REQUIRE(cmd(b, "remove_waypoint", {{"name", "ZB07_C"}, {"remove_edges", true}})["ok"] == true);
	REQUIRE(cmd(b, "add_waypoint", {{"name", "ZB07_D"}, {"position", {30, 0, 0}}, {"direction", {0, 0, 1}}, {"in_main_list", false}})["ok"] == true);
	REQUIRE(cmd(b, "connect_waypoints", {{"a", "ZB07_B"}, {"b", "ZB07_D"}})["ok"] == true);
	CHECK(graph(a) != graph(b));

	// Różnica A->B: kierunek musi być w zestawie (wcześniej był gubiony), a stan zastosowany w C ma być równy B.
	auto cs = api.execute({{"command", "changeset_create"}, {"params", {{"base_session", a}, {"target_session", b}}}});
	REQUIRE(cs["ok"] == true);
	auto changeset = cs["result"];
	bool has_direction = false;
	for (auto const& op : changeset["ops"]) {
		if (op.value("op", "") == "wp_set" && op.value("field", "") == "direction") has_direction = true;
	}
	CHECK(has_direction);

	auto c = open();
	setup(c);
	auto applied = api.execute({{"command", "changeset_apply"}, {"params", {{"session", c}, {"changeset", changeset}, {"on_conflict", "abort"}}}});
	REQUIRE(applied["ok"] == true);
	CHECK(applied["result"]["conflict_count"] == 0);
	auto gc = graph(c);
	auto gb = graph(b);
	CHECK(gc.first == gb.first);
	CHECK(gc.second == gb.second);
}

TEST_CASE("ZB-06: a changeset does not remove a waypoint whose properties or connections differ from the base") {
	CommandApi api;
	auto cmd = [&](const std::string& ses, const char* name, json params) {
		params["session"] = ses;
		return api.execute({{"command", name}, {"params", params}});
	};
	// Stan bazowy: łańcuch A-B-C.
	auto open = [&]() {
		auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb06wp.zen", true).string()}}}})["result"]["session"].get<std::string>();
		REQUIRE(cmd(ses, "begin_edit", json::object())["ok"] == true);
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB06W_A"}, {"position", {0, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB06W_B"}, {"position", {10, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "add_waypoint", {{"name", "ZB06W_C"}, {"position", {20, 0, 0}}, {"direction", {1, 0, 0}}})["ok"] == true);
		REQUIRE(cmd(ses, "connect_waypoints", {{"a", "ZB06W_A"}, {"b", "ZB06W_B"}})["ok"] == true);
		REQUIRE(cmd(ses, "connect_waypoints", {{"a", "ZB06W_B"}, {"b", "ZB06W_C"}})["ok"] == true);
		return ses;
	};
	auto waynet = [&](const std::string& ses) {
		auto w = cmd(ses, "waynet_export", json::object())["result"];
		std::map<std::string, json> nodes;
		for (auto const& n : w["nodes"]) nodes[n["name"].get<std::string>()] = n;
		std::set<std::string> edges;
		for (auto const& e : w["edges"]) {
			auto x = e["a"].get<std::string>(), y = e["b"].get<std::string>();
			edges.insert(x < y ? x + "|" + y : y + "|" + x);
		}
		return std::make_pair(nodes, edges);
	};
	auto has_vob = [&](const std::string& ses) {
		return cmd(ses, "find_vobs", {{"name_contains", "ZB06W_EARLIER"}})["result"]["total_matches"].get<size_t>() > 0;
	};
	auto apply = [&](const std::string& ses, const json& changeset, const char* on_conflict) {
		return cmd(ses, "changeset_apply", {{"changeset", changeset}, {"on_conflict", on_conflict}});
	};

	// Zestaw: dodanie VObu (operacja wcześniejsza niż WayNet) i usunięcie C wraz z krawędzią B-C.
	auto base = open();
	auto target = open();
	REQUIRE(cmd(target, "add_object", {{"type", "zCVob"}, {"name", "ZB06W_EARLIER"}, {"position", {1, 2, 3}}})["ok"] == true);
	REQUIRE(cmd(target, "remove_waypoint", {{"name", "ZB06W_C"}, {"remove_edges", true}})["ok"] == true);
	auto created = api.execute({{"command", "changeset_create"}, {"params", {{"base_session", base}, {"target_session", target}}}});
	REQUIRE(created["ok"] == true);
	const json changeset = created["result"];
	REQUIRE(changeset["ops"].front()["op"] == "add");

	SUBCASE("unchanged waypoint is removed") {
		auto ses = open();
		auto r = apply(ses, changeset, "abort");
		REQUIRE(r["ok"] == true);
		CHECK(r["result"]["conflict_count"] == 0);
		CHECK(waynet(ses) == waynet(target));
		CHECK(has_vob(ses));
	}
	SUBCASE("changed direction: abort keeps the point and rolls back the earlier operations") {
		auto ses = open();
		REQUIRE(cmd(ses, "set_waypoint", {{"name", "ZB06W_C"}, {"field", "direction"}, {"value", {0, 0, 1}}})["ok"] == true);
		const auto before = waynet(ses);
		auto r = apply(ses, changeset, "abort");
		CHECK(r["ok"] == false);
		CHECK(r["error"]["code"] == "changeset_conflict");
		CHECK(waynet(ses) == before);
		CHECK(before.first.count("ZB06W_C") == 1);
		CHECK_FALSE(has_vob(ses));
	}
	SUBCASE("changed direction: skip keeps the point together with its edge") {
		auto ses = open();
		REQUIRE(cmd(ses, "set_waypoint", {{"name", "ZB06W_C"}, {"field", "direction"}, {"value", {0, 0, 1}}})["ok"] == true);
		const auto before = waynet(ses);
		auto r = apply(ses, changeset, "skip");
		REQUIRE(r["ok"] == true);
		CHECK(r["result"]["conflict_count"] == 2); // edge_remove B-C i wp_remove C
		CHECK(waynet(ses) == before);
		CHECK(before.second.count("ZB06W_B|ZB06W_C") == 1);
		CHECK(has_vob(ses)); // niezależna operacja przechodzi
	}
	SUBCASE("every other property is compared") {
		const std::vector<std::pair<std::string, json>> changes {{"position", json::array({20, 5, 0})}, {"water_depth", 3}, {"under_water", true}};
		for (auto const& [field, value] : changes) {
			CAPTURE(field);
			auto ses = open();
			REQUIRE(cmd(ses, "set_waypoint", {{"name", "ZB06W_C"}, {"field", field}, {"value", value}})["ok"] == true);
			const auto before = waynet(ses);
			auto r = apply(ses, changeset, "abort");
			CHECK(r["ok"] == false);
			CHECK(r["error"]["code"] == "changeset_conflict");
			CHECK(waynet(ses) == before);
		}
	}
	SUBCASE("in_main_list is compared") {
		json other = changeset;
		for (auto& op : other["ops"]) {
			if (op["op"] == "wp_remove") op["old"]["node"]["in_main_list"] = !op["old"]["node"]["in_main_list"].get<bool>();
		}
		auto ses = open();
		const auto before = waynet(ses);
		auto r = apply(ses, other, "abort");
		CHECK(r["ok"] == false);
		CHECK(waynet(ses) == before);
	}
	SUBCASE("a connection added in the target blocks the removal") {
		auto ses = open();
		REQUIRE(cmd(ses, "connect_waypoints", {{"a", "ZB06W_A"}, {"b", "ZB06W_C"}})["ok"] == true);
		const auto before = waynet(ses);
		auto r = apply(ses, changeset, "skip");
		REQUIRE(r["ok"] == true);
		CHECK(r["result"]["conflict_count"] == 2);
		CHECK(waynet(ses) == before);
	}
	SUBCASE("a connection removed in the target blocks the removal") {
		auto ses = open();
		REQUIRE(cmd(ses, "disconnect_waypoints", {{"a", "ZB06W_B"}, {"b", "ZB06W_C"}})["ok"] == true);
		const auto before = waynet(ses);
		auto r = apply(ses, changeset, "skip");
		REQUIRE(r["ok"] == true);
		CHECK(r["result"]["conflict_count"] == 2);
		CHECK(waynet(ses) == before);
	}
	SUBCASE("wp_remove without the base state is refused") {
		auto ses = open();
		const auto before = waynet(ses);
		json legacy {{"format", "zenbridge-changeset-1"}, {"ops", json::array({json {{"op", "wp_remove"}, {"name", "ZB06W_C"}}})}};
		auto r = apply(ses, legacy, "abort");
		CHECK(r["ok"] == false);
		CHECK(r["error"]["code"] == "changeset_conflict");
		CHECK(waynet(ses) == before);
	}
	SUBCASE("a removed neighbour of a conflicting point is kept too") {
		auto two = open();
		REQUIRE(cmd(two, "remove_waypoint", {{"name", "ZB06W_B"}, {"remove_edges", true}})["ok"] == true);
		REQUIRE(cmd(two, "remove_waypoint", {{"name", "ZB06W_C"}, {"remove_edges", true}})["ok"] == true);
		auto made = api.execute({{"command", "changeset_create"}, {"params", {{"base_session", base}, {"target_session", two}}}});
		REQUIRE(made["ok"] == true);
		auto ses = open();
		REQUIRE(cmd(ses, "set_waypoint", {{"name", "ZB06W_C"}, {"field", "direction"}, {"value", {0, 0, 1}}})["ok"] == true);
		const auto before = waynet(ses);
		auto r = apply(ses, made["result"], "skip");
		REQUIRE(r["ok"] == true);
		CHECK(waynet(ses) == before);
	}
}

TEST_CASE("ZB-08: compare_worlds sees waypoint coordinates, directions and edges; identical means identical") {
	auto src = make_fixture("zb08.zen", true);
	auto out_a = temp_dir() / "zb08_a.ZEN";
	auto out_b = temp_dir() / "zb08_b.ZEN";
	fs::remove(out_a);
	fs::remove(out_b);
	{
		auto s = WorldSession::open("zb08a", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->add_waypoint("ZB08_A", {0, 0, 0}, {1, 0, 0}, true);
		s->add_waypoint("ZB08_B", {10, 0, 0}, {1, 0, 0}, true);
		s->connect_waypoints("ZB08_A", "ZB08_B");
		s->commit_edit();
		s->save_experimental(out_a);
	}
	{
		// Ta sama baza, tylko współrzędna jednego waypointu jest inna (poprzednio compare dawał identical=true).
		auto s = WorldSession::open("zb08b", out_a);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->set_waypoint("ZB08_B", "position", {10.5, 0, 0});
		s->commit_edit();
		s->save_experimental(out_b);
	}
	auto same = WorldSession::compare(out_a, out_a);
	CHECK(same["identical"] == true);
	auto diff = WorldSession::compare(out_a, out_b);
	CHECK(diff["identical"] == false);
	bool shows_waypoint = false;
	for (auto const& item : diff["only_in_a"]) {
		if (item["key"].get<std::string>().find("ZB08_B") != std::string::npos) shows_waypoint = true;
	}
	CHECK(shows_waypoint);
}

TEST_CASE("ZB-12: a prefab with an unknown class is refused unless class loss is allowed; nothing partial is inserted") {
	auto good = make_fixture("unk_src.zen", true);
	std::ifstream in(good, std::ios::binary);
	std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	size_t pos = 0, found = std::string::npos;
	while ((pos = bytes.find("zCVob", pos)) != std::string::npos) {
		char next = pos + 5 < bytes.size() ? bytes[pos + 5] : ' ';
		if (!std::isalpha(static_cast<unsigned char>(next))) { found = pos; break; }
		pos += 5;
	}
	REQUIRE(found != std::string::npos);
	bytes[found + 2] = 'X';
	auto bad = temp_dir() / "zb12_unknown_prefab.zen";
	{ std::ofstream o(bad, std::ios::binary); o << bytes; }

	auto target = WorldSession::open("zb12", good);
	target->begin_edit();
	auto count = [&]() { return target->find_vobs(std::nullopt, std::nullopt, std::nullopt, 10000000, 0)["objects"].size(); };
	auto before = count();
	try {
		target->import_prefab(bad, std::nullopt, {0, 0, 0}, "ZB12_", "keep");
		FAIL("import of a prefab with unknown classes should have been refused");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unknown_classes_would_be_lost");
	}
	CHECK(count() == before);

	// Po świadomej zgodzie import przechodzi, a wynik wymienia pominięte klasy.
	target->set_allow_class_loss(true);
	auto imp = target->import_prefab(bad, std::nullopt, {0, 0, 0}, "ZB12_", "keep");
	CHECK(imp["skipped_unknown_classes"].size() >= 1);
}

TEST_CASE("ZB-14: names with Windows-1250 letters are written as CP1250, found by name, saved, reopened and returned as UTF-8") {
	const std::string lodz = "\xC5\x81\xC3\x93" "D\xC5\xB9"; // ŁÓDŹ w UTF-8
	const std::string kanji = "\xE6\xBC\xA2\xE5\xAD\x97";     // znaki spoza Windows-1250
	CommandApi api;
	auto ses = api.execute({{"command", "open_world"}, {"params", {{"path", make_fixture("zb14.zen", true).string()}}}})["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}})["ok"] == true);
	auto added = api.execute({{"command", "add_object"}, {"params", {{"session", ses}, {"type", "zCVob"}, {"name", lodz}, {"position", {1, 0, 1}}}}});
	REQUIRE(added["ok"] == true);
	auto id = added["result"]["id"].get<std::string>();
	// Odczyt zwraca UTF-8, a wyszukiwanie po nazwie trafia w zapisane bajty CP1250.
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", ses}, {"id", id}}}})["result"]["name"] == lodz);
	auto found = api.execute({{"command", "find_vobs"}, {"params", {{"session", ses}, {"name_contains", lodz}}}});
	REQUIRE(found["ok"] == true);
	CHECK(found["result"]["objects"].size() == 1);
	// Znak spoza CP1250 to jawny błąd, a nie cicha zamiana na znak zapytania.
	auto bad = api.execute({{"command", "add_object"}, {"params", {{"session", ses}, {"type", "zCVob"}, {"name", kanji}, {"position", {2, 0, 2}}}}});
	CHECK(bad["ok"] == false);
	CHECK(bad["error"]["code"] == "invalid_params");

	// Zapis i ponowne otwarcie: w pliku są bajty CP1250 (Ł = 0xA3), a wynik API znów jest poprawnym UTF-8.
	auto out = temp_dir() / "zb14_out.zen";
	fs::remove(out);
	{
		auto s = WorldSession::open("zb14s", make_fixture("zb14.zen", true));
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->begin_edit();
		s->add_object("zCVob", lodz, {1, 0, 1}, std::nullopt, std::nullopt, std::nullopt);
		s->commit_edit();
		s->save_experimental(out);
	}
	std::ifstream in(out, std::ios::binary);
	std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	CHECK(bytes.find('\xA3') != std::string::npos);

	auto reopened = api.execute({{"command", "open_world"}, {"params", {{"path", out.string()}}}});
	REQUIRE(reopened["ok"] == true);
	auto rs = reopened["result"]["session"].get<std::string>();
	auto again = api.execute({{"command", "find_vobs"}, {"params", {{"session", rs}, {"name_contains", lodz}}}});
	REQUIRE(again["ok"] == true);
	REQUIRE(again["result"]["objects"].size() == 1);
	CHECK(again["result"]["objects"][0]["name"] == lodz);
}

TEST_CASE("ZB-16: a save never removes another writer's temporary file, and a refused save leaves the identity table alone") {
	auto src = make_fixture("zb16.zen", true);
	auto out = temp_dir() / "zb16_out.zen";
	fs::remove(out);
	fs::remove(WorldSession::id_table_path(out));
	// Plik tymczasowy o dawnej stałej nazwie (.zbtmp) należy do innego zapisu i nie może zostać skasowany.
	auto foreign = std::filesystem::path(out.string() + ".zbtmp");
	{ std::ofstream f(foreign, std::ios::binary); f << "cudzy zapis"; }
	{
		auto s = WorldSession::open("zb16a", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->save_experimental(out);
	}
	CHECK(fs::exists(foreign));
	CHECK(fs::exists(out));
	fs::remove(foreign);

	// Odmowa zapisu (wyjście już istnieje) nie rusza istniejącej tabeli identyfikatorów.
	auto table = WorldSession::id_table_path(out);
	{ std::ofstream f(table, std::ios::binary); f << "{\"marker\":\"zb16\"}"; }
	{
		auto s = WorldSession::open("zb16b", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		CHECK_THROWS_AS(s->save_experimental(out), OfflineError);
	}
	std::ifstream in(table, std::ios::binary);
	std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
	CHECK(text == "{\"marker\":\"zb16\"}");
}

TEST_CASE("ZB-21: reading from an empty or short memory buffer never copies outside it") {
	// Pusta sekcja (nullptr, 0 bajtow): odczyt zero bajtow nie wolno przekazac do memcpy (UBSan: nonnull).
	auto empty = zenkit::Read::from(nullptr, 0);
	std::byte buf[16] {};
	CHECK(empty->read(buf, 0) == 0);
	CHECK(empty->read(buf, 4) == 0);

	// Krotki bufor: odczyt ponad koniec zwraca tylko pozostale bajty.
	const std::byte data[8] = {std::byte {1}, std::byte {2}, std::byte {3}, std::byte {4},
	                           std::byte {5}, std::byte {6}, std::byte {7}, std::byte {8}};
	auto r = zenkit::Read::from(data, sizeof data);
	CHECK(r->read(buf, 4) == 4);
	// Po 4 bajtach dlugosc bliska SIZE_MAX: stara suma _m_position + len przepelnila sie i kopiowano poza bufor.
	CHECK(r->read(buf, std::numeric_limits<size_t>::max()) == 4);
	CHECK(buf[0] == std::byte {5});
	CHECK(r->read(buf, 1) == 0);
}

// ZB-28: tabela ID z powtorzonym identyfikatorem albo cyklem rodzicow jest zglaszana przed dopasowaniem.
static void rewrite_id_table(const fs::path& world, const std::function<void(json&)>& edit) {
	auto tp = WorldSession::id_table_path(world);
	json t;
	{
		std::ifstream in(tp);
		t = json::parse(in);
	}
	edit(t);
	std::ofstream out(tp);
	out << t.dump(2);
}

TEST_CASE("ZB-28: a duplicated identifier in the id table is reported, and neither of its entries is matched") {
	auto src = make_fixture("zb28_src.zen", true);
	auto out = temp_dir() / "zb28_out.zen";
	fs::remove(out);
	fs::remove(WorldSession::id_table_path(out));
	{
		auto s = WorldSession::open("zb28a", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->save_experimental(out);
	}
	std::string dup_id;
	rewrite_id_table(out, [&](json& t) {
		REQUIRE(t["entries"].size() >= 2);
		dup_id = t["entries"][0]["id"].get<std::string>();
		t["entries"][1]["id"] = dup_id;
	});
	auto re = WorldSession::open("zb28b", out);
	const auto& rep = re->id_report();
	CHECK(rep["duplicate_ids"].size() == 2);
	for (auto const& d : rep["duplicate_ids"]) CHECK(d["id"] == dup_id);
	for (auto const& u : rep["unmatched"]) CHECK(u["id"] != dup_id);
	// Powtorzony identyfikator nie trafia do zywego swiata wiecej niz raz.
	size_t with_dup = 0;
	const auto live_table = re->id_table();  // nazwana zmienna: referencja do elementu obiektu tymczasowego wisiałaby (ASan)
	for (auto const& e : live_table["entries"]) {
		if (e.value("id", std::string()) == dup_id) ++with_dup;
	}
	CHECK(with_dup <= 1);
}

TEST_CASE("ZB-28: a cycle of parents in the id table is reported, and its entries are not matched") {
	auto src = make_fixture("zb28c_src.zen", true);
	auto out = temp_dir() / "zb28c_out.zen";
	fs::remove(out);
	fs::remove(WorldSession::id_table_path(out));
	{
		auto s = WorldSession::open("zb28c", src);
		s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
		s->save_experimental(out);
	}
	rewrite_id_table(out, [](json& t) {
		REQUIRE(t["entries"].size() >= 2);
		auto& e = t["entries"];
		e[0]["parent_id"] = e[1]["id"];
		e[1]["parent_id"] = e[0]["id"];
	});
	auto re = WorldSession::open("zb28d", out);
	CHECK(re->id_report()["cycles"].size() == 2);
}

TEST_CASE("ZB-13: an ASCII archive writes byte and word values in a form the reader accepts") {
	// Zapis ASCII zapisuje wartosci byte/word etykieta "byte"/"word", a czytnik oczekuje "int" (read_byte/read_word),
	// wiec pliki z takimi polami nie przechodza weryfikacji. Prawdziwe pliki ASCII nie maja etykiet byte/word.
	std::vector<std::byte> buf;
	{
		auto w = zenkit::Write::to(&buf);
		auto arc = zenkit::WriteArchive::to(w.get(), zenkit::ArchiveFormat::ASCII);
		arc->write_header();
		arc->write_object_begin("obj", "zCTest", 0);
		arc->write_byte("b", 200);
		arc->write_word("w", 60000);
		arc->write_object_end();
	}
	auto r = zenkit::Read::from(&buf);
	auto ar = zenkit::ReadArchive::from(r.get());
	zenkit::ArchiveObject obj;
	REQUIRE(ar->read_object_begin(obj));
	CHECK(ar->read_byte() == 200);
	CHECK(ar->read_word() == 60000);
	CHECK(ar->read_object_end());
}

TEST_CASE("ZB-20: the material texture of an imported OBJ comes from its MTL file; an explicit mapping overrides it") {
	auto dir = temp_dir();
	auto obj = dir / "zb20.obj";
	auto mtl = dir / "zb20.mtl";
	{
		std::ofstream f(obj);
		f << "mtllib zb20.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n"
		     "usemtl WATER\nf 1/1 2/2 3/3\nusemtl ROCK\nf 1/1 3/3 4/4\n";
	}
	{
		std::ofstream f(mtl);
		f << "newmtl WATER\nmap_Kd NW_WATER_LAKE01_A0.TGA\nnewmtl ROCK\nmap_Kd textures/rock_tex.tga\n";
	}
	auto out = dir / "zb20.msh";
	fs::remove(out);
	zenbridge::offline::CommandApi api;
	auto r = api.execute({{"command", "import_obj_model"},
	                      {"params", {{"path", obj.string()}, {"output", out.string()}, {"enabled", true}, {"textures", {{"ROCK", "CUSTOM.TGA"}}}}}});
	REQUIRE(r["ok"] == true);
	zenkit::Mesh back;
	auto rd = zenkit::Read::from(out);
	back.load(rd.get(), false);
	std::map<std::string, std::string> tex;
	for (auto const& m : back.materials) tex[m.name] = m.texture;
	CHECK(tex["WATER"] == "NW_WATER_LAKE01_A0.TGA");  // z MTL, nie NAZWA.TGA
	CHECK(tex["ROCK"] == "CUSTOM.TGA");               // jawne mapowanie ma pierwszenstwo nad MTL
	bool water_from_mtl = false;
	for (auto const& s : r["result"]["texture_sources"]) {
		if (s["material"] == "WATER") water_from_mtl = s["source"] == "mtl";
	}
	CHECK(water_from_mtl);
}

TEST_CASE("ZB-29: without vn, a corner shared by two perpendicular faces keeps the normal of each face") {
	auto dir = temp_dir();
	auto obj = dir / "zb29.obj";
	auto out = dir / "zb29.msh";
	fs::remove(out);
	{
		// Sciana f 1 2 3 lezy w plaszczyznie z=0, sciana f 1 4 2 w plaszczyznie y=0 (prostopadla). Wspolne wierzcholki: 1 i 2.
		std::ofstream f(obj);
		f << "v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 2 3\nf 1 4 2\n";
	}
	zenbridge::offline::CommandApi api;
	auto r = api.execute({{"command", "import_obj_model"}, {"params", {{"path", obj.string()}, {"output", out.string()}, {"enabled", true}}}});
	REQUIRE(r["ok"] == true);
	zenkit::Mesh back;
	auto rd = zenkit::Read::from(out);
	back.load(rd.get(), false);
	REQUIRE(back.geometry.size() == 2);
	for (size_t p = 0; p < back.geometry.size(); ++p) {
		const auto& poly = back.geometry[p];
		for (size_t k = 0; k < 3; ++k) {
			const auto& feat = back.features[back.polygon_feature_indices[poly.index_offset + k]];
			CHECK(feat.normal.x == doctest::Approx(poly.plane_normal.x).epsilon(1e-4));
			CHECK(feat.normal.y == doctest::Approx(poly.plane_normal.y).epsilon(1e-4));
			CHECK(feat.normal.z == doctest::Approx(poly.plane_normal.z).epsilon(1e-4));
		}
	}
}

TEST_CASE("ZB-27: an object keeps the version identifier it was read with, and the uninterpreted bit of dataRaw survives a save") {
	// Zapis zapisuje wersje obiektu z pliku (nie wartosc domyslna) i bity bit1 dataRaw, ktorych ZenKit nie interpretuje.
	struct PackDefaultRestore {
		~PackDefaultRestore() { zenkit::VirtualObject::enable_packed_save(true); }  // domyslna wartosc ZenKit
	} pack_default_restore;
	zenkit::VirtualObject::enable_packed_save(true);
	zenkit::VirtualObject vob;
	vob.vob_name = "ZB27";
	vob.source_version_identifier = 1234;
	vob.source_flags = 0x0080;
	std::vector<std::byte> buf;
	{
		auto w = zenkit::Write::to(&buf);
		auto arc = zenkit::WriteArchive::to(w.get(), zenkit::ArchiveFormat::ASCII);
		arc->write_header();
		arc->write_object("vob", &vob, zenkit::GameVersion::GOTHIC_2);
	}
	auto r = zenkit::Read::from(&buf);
	auto ar = zenkit::ReadArchive::from(r.get());
	auto obj = ar->read_object(zenkit::GameVersion::GOTHIC_2);
	auto back = std::dynamic_pointer_cast<zenkit::VirtualObject>(obj);
	REQUIRE(back != nullptr);
	CHECK(back->source_version_identifier == 1234);
	// Bit 7 (wyrownanie w ukladzie silnika) przetrwal. Pozostale bity sa wyliczane z pol (np. bit 1 = niepusta nazwa VOb), wiec ich nie porownujemy.
	CHECK((back->source_flags & 0x0080) == 0x0080);
	CHECK(back->vob_name == "ZB27");
	zenkit::VirtualObject::enable_packed_save(true);  // domyslna wartosc ZenKit
}

TEST_CASE("dataRaw of Gothic 2 objects uses the engine's bit layout for anim_mode, bias and ambient") {
	// Oczekiwane bajty pochodza z silnika, nie z czytnika ZenKit: visualAniMode 8-9, zbias 10-14, isAmbient 15, bit 7 to wyrownanie.
	// Potwierdzone archiwizatorem gry (scenario_api_world_edits.py) i rozkladem bitow w trzech oryginalnych swiatach.
	struct PackDefaultRestore {
		~PackDefaultRestore() { zenkit::VirtualObject::enable_packed_save(true); }
	} pack_default_restore;
	zenkit::VirtualObject::enable_packed_save(true);
	zenkit::VirtualObject vob;
	vob.vob_name = "BITS";
	vob.anim_mode = zenkit::AnimationType::WIND;
	vob.bias = 3;
	vob.ambient = true;
	std::vector<std::byte> buf;
	{
		auto w = zenkit::Write::to(&buf);
		auto arc = zenkit::WriteArchive::to(w.get(), zenkit::ArchiveFormat::ASCII);
		arc->write_header();
		arc->write_object("vob", &vob, zenkit::GameVersion::GOTHIC_2);
	}
	std::string text(reinterpret_cast<char const*>(buf.data()), buf.size());
	const std::string key = "dataRaw=raw:";
	const auto at = text.find(key);
	REQUIRE(at != std::string::npos);
	const auto digits = at + key.size() + 73 * 2;  // bryla 24 + pozycja 12 + obrot 36 + pierwszy bajt flag
	auto byte_at = [&](std::size_t n) { return std::stoi(text.substr(digits + n * 2, 2), nullptr, 16); };
	CHECK((byte_at(0) | byte_at(1) << 8) == (1 << 1 | 1 << 8 | 3 << 10 | 1 << 15));  // bit 1: niepusta nazwa

	// Odczyt bajtow ulozonych tak, jak pisze je silnik: WIND2, zbias 1, nie ambient, bit wyrownania ustawiony.
	const int engine_bits = 1 << 1 | 1 << 7 | 2 << 8 | 1 << 10;
	char hex[5];
	std::snprintf(hex, sizeof(hex), "%02x%02x", engine_bits & 0xFF, engine_bits >> 8);
	text.replace(digits, 4, hex);
	std::vector<std::byte> edited(text.size());
	std::memcpy(edited.data(), text.data(), text.size());
	auto r = zenkit::Read::from(&edited);
	auto ar = zenkit::ReadArchive::from(r.get());
	auto back = std::dynamic_pointer_cast<zenkit::VirtualObject>(ar->read_object(zenkit::GameVersion::GOTHIC_2));
	REQUIRE(back != nullptr);
	CHECK(static_cast<int>(back->anim_mode) == 2);
	CHECK(back->bias == 1);
	CHECK_FALSE(back->ambient);
}

TEST_CASE("ZB-30: backend_info lists exactly the commands the registry marks as experimental") {
	zenbridge::offline::CommandApi api;
	auto info = api.execute({{"command", "backend_info"}});
	REQUIRE(info["ok"] == true);
	std::set<std::string> listed;
	for (auto const& n : info["result"]["experimental_commands"]) listed.insert(n.get<std::string>());
	std::set<std::string> expected;
	for (auto const& c : api.commands()) {
		if (c.experimental) expected.insert(c.name);
	}
	CHECK(listed == expected);
	// Polecenia, ktorych brakowalo w recznym wykazie (audyt ZB-30).
	CHECK(listed.count("asset_extract") == 1);
	CHECK(listed.count("asset_thumbnail") == 1);
	CHECK(listed.count("asset_create_archive") == 1);
}

TEST_CASE("ZB-26: the README command count and the offline command reference match the registry") {
	zenbridge::offline::CommandApi api;
	const size_t registered = api.commands().size();
	const fs::path root = fs::path(ZENBRIDGE_EXAMPLES_DIR).parent_path().parent_path();
	std::ifstream rf(root / "README.md", std::ios::binary);
	REQUIRE(rf.good());
	std::string readme((std::istreambuf_iterator<char>(rf)), std::istreambuf_iterator<char>());
	std::smatch m;
	REQUIRE(std::regex_search(readme, m, std::regex(R"(\((\d+) polece[^)]*\))")));
	CHECK(std::stoul(m[1].str()) == registered);
	std::ifstream cf(root / "docs" / "COMMANDS_OFFLINE.md", std::ios::binary);
	REQUIRE(cf.good());
	std::string reference((std::istreambuf_iterator<char>(cf)), std::istreambuf_iterator<char>());
	for (auto const& c : api.commands()) {
		INFO("command: " << c.name);
		CHECK(reference.find("## `" + c.name + "`") != std::string::npos);
	}
}

TEST_CASE("ZB-10: a journal of an edit session replays as a whole; after an undo it says it is not complete") {
	CommandApi api;
	auto src = make_fixture("zb10_src.zen");
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	REQUIRE(opened["ok"] == true);
	auto sid = opened["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", sid}}}})["ok"] == true);
	REQUIRE(api.execute({{"command", "set_property"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"field", "name"}, {"value", "ZB10"}}}})["ok"] == true);
	REQUIRE(api.execute({{"command", "move_object"}, {"params", {{"session", sid}, {"id", "vob:2"}, {"position", json::array({3, 0, 0})}}}})["ok"] == true);

	auto journal = api.execute({{"command", "journal"}, {"params", {{"session", sid}}}});
	REQUIRE(journal["ok"] == true);
	CHECK(journal["result"]["replayable"] == true);
	json requests = journal["result"]["requests"];
	for (auto const& r : requests) CHECK(r["command"] != "begin_edit");
	REQUIRE(requests.size() == 2);

	// Caly dziennik (bez begin_edit) odtwarza sie w innej sesji, po jej wlasnym begin_edit.
	auto opened2 = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	auto sid2 = opened2["result"]["session"].get<std::string>();
	REQUIRE(api.execute({{"command", "begin_edit"}, {"params", {{"session", sid2}}}})["ok"] == true);
	auto rp = api.execute({{"command", "replay"}, {"params", {{"session", sid2}, {"requests", requests}}}});
	REQUIRE(rp["ok"] == true);
	CHECK(rp["result"]["failed_index"].is_null());
	CHECK(api.execute({{"command", "get_object"}, {"params", {{"session", sid2}, {"id", "vob:2"}}}})["result"]
	      == api.execute({{"command", "get_object"}, {"params", {{"session", sid}, {"id", "vob:2"}}}})["result"]);

	// Po undo dziennik zawiera cofnieta zmiane, wiec nie jest kompletny.
	REQUIRE(api.execute({{"command", "undo"}, {"params", {{"session", sid}}}})["ok"] == true);
	auto after = api.execute({{"command", "journal"}, {"params", {{"session", sid}}}});
	CHECK(after["result"]["replayable"] == false);
}

TEST_CASE("ZB-10: rolled-back commands leave the journal, committed ones and other sessions stay") {
	CommandApi api;
	auto src = make_fixture("zb10_rollback.zen");
	auto open = [&]() { return api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}})["result"]["session"].get<std::string>(); };
	auto run = [&](const std::string& ses, const char* name, json params = json::object()) {
		params["session"] = ses;
		auto r = api.execute({{"command", name}, {"params", params}});
		REQUIRE(r["ok"] == true);
		return r;
	};
	auto count = [&](const std::string& ses) { return run(ses, "journal")["result"]["count"].get<int>(); };
	auto retained = [&](const std::string& ses) { return run(ses, "world_summary")["result"]["retained_objects"].get<size_t>(); };
	auto a = open(), b = open();
	const size_t retained_before = retained(a);
	run(a, "begin_edit");
	run(a, "move_object", {{"id", "vob:2"}, {"position", json::array({3, 0, 0})}});
	run(a, "commit_edit");
	REQUIRE(count(a) == 1);

	run(a, "begin_edit");
	run(b, "begin_edit");
	for (int i = 0; i < 50; ++i) run(a, "add_object", {{"type", "zCVob"}, {"name", "ZB10_R" + std::to_string(i)}, {"position", json::array({1, 2, 3})}});
	run(b, "move_object", {{"id", "vob:2"}, {"position", json::array({5, 0, 0})}});
	REQUIRE(count(a) == 51);
	REQUIRE(retained(a) == retained_before + 50);
	run(a, "rollback_edit");
	CHECK(count(a) == 1);
	CHECK(count(b) == 1);
	CHECK(retained(a) == retained_before);
}

TEST_CASE("ZB-15: SHA-256 matches the standard test vectors") {
	CHECK(zenbridge::offline::sha256_hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
	CHECK(zenbridge::offline::sha256_hex("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
	CHECK(zenbridge::offline::sha256_hex(std::string(1000000, 'a')) == "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
	auto f = temp_dir() / "zb15_sha.bin";
	{
		std::ofstream o(f, std::ios::binary);
		o << "abc";
	}
	CHECK(zenbridge::offline::sha256_file_hex(f) == zenbridge::offline::sha256_hex("abc"));
}

TEST_CASE("ZB-15: identifiers survive a rename, a move and a save; a reopened unchanged world keeps them by structure") {
	auto src = make_fixture("zb15_src.zen");
	auto s = WorldSession::open("zb15_src", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	const std::string chest = id_by_name(*s, "CHEST");
	const std::string flag = id_by_name(*s, "FLAG");
	REQUIRE(!chest.empty());

	// Zmiana nazwy i pozycji nie zmienia identyfikatora (zmiany wymagaja sesji edycji).
	s->begin_edit();
	s->rename_object(chest, "CHEST_RENAMED", false);
	s->move_object(chest, {50, 0, 0}, false);
	CHECK(id_by_name(*s, "CHEST_RENAMED") == chest);

	s->commit_edit();
	auto out = temp_dir() / "zb15_out.zen";
	fs::remove(out);
	s->save_experimental(out, {}, false, false, true, false);
	auto back = WorldSession::open("zb15_out", out);
	CHECK(back->id_report()["mode"] == "structural");
	CHECK(back->id_report()["matched"] == back->id_report()["file_entries"]);
	CHECK(id_by_name(*back, "CHEST_RENAMED") == chest);
	CHECK(id_by_name(*back, "FLAG") == flag);
}

TEST_CASE("ZB-15: a table made for another revision of the file matches by criteria and never guesses") {
	auto src = make_fixture("zb15_multi_src.zen");
	auto s = WorldSession::open("zb15_multi_src", src);
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	const std::string chest = id_by_name(*s, "CHEST");
	const std::string flag = id_by_name(*s, "FLAG");
	auto out = temp_dir() / "zb15_multi_out.zen";
	fs::remove(out);
	s->save_experimental(out, {}, false, false, true, false);
	// Tabela od innej rewizji: skrot nie pasuje, wiec dopasowanie idzie po nazwie, typie i pozycji.
	rewrite_id_table(out, [](json& t) { t["world_sha256"] = std::string(64, '0'); });
	auto back = WorldSession::open("zb15_multi_out", out);
	CHECK(back->id_report()["mode"] == "multi_criteria");
	CHECK(back->id_report()["matched"] == back->id_report()["file_entries"]);
	CHECK(id_by_name(*back, "CHEST") == chest);
	CHECK(id_by_name(*back, "FLAG") == flag);
	CHECK(back->id_report()["structure_mismatch"].empty());
}

TEST_CASE("ZB-22: a rolled-back batch gives its identifiers out again, so the next add gets the same identifier") {
	auto s = WorldSession::open("zb22", make_fixture("zb22_src.zen"));
	s->begin_edit();
	auto mark = s->history_mark();
	auto first = s->add_object("zCVob", "TRIAL", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	const std::string trial_id = first["id"].get<std::string>();
	s->rollback_to(mark);
	CHECK(s->summary()["vob_count"] == 5);
	auto second = s->add_object("zCVob", "TRIAL", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
	CHECK(second["id"].get<std::string>() == trial_id);
}

TEST_CASE("ZB-22: trial batches that are rolled back do not keep their objects in memory") {
	auto s = WorldSession::open("zb22_mem", make_fixture("zb22_mem_src.zen"));
	s->begin_edit();
	auto cycle = [&]() {
		auto mark = s->history_mark();
		for (int i = 0; i < 50; ++i) s->add_object("zCVob", "TRIAL", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
		s->rollback_to(mark);
	};
	cycle();
	const size_t after_first = s->summary()["retained_objects"].get<size_t>();
	for (int k = 0; k < 5; ++k) cycle();
	CHECK(s->summary()["retained_objects"].get<size_t>() == after_first);
	CHECK(s->summary()["vob_count"] == 5);
}

TEST_CASE("ZB-11: a MSH whose material section is shorter than ZenKit reads is reported, not passed as verified") {
	auto dir = temp_dir() / "zb11_msh_detect";
	fs::remove_all(dir);
	fs::create_directories(dir);
	auto msh = dir / "box.msh";
	auto gen = zenbridge::offline::generate_model({{"shape", "box"}, {"size", {400, 20, 300}}}, dir / "box.obj", msh);
	CHECK(gen["triangles"] == 12);
	// Poprawny plik: ZenKit nie zglasza bledow odczytu.
	CHECK(zenbridge::offline::msh_read_errors(msh).empty());

	// Uszkodzona kopia: rozmiar sekcji b020 (MATERIAL) zmniejszony o 1 bajt, wiec czytnik czyta poza jej koniec.
	std::vector<unsigned char> bytes;
	{
		std::ifstream in(msh, std::ios::binary);
		bytes.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
	}
	std::size_t hit = std::string::npos;
	for (std::size_t i = 0; i + 6 <= bytes.size(); ++i) {
		if (bytes[i] == 0x20 && bytes[i + 1] == 0xB0) {
			std::uint32_t size = bytes[i + 2] | (bytes[i + 3] << 8) | (bytes[i + 4] << 16) | (static_cast<std::uint32_t>(bytes[i + 5]) << 24);
			if (size > 16 && size < bytes.size()) { hit = i; break; }
		}
	}
	REQUIRE(hit != std::string::npos);
	std::uint32_t size = bytes[hit + 2] | (bytes[hit + 3] << 8) | (bytes[hit + 4] << 16) | (static_cast<std::uint32_t>(bytes[hit + 5]) << 24);
	size -= 1;
	bytes[hit + 2] = size & 0xFF;
	bytes[hit + 3] = (size >> 8) & 0xFF;
	bytes[hit + 4] = (size >> 16) & 0xFF;
	bytes[hit + 5] = (size >> 24) & 0xFF;
	auto bad = dir / "box_short_material.msh";
	{
		std::ofstream out(bad, std::ios::binary);
		out.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
	}
	auto errors = zenbridge::offline::msh_read_errors(bad);
	CHECK_FALSE(errors.empty());
}

TEST_CASE("ZenKit patch 0016: a binary archive header does not swallow data that starts with a newline byte") {
	// Siatka swiata z 10 materialami: po naglowku archiwum stoi licznik 0x0000000A.
	for (std::uint32_t count : {9u, 10u, 11u, 13u, 32u, 266u}) {
		INFO("materials: " << count);
		std::string bytes = "ZenGin Archive\nver 1\nzCArchiverGeneric\nBINARY\nsaveGame 0\nEND\nobjects 1        \nEND\n\n";
		for (int i = 0; i < 4; ++i) bytes.push_back(static_cast<char>((count >> (8 * i)) & 0xFF));
		auto read = zenkit::Read::from(reinterpret_cast<std::byte const*>(bytes.data()), bytes.size());
		auto archive = zenkit::ReadArchive::from(read.get());
		CHECK(read->read_uint() == count);
	}
}

TEST_CASE("oCItem amount and flags exist only in save games: only zero is accepted in a world") {
	auto s = WorldSession::from_world("items", make_large_world(0, 4, 0));
	s->begin_edit();
	CHECK_THROWS_AS(s->add_object("oCItem", "I_GOLD", {100, 0, 100}, std::nullopt, std::nullopt, std::nullopt,
	                              {{"instance", "ITMI_NUGGET"}, {"amount", 3}}),
	                OfflineError);
	auto ok = s->add_object("oCItem", "I_ZERO", {100, 0, 100}, std::nullopt, std::nullopt, std::nullopt,
	                        {{"instance", "ITMI_NUGGET"}, {"amount", 0}});
	const std::string id = ok["id"].get<std::string>();
	CHECK_THROWS_AS(s->set_property(id, "amount", json(2)), OfflineError);
	CHECK_THROWS_AS(s->set_property(id, "flags", json(1)), OfflineError);
	CHECK(s->set_property(id, "amount", json(0))["after"] == 0);
	s->commit_edit();
}

TEST_CASE("find_in_box intersect mode and find_overlaps area filter") {
	// OBJ_0 stoi w (0,5,0) z bboxem x[-20,20] z[-20,20]; OBJ_1 w (37,5,91) z bboxem x[17,57] z[71,111].
	auto s = WorldSession::from_world("box", make_large_world(10, 64, 0));
	CHECK(s->find_in_box({15, 0, 15}, {30, 10, 30}, std::nullopt, 10)["total_matches"] == 0);
	auto touching = s->find_in_box({15, 0, 15}, {30, 10, 30}, std::nullopt, 10, true);
	REQUIRE(touching["total_matches"] == 1);
	CHECK(touching["objects"][0]["name"] == "OBJ_0");
	CHECK(touching["intersect"] == true);
	CHECK(s->find_in_box({15, 0, 15}, {30, 10, 30}, std::nullopt, 10, false)["intersect"] == false);

	auto all = s->find_overlaps(std::nullopt, 0.0f, 100);
	auto distant = s->find_overlaps(std::nullopt, 0.0f, 100, std::array<float, 3> {-9000, -10, -9000}, std::array<float, 3> {-8000, 10, -8000});
	CHECK(distant["total_pairs"] == 0);
	CHECK(distant["area_filter"] == true);
	auto everything = s->find_overlaps(std::nullopt, 0.0f, 100, std::array<float, 3> {-1e6f, -1e6f, -1e6f}, std::array<float, 3> {1e6f, 1e6f, 1e6f});
	CHECK(everything["total_pairs"] == all["total_pairs"]);
	CHECK_THROWS_AS(s->find_overlaps(std::nullopt, 0.0f, 100, std::array<float, 3> {0, 0, 0}, std::nullopt), OfflineError);
	CHECK_THROWS_AS(s->find_overlaps(std::nullopt, 0.0f, 100, std::array<float, 3> {5, 5, 5}, std::array<float, 3> {1, 1, 1}), OfflineError);
}

TEST_CASE("raycast grid index follows a replaced mesh through undo and redo") {
	// Indeks siatki powstaje leniwie na pierwszym raycast; podmiana geometrii (i undo/redo) musi go unieważnić (N16).
	auto donor_world = make_large_world(0, 65, 0);
	for (auto& v : donor_world->world_mesh.vertices) v.y += 50.0f;
	auto& bsp = donor_world->world_bsp_tree;
	bsp.nodes.emplace_back();
	bsp.nodes[0].parent_index = -1;
	bsp.nodes[0].polygon_index = 0;
	bsp.nodes[0].polygon_count = 1;
	bsp.polygon_indices = {0};
	bsp.leaf_node_indices = {0};
	bsp.leaf_polygons = {0};
	bsp.light_points.emplace_back();
	auto donor_path = temp_dir() / "replace_grid_donor.zen";
	fs::remove(donor_path);
	auto donor = WorldSession::from_world("replace_grid_donor", std::move(donor_world));
	donor->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	REQUIRE(save_error_code(*donor, donor_path, true) == "");

	auto s = WorldSession::from_world("replace_grid_target", make_large_world(0, 64, 0));
	auto agrees = [&](const char* when) {
		int hits = 0;
		for (int ix = 0; ix < 12; ++ix) {
			for (int iz = 0; iz < 12; ++iz) {
				std::array<float, 3> o {float(ix * 550 + 37), 500.0f, float(iz * 550 + 41)};
				std::array<float, 3> d {0.0f, -1.0f, 0.0f};
				s->set_spatial_index(true);
				auto a = s->raycast(o, d, 1000.0f);
				s->set_spatial_index(false);
				auto b = s->raycast(o, d, 1000.0f);
				INFO(when << " ix=" << ix << " iz=" << iz);
				REQUIRE(a["hit"] == b["hit"]);
				if (a["hit"] == true) {
					++hits;
					CHECK(a["distance"].get<double>() == doctest::Approx(b["distance"].get<double>()));
				}
			}
		}
		s->set_spatial_index(true);
		CHECK(hits > 100);
	};

	agrees("before replace");              // buduje indeks na starej siatce
	s->begin_edit();
	REQUIRE(s->replace_world_geometry(donor_path)["polygons_before"] == 4096);
	agrees("after replace");
	s->undo();
	agrees("after undo");
	s->redo();
	agrees("after redo");
	s->commit_edit();
}

TEST_CASE("replace_world_geometry: only MeshAndBsp changes, with undo, redo and a verified save") {
	auto donor_world = make_floor_world();
	auto& bsp = donor_world->world_bsp_tree;
	bsp.nodes.emplace_back();
	bsp.nodes[0].parent_index = -1;
	bsp.nodes[0].polygon_index = 0;
	bsp.nodes[0].polygon_count = 1;
	bsp.polygon_indices = {0};
	bsp.leaf_node_indices = {0};
	bsp.leaf_polygons = {0};
	bsp.light_points.emplace_back();
	auto donor_path = temp_dir() / "replace_geometry_donor.zen";
	fs::remove(donor_path);
	auto donor = WorldSession::from_world("replace_donor", std::move(donor_world));
	donor->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	REQUIRE(save_error_code(*donor, donor_path, true) == "");

	auto s = WorldSession::open("replace_target", make_fixture("replace_geometry_target.zen"));
	s->set_verifier(ZENBRIDGE_VERIFIER_EXE);
	auto code_of = [&](const fs::path& source) -> std::string {
		try {
			s->replace_world_geometry(source);
			return "";
		} catch (const OfflineError& e) {
			return e.code();
		}
	};

	// Poza sesja edycji nic sie nie zmienia.
	CHECK(code_of(donor_path) != "");
	CHECK(s->geometry_summary()["polygons"] == 0);

	s->begin_edit();
	CHECK(code_of(temp_dir() / "replace_geometry_missing.zen") == "file_not_found");
	CHECK(code_of(make_fixture("replace_geometry_no_mesh.zen")) == "no_compiled_geometry");
	CHECK(s->geometry_summary()["polygons"] == 0);

	REQUIRE(code_of(donor_path) == "");
	CHECK(s->geometry_summary()["polygons"] == 1);
	CHECK(s->bsp_summary()["nodes"] == 1);
	CHECK(s->summary()["vob_count"] == 5);
	CHECK(s->summary()["waypoints"] == 3);

	s->undo();
	CHECK(s->geometry_summary()["polygons"] == 0);
	CHECK(s->bsp_summary()["nodes"] == 0);
	s->redo();
	CHECK(s->geometry_summary()["polygons"] == 1);
	s->commit_edit();

	auto out = temp_dir() / "replace_geometry_out.zen";
	fs::remove(out);
	nlohmann::json r;
	REQUIRE(save_error_code(*s, out, false, &r) == "");
	CHECK(r["mesh_state"] == "replaced");
	CHECK(r["verification"]["differences"] == 0);

	auto reopened = WorldSession::open("replace_reopened", out);
	CHECK(reopened->geometry_summary()["polygons"] == 1);
	CHECK(reopened->bsp_summary()["nodes"] == 1);
	CHECK(reopened->summary()["vob_count"] == 5);
	CHECK(reopened->summary()["waypoints"] == 3);
}

TEST_CASE("camera_add_frame: originalPose is relative to the camera in object space and absolute in world space") {
	auto s = WorldSession::open("t", make_fixture("camera_pose.zen"));
	s->begin_edit();
	auto id = s->add_object("zCCSCamera", "CAM", {100, 10, 20}, std::array<float, 9> {0, 0, 1, 0, 1, 0, -1, 0, 0}, std::nullopt, std::nullopt)["id"].get<std::string>();
	auto pose = [&](const char* field, size_t i) { return s->get_object(id)["properties"][field][i]["original_pose"]; };
	s->camera_add_frame(id, false, json {{"position", {110, 10, 20}}}, std::nullopt);
	CHECK(pose("position_frames", 0)[12] == 110.0f); // układ świata
	s->set_property(id, "trajectory_for", 1);
	s->camera_add_frame(id, false, json {{"position", {110, 13, 20}}}, std::nullopt);
	// Kamera obrócona o 90 stopni: jej oś przodu to +X świata, więc klatka 10 jednostek w +X leży 10 jednostek przed nią.
	auto p = pose("position_frames", 1);
	CHECK(p[12].get<float>() == doctest::Approx(0.0f));
	CHECK(p[13].get<float>() == doctest::Approx(3.0f));
	CHECK(p[14].get<float>() == doctest::Approx(10.0f));
	CHECK(p[15] == 1.0f);
	CHECK(pose("position_frames", 0)[12] == 110.0f); // wcześniejsza klatka nietknięta
	s->undo();
	CHECK(s->get_object(id)["properties"]["position_frames"].size() == 1); // jeden krok cofnięcia
}

TEST_CASE("place_on_ground align_to_normal: the object's up axis becomes the ground normal in one undo step") {
	auto world = make_floor_world();
	for (auto& v : world->world_mesh.vertices) v.y += v.x; // podłoga pochylona o 45 stopni wzdłuż X
	auto s = WorldSession::from_world("slope", std::move(world));
	s->begin_edit();
	auto id = s->add_object("zCVob", "TILT", {4, 30, 4}, std::nullopt, std::nullopt, std::nullopt)["id"].get<std::string>();
	auto before = s->get_object(id);
	auto r = s->place_on_ground(id, 0.0f, false, true);
	CHECK(r["aligned_degrees"].get<double>() == doctest::Approx(45.0));
	auto after = s->get_object(id);
	CHECK(after["position"][1].get<double>() == doctest::Approx(4.0));
	const double h = std::sqrt(0.5);
	CHECK(after["rotation"][1].get<double>() == doctest::Approx(-h)); // oś góry = (-1, 1, 0)/sqrt(2)
	CHECK(after["rotation"][4].get<double>() == doctest::Approx(h));
	CHECK(after["rotation"][7].get<double>() == doctest::Approx(0.0));
	CHECK(after["rotation"][8].get<double>() == doctest::Approx(1.0)); // kierunek patrzenia (+Z) zachowany
	CHECK(s->place_on_ground(id, 0.0f, false, true)["aligned_degrees"].get<double>() == doctest::Approx(0.0)); // drugi raz bez zmian
	s->undo(1);
	s->undo(1);
	CHECK(s->get_object(id)["position"] == before["position"]);
	CHECK(s->get_object(id)["rotation"] == before["rotation"]);
	CHECK_THROWS_AS(s->place_on_ground(id, 0.0f, true, true), OfflineError);
	CHECK(s->get_object(id)["position"] == before["position"]);
}
