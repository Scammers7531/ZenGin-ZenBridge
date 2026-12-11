#include "offline/asset_catalog.hh"

#include "offline/errors.hh"

#include <zenkit/Model.hh>
#include <zenkit/MultiResolutionMesh.hh>
#include <zenkit/Stream.hh>
#include <zenkit/Texture.hh>

#include <algorithm>
#include <cctype>
#include <functional>

namespace zenbridge::offline {
using json = nlohmann::json;

namespace {
std::string upper(std::string s) {
	std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
	return s;
}
std::string extension_of(const std::string& upper_name) {
	auto dot = upper_name.rfind('.');
	return dot == std::string::npos ? std::string() : upper_name.substr(dot);
}
std::string stem_of(const std::string& upper_name) {
	auto dot = upper_name.rfind('.');
	return dot == std::string::npos ? upper_name : upper_name.substr(0, dot);
}
const char* texture_format_name(zenkit::TextureFormat f) {
	switch (f) {
	case zenkit::TextureFormat::B8G8R8A8: return "B8G8R8A8";
	case zenkit::TextureFormat::R8G8B8A8: return "R8G8B8A8";
	case zenkit::TextureFormat::A8B8G8R8: return "A8B8G8R8";
	case zenkit::TextureFormat::A8R8G8B8: return "A8R8G8B8";
	case zenkit::TextureFormat::B8G8R8: return "B8G8R8";
	case zenkit::TextureFormat::R8G8B8: return "R8G8B8";
	case zenkit::TextureFormat::A4R4G4B4: return "A4R4G4B4";
	case zenkit::TextureFormat::A1R5G5B5: return "A1R5G5B5";
	case zenkit::TextureFormat::R5G6B5: return "R5G6B5";
	case zenkit::TextureFormat::P8: return "P8";
	case zenkit::TextureFormat::DXT1: return "DXT1";
	case zenkit::TextureFormat::DXT2: return "DXT2";
	case zenkit::TextureFormat::DXT3: return "DXT3";
	case zenkit::TextureFormat::DXT4: return "DXT4";
	case zenkit::TextureFormat::DXT5: return "DXT5";
	}
	return "?";
}
} // namespace

void AssetCatalog::rebuild_index() {
	index_.clear();
	std::function<void(const zenkit::VfsNode&)> walk = [&](const zenkit::VfsNode& n) {
		for (auto const& c : n.children()) {
			if (c.type() == zenkit::VfsNodeType::DIRECTORY) {
				walk(c);
			} else {
				index_.push_back({upper(c.name()), &c});
			}
		}
	};
	walk(vfs_.root());
	std::stable_sort(index_.begin(), index_.end(), [](Entry const& a, Entry const& b) { return a.name < b.name; });
}

json AssetCatalog::mount(const std::filesystem::path& path) {
	std::error_code ec;
	if (!std::filesystem::exists(path, ec)) {
		throw OfflineError("file_not_found", "nie znaleziono ścieżki", {{"path", path.string()}});
	}
	size_t before = index_.size();
	try {
		if (std::filesystem::is_directory(path, ec)) {
			vfs_.mount_host(path, "/");
		} else {
			vfs_.mount_disk(path);
		}
	} catch (std::exception const& e) {
		throw OfflineError("mount_failed", std::string("nie udało się zamontować: ") + e.what(), {{"path", path.string()}});
	}
	mounted_.push_back(path.string());
	rebuild_index();
	return json {{"mounted", path.string()}, {"entries", index_.size()}, {"entries_before", before}};
}

json AssetCatalog::stats() const {
	std::map<std::string, size_t> by_ext;
	for (auto const& e : index_) by_ext[extension_of(e.name)]++;
	return json {{"mounted", mounted_}, {"entries", index_.size()}, {"by_extension", by_ext}};
}

json AssetCatalog::list(const std::string& contains, const std::string& extension, size_t limit) const {
	auto needle = upper(contains);
	auto ext = upper(extension);
	if (!ext.empty() && ext[0] != '.') ext = "." + ext;
	json items = json::array();
	size_t total = 0;
	for (auto const& e : index_) {
		if (!needle.empty() && e.name.find(needle) == std::string::npos) continue;
		if (!ext.empty() && extension_of(e.name) != ext) continue;
		++total;
		if (items.size() < limit) items.push_back(json {{"name", e.name}});
	}
	return json {{"total_matches", total}, {"returned", items.size()}, {"entries", items}};
}

const AssetCatalog::Entry* AssetCatalog::find_entry(const std::string& n) const {
	auto it = std::lower_bound(index_.begin(), index_.end(), n, [](Entry const& e, std::string const& v) { return e.name < v; });
	return (it != index_.end() && it->name == n) ? &*it : nullptr;
}

json AssetCatalog::info(const std::string& name) const {
	auto n = upper(name);
	auto* e = find_entry(n);
	if (!e) throw OfflineError("asset_not_found", "brak zasobu w katalogu", {{"name", n}});
	json out {{"name", e->name}, {"type", extension_of(n)}};
	auto ext = extension_of(n);
	try {
		auto r = e->node->open_read();
		r->seek(0, zenkit::Whence::END);
		out["size"] = r->tell();
		r->seek(0, zenkit::Whence::BEG);
		if (ext == ".TEX") {
			zenkit::Texture t;
			t.load(r.get());
			out["texture"] = {{"width", t.width()}, {"height", t.height()}, {"format", texture_format_name(t.format())}};
		} else if (ext == ".MRM") {
			zenkit::MultiResolutionMesh m;
			m.load(r.get());
			json mats = json::array();
			for (auto const& mt : m.materials) mats.push_back(mt.name);
			out["mesh"] = {{"vertices", m.positions.size()}, {"sub_meshes", m.sub_meshes.size()}, {"materials", mats},
			               {"bbox_min", {m.bbox.min.x, m.bbox.min.y, m.bbox.min.z}},
			               {"bbox_max", {m.bbox.max.x, m.bbox.max.y, m.bbox.max.z}}};
		} else if (ext == ".MDL") {
			zenkit::Model m;
			m.load(r.get());
			out["model"] = {{"soft_skin_meshes", m.mesh.meshes.size()}, {"attachments", m.mesh.attachments.size()},
			                {"nodes", m.hierarchy.nodes.size()}};
		}
	} catch (std::exception const& ex) {
		out["parse_error"] = ex.what();
	}
	return out;
}

std::vector<std::string> AssetCatalog::candidates_for(const std::string& visual) {
	auto n = upper(visual);
	auto stem = stem_of(n);
	auto ext = extension_of(n);
	if (ext == ".3DS") return {stem + ".MRM"};
	if (ext == ".MDS" || ext == ".ASC") return {stem + ".MDL", stem + ".MDM", stem + ".MDH"};
	if (ext == ".MMS") return {stem + ".MMB"};
	if (ext == ".TGA") return {stem + "-C.TEX"};
	if (ext == ".TEX" || ext == ".MRM" || ext == ".MDL" || ext == ".MMB" || ext == ".MDM" || ext == ".MDH") return {n};
	return {};
}

json AssetCatalog::resolve_visual(const std::string& visual) const {
	auto cands = candidates_for(visual);
	json out {{"visual", upper(visual)}, {"candidates", cands}, {"found", nullptr}, {"known_extension", !cands.empty()}};
	for (auto const& c : cands) {
		if (find_entry(c)) {
			out["found"] = c;
			break;
		}
	}
	return out;
}

json AssetCatalog::check_visuals(const std::map<std::string, size_t>& visuals, size_t limit) const {
	size_t found = 0, missing = 0, unknown = 0;
	json missing_list = json::array(), unknown_list = json::array();
	for (auto const& [name, uses] : visuals) {
		auto r = resolve_visual(name);
		if (!r["known_extension"].get<bool>()) {
			++unknown;
			if (unknown_list.size() < limit) unknown_list.push_back(json {{"visual", name}, {"uses", uses}});
		} else if (!r["found"].is_null()) {
			++found;
		} else {
			++missing;
			if (missing_list.size() < limit) missing_list.push_back(json {{"visual", name}, {"uses", uses}, {"candidates", r["candidates"]}});
		}
	}
	return json {{"distinct_visuals", visuals.size()}, {"found", found}, {"missing", missing},
	             {"unknown_extension", unknown}, {"missing_list", missing_list}, {"unknown_list", unknown_list},
	             {"status", "hipoteza: mapowanie rozszerzeń (3DS->MRM, MDS->MDL, MMS->MMB, TGA->-C.TEX) niepotwierdzone na danych gry"}};
}

} // namespace zenbridge::offline
