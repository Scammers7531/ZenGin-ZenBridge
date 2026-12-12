#include "offline/backend.hh"

#include <algorithm>
#include <cmath>
#include <functional>

namespace zenbridge::offline {

using json = nlohmann::json;

bool IBackend::supports(const std::string& command) const {
	auto cat = catalog();
	for (auto const& c : cat.value("commands", json::array())) {
		if (c.value("name", "") == command) return true;
	}
	return false;
}

// Rzeczywiste operacje edycyjne: dodanie, odczyt, przesunięcie, wsad atomowy z błędem, undo/redo, rollback, błędy.
void run_edit_conformance(IBackend& b, const std::string& ses, const std::function<void(const std::string&, bool, const std::string&)>& check_full) {
	auto check = [&](const std::string& n, bool ok, const std::string& d = "") { check_full(n, ok, d); };
	auto call = [&](const char* cmd, json params) {
		params["session"] = ses;
		return b.execute({{"command", cmd}, {"params", params}});
	};
	auto count = [&]() { auto r = call("world_summary", json::object()); return r.value("ok", false) ? r["result"].value("vob_count", -1) : -1; };
	auto code = [](const json& r) { return r.is_object() && r.contains("error") && r["error"].is_object() ? r["error"].value("code", "") : std::string(); };
	if (!call("begin_edit", json::object()).value("ok", false)) { check("edit_begin", false, "begin_edit odrzucony"); return; }
	int n0 = count();
	auto add = call("add_object", {{"type", "zCVob"}, {"name", "ZB_CONF_OBJ"}, {"position", {1.0, 2.0, 3.0}}});
	bool added = add.value("ok", false);
	check("edit_add_object", added && count() == n0 + 1, add.dump().substr(0, 200));
	if (added) {
		auto id = add["result"].value("id", std::string());
		auto got = call("get_object", {{"id", id}});
		bool same = got.value("ok", false) && got["result"].value("name", "") == "ZB_CONF_OBJ" && got["result"].contains("position") &&
		            std::abs(got["result"]["position"][2].get<double>() - 3.0) < 1e-4;
		check("edit_get_object_matches", same, got.dump().substr(0, 200));
		auto mv = call("move_object", {{"id", id}, {"position", {10.0, 0.0, 0.0}}, {"relative", true}});
		auto got2 = call("get_object", {{"id", id}});
		check("edit_move_object", mv.value("ok", false) && got2.value("ok", false) && std::abs(got2["result"]["position"][0].get<double>() - 11.0) < 1e-4);
		// Wsad atomowy z błędem w drugim poleceniu nie zostawia zmian.
		json cmds = json::array({{{"command", "add_object"}, {"params", {{"type", "zCVob"}, {"name", "ZB_CONF_BATCH"}, {"position", {0, 0, 0}}}}},
		                         {{"command", "move_object"}, {"params", {{"id", "vob:99999999"}, {"position", {0, 0, 0}}}}}});
		int before_batch = count();
		auto bad = call("batch", {{"commands", cmds}, {"atomic", true}});
		check("edit_atomic_batch_rolls_back", count() == before_batch && !(bad.value("ok", false) && bad["result"].value("failed_index", json(nullptr)).is_null()), bad.dump().substr(0, 200));
		check("edit_unknown_type_rejected", !call("add_object", {{"type", "zCNoSuchClass"}, {"name", "X"}, {"position", {0, 0, 0}}}).value("ok", true));
		check("edit_unknown_object_error", code(call("get_object", {{"id", "vob:99999999"}})) == "unknown_object");
		check("edit_undo", call("undo", {{"steps", 2}}).value("ok", false) && count() == n0);
		check("edit_redo", call("redo", {{"steps", 1}}).value("ok", false) && count() == n0 + 1);
	}
	check("edit_rollback_restores", call("rollback_edit", json::object()).value("ok", false) && count() == n0);
	check("edit_add_requires_edit_session", code(call("add_object", {{"type", "zCVob"}, {"name", "NO"}, {"position", {0, 0, 0}}})) == "no_edit_session");
}

json compare_backends(IBackend& a, IBackend& b, const std::filesystem::path& world_path) {
	json diffs = json::array();
	size_t steps = 0;
	auto open = [&](IBackend& be) { return be.execute({{"command", "open_world"}, {"params", {{"path", world_path.string()}}}}); };
	auto oa = open(a), ob = open(b);
	if (!oa.value("ok", false) || !ob.value("ok", false)) {
		return json {{"ok", false}, {"steps", 0}, {"differences", json::array({{{"step", "open_world"}, {"a", oa.dump().substr(0, 200)}, {"b", ob.dump().substr(0, 200)}}})}};
	}
	std::string sa = oa["result"]["session"], sb = ob["result"]["session"];
	// Skrypt: to samo żądanie do obu backendów; porównujemy wynik albo kod błędu (id sesji jest podmieniane).
	json script = json::array({
	    {{"command", "world_summary"}, {"params", json::object()}},
	    {{"command", "find_vobs"}, {"params", {{"limit", 5}}}},
	    {{"command", "begin_edit"}, {"params", json::object()}},
	    {{"command", "add_object"}, {"params", {{"type", "zCVob"}, {"name", "ZB_CMP"}, {"position", {1, 2, 3}}}}},
	    {{"command", "get_object"}, {"params", {{"id", "vob:99999999"}}}},
	    {{"command", "world_summary"}, {"params", json::object()}},
	    {{"command", "undo"}, {"params", json::object()}},
	    {{"command", "world_summary"}, {"params", json::object()}},
	    {{"command", "redo"}, {"params", json::object()}},
	    {{"command", "validate_world"}, {"params", json::object()}},
	    {{"command", "rollback_edit"}, {"params", json::object()}},
	    {{"command", "world_summary"}, {"params", json::object()}},
	    {{"command", "set_property"}, {"params", {{"id", "vob:1"}, {"field", "name"}, {"value", "X"}}}},
	});
	auto strip = [](json r, const std::string& ses) {
		if (r.contains("error")) return json {{"error_code", r["error"].value("code", "")}};
		std::string text = r.value("result", json::object()).dump();
		for (size_t pos; (pos = text.find(ses)) != std::string::npos;) text.replace(pos, ses.size(), "<S>");
		return json::parse(text);
	};
	for (auto const& req : script) {
		++steps;
		auto ra = req, rb = req;
		ra["params"]["session"] = sa;
		rb["params"]["session"] = sb;
		auto xa = strip(a.execute(ra), sa), xb = strip(b.execute(rb), sb);
		if (xa != xb) diffs.push_back({{"step", steps}, {"command", req["command"]}, {"a", xa.dump().substr(0, 300)}, {"b", xb.dump().substr(0, 300)}});
	}
	a.execute({{"command", "close_world"}, {"params", {{"session", sa}}}});
	b.execute({{"command", "close_world"}, {"params", {{"session", sb}}}});
	return json {{"ok", diffs.empty()}, {"steps", steps}, {"differences", diffs}, {"a", a.name()}, {"b", b.name()}};
}

json run_conformance(IBackend& b, const std::filesystem::path& world_path, bool expect_native) {
	json checks = json::array();
	auto check = [&](const std::string& name, bool ok, const std::string& detail = "") {
		checks.push_back({{"name", name}, {"ok", ok}, {"detail", detail}});
	};
	auto is_error = [](const json& r, const char* code) {
		return r.is_object() && r.value("ok", true) == false && r.contains("error") && r["error"].is_object() && r["error"].value("code", "") == code &&
		       r["error"].contains("message") && r["error"].contains("details");
	};

	// 1) Katalog poleceń z wymaganymi polami.
	auto cat = b.catalog();
	bool cat_ok = cat.contains("commands") && cat["commands"].is_array() && !cat["commands"].empty() && cat.contains("protocol");
	check("catalog_shape", cat_ok);
	bool fields_ok = cat_ok;
	for (auto const& c : cat.value("commands", json::array())) {
		fields_ok = fields_ok && c.contains("name") && c.contains("description") && c.contains("params") && c.contains("experimental") && c.contains("requires_edit_session");
	}
	check("catalog_command_fields", fields_ok);
	for (const char* required : {"capabilities", "backend_info", "open_world", "close_world", "world_summary", "find_vobs", "get_object", "set_property",
	                             "begin_edit", "commit_edit", "rollback_edit", "undo", "redo", "batch", "validate_world", "save_experimental"}) {
		check(std::string("supports_") + required, b.supports(required));
	}
	// 2) Obwiednia błędów: nieznane polecenie, błędne żądanie, błędny protokół, nieznany parametr.
	check("error_unknown_command", is_error(b.execute({{"command", "no_such_command_xyz"}}), "unknown_command"));
	check("error_invalid_request", is_error(b.execute(json::array()), "invalid_request"));
	check("error_unsupported_protocol", is_error(b.execute({{"protocol", 99}, {"command", "capabilities"}}), "unsupported_protocol"));
	check("error_unknown_session", is_error(b.execute({{"command", "world_summary"}, {"params", {{"session", "nope"}}}}), "unknown_session"));
	auto cap = b.execute({{"id", 7}, {"command", "capabilities"}});
	check("response_echoes_id", cap.value("ok", false) == true && cap.value("id", 0) == 7);
	// 3) Polecenia zarezerwowane dla backendu natywnego.
	auto info = b.execute({{"command", "backend_info"}});
	json reserved = info.value("ok", false) ? info["result"].value("reserved_native_commands", json::array()) : json::array();
	check("reserved_commands_declared", reserved.is_array() && !reserved.empty());
	for (auto const& r : reserved) {
		auto name = r.get<std::string>();
		if (expect_native) check("native_implements_" + name, b.supports(name));
		else check("offline_refuses_" + name, is_error(b.execute({{"command", name}}), "unsupported_by_backend"));
	}
	// 4) Cykl życia świata i sesji edycji.
	if (!world_path.empty()) {
		auto open = b.execute({{"command", "open_world"}, {"params", {{"path", world_path.string()}}}});
		bool opened = open.value("ok", false) && open["result"].contains("session");
		check("open_world", opened, opened ? "" : open.dump().substr(0, 300));
		if (opened) {
			auto ses = open["result"]["session"].get<std::string>();
			check("world_summary", b.execute({{"command", "world_summary"}, {"params", {{"session", ses}}}}).value("ok", false));
			check("find_vobs", b.execute({{"command", "find_vobs"}, {"params", {{"session", ses}, {"limit", 3}}}}).value("ok", false));
			check("edit_requires_session", is_error(b.execute({{"command", "undo"}, {"params", {{"session", ses}}}}), "no_edit_session"));
			check("begin_edit", b.execute({{"command", "begin_edit"}, {"params", {{"session", ses}}}}).value("ok", false));
			check("rollback_edit", b.execute({{"command", "rollback_edit"}, {"params", {{"session", ses}}}}).value("ok", false));
			run_edit_conformance(b, ses, check);
			check("save_disabled_by_default", is_error(b.execute({{"command", "save_experimental"}, {"params", {{"session", ses}, {"output", (world_path.string() + ".conf.zen")}, {"enabled", false}}}}), "experimental_disabled"));
			check("close_world", b.execute({{"command", "close_world"}, {"params", {{"session", ses}}}}).value("ok", false));
		}
	}
	size_t failed = static_cast<size_t>(std::count_if(checks.begin(), checks.end(), [](json const& c) { return !c["ok"].get<bool>(); }));
	return json {{"backend", b.name()}, {"checks", checks}, {"failed", failed}, {"passed", checks.size() - failed}, {"ok", failed == 0}};
}

} // namespace zenbridge::offline
