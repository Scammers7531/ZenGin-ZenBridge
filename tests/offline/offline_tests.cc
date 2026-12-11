// Testy jednostkowe i integracyjne backendu offline. Światy testowe są SYNTETYCZNE:
// generowane w kodzie i zapisywane do katalogu tymczasowego. Nie używają plików gry.
#include "offline/command_api.hh"
#include "offline/vob_types.hh"
#include "offline/world_session.hh"

#include <zenkit/Archive.hh>
#include <zenkit/Stream.hh>
#include <zenkit/World.hh>
#include <zenkit/world/WayNet.hh>
#include <zenkit/vobs/VirtualObject.hh>

#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <cmath>
#include <filesystem>
#include <memory>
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
fs::path make_fixture(const std::string& file, bool with_extra = false) {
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
	auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
	ar->write_object(root, zenkit::GameVersion::GOTHIC_2);
	return path;
}

} // namespace

TEST_CASE("type names round-trip and unknown names are rejected") {
	CHECK(vob_type_name(zenkit::VirtualObjectType::zCVob) == "zCVob");
	CHECK(vob_type_name(zenkit::VirtualObjectType::oCMobDoor) == "oCMobDoor");
	CHECK(vob_type_name(zenkit::VirtualObjectType::UNKNOWN) == "unknown");
	CHECK(vob_type_from_name("zCZoneVobFarPlaneDefault") == zenkit::VirtualObjectType::zCZoneVobFarPlaneDefault);
	CHECK_FALSE(vob_type_from_name("nieistnieje").has_value());
	CHECK(vob_type_is_creatable(zenkit::VirtualObjectType::zCVob));
	CHECK_FALSE(vob_type_is_creatable(zenkit::VirtualObjectType::zCVobLevelCompo));
	CHECK_FALSE(vob_type_is_creatable(zenkit::VirtualObjectType::oCMobDoor));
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
	CHECK(wn["free_points"] == 1);
	auto fps = s->list_waypoints(true, 10);
	REQUIRE(fps["items"].size() == 1);
	CHECK(fps["items"][0]["name"] == "FP_ROAM_1");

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
		s->add_object("oCMobDoor", "DOOR", {0, 0, 0}, std::nullopt, std::nullopt, std::nullopt);
		FAIL("expected unsupported_type");
	} catch (OfflineError const& e) {
		CHECK(e.code() == "unsupported_type");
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
	auto src = make_fixture("save_src.zen");
	auto opened = api.execute({{"command", "open_world"}, {"params", {{"path", src.string()}}}});
	auto ses = opened["result"]["session"].get<std::string>();
	auto out = (temp_dir() / "save_out.zen").string();
	fs::remove(out);

	auto refused = api.execute({{"command", "save_experimental"},
	                            {"params", {{"session", ses}, {"output", out}, {"enabled", false}}}});
	CHECK(refused["error"]["code"] == "experimental_disabled");
	CHECK_FALSE(fs::exists(out));

	// Świat syntetyczny nie ma geometrii: zapis jest odrzucany zanim dotknie plik (ZenKit nie czyta go ponownie).
	auto no_geometry = api.execute({{"command", "save_experimental"},
	                                {"params", {{"session", ses}, {"output", out}, {"enabled", true}}}});
	CHECK(no_geometry["error"]["code"] == "geometry_required");
	CHECK_FALSE(fs::exists(out));

	auto same = api.execute({{"command", "save_experimental"},
	                         {"params", {{"session", ses}, {"output", src.string()}, {"enabled", true}}}});
	CHECK(same["error"]["code"] == "geometry_required"); // warunek geometrii sprawdzany przed plikiem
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
