#include "offline/backend.hh"

#include <algorithm>

namespace zenbridge::offline {

using json = nlohmann::json;

bool IBackend::supports(const std::string& command) const {
	auto cat = catalog();
	for (auto const& c : cat.value("commands", json::array())) {
		if (c.value("name", "") == command) return true;
	}
	return false;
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
			check("save_disabled_by_default", is_error(b.execute({{"command", "save_experimental"}, {"params", {{"session", ses}, {"output", (world_path.string() + ".conf.zen")}, {"enabled", false}}}}), "experimental_disabled"));
			check("close_world", b.execute({{"command", "close_world"}, {"params", {{"session", ses}}}}).value("ok", false));
		}
	}
	size_t failed = static_cast<size_t>(std::count_if(checks.begin(), checks.end(), [](json const& c) { return !c["ok"].get<bool>(); }));
	return json {{"backend", b.name()}, {"checks", checks}, {"failed", failed}, {"passed", checks.size() - failed}, {"ok", failed == 0}};
}

} // namespace zenbridge::offline
