#include "offline/asset_catalog.hh"

#include "offline/errors.hh"

#include <zenkit/Model.hh>
#include <zenkit/ModelMesh.hh>
#include <zenkit/ModelAnimation.hh>
#include <zenkit/ModelHierarchy.hh>
#include <zenkit/MultiResolutionMesh.hh>
#include <zenkit/Stream.hh>
#include <zenkit/Texture.hh>

#include <algorithm>
#include <cctype>
#include <fstream>
#include <functional>
#include <sstream>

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


std::vector<std::uint8_t> texture_to_tga(const zenkit::Texture& t, std::uint32_t level) {
	if (level >= t.mipmaps()) {
		throw OfflineError("invalid_params", "poziom mipmapy poza zakresem", {{"level", level}, {"mipmaps", t.mipmaps()}});
	}
	auto w = t.mipmap_width(level), h = t.mipmap_height(level);
	if (w == 0 || h == 0 || w > 65535 || h > 65535) throw OfflineError("invalid_params", "nieobsługiwany rozmiar tekstury");
	std::vector<std::uint8_t> rgba;
	if (t.format() == zenkit::TextureFormat::P8) {
		auto const& idx = t.data(level);
		if (idx.size() < size_t(w) * h) throw OfflineError("asset_corrupt", "za mało danych mipmapy");
		rgba.resize(size_t(w) * h * 4);
		auto const* pal = t.palette();
		for (size_t i = 0; i < size_t(w) * h; ++i) {
			auto const& e = pal[idx[i]];
			rgba[i * 4 + 0] = e.r;
			rgba[i * 4 + 1] = e.g;
			rgba[i * 4 + 2] = e.b;
			rgba[i * 4 + 3] = e.a;
		}
	} else {
		rgba = t.as_rgba8(level);
		if (rgba.size() < size_t(w) * h * 4) throw OfflineError("asset_corrupt", "konwersja tekstury dała za mało danych");
	}
	std::vector<std::uint8_t> out(18 + size_t(w) * h * 4);
	out[2] = 2; // nieskompresowany true-color
	out[12] = static_cast<std::uint8_t>(w & 0xff);
	out[13] = static_cast<std::uint8_t>(w >> 8);
	out[14] = static_cast<std::uint8_t>(h & 0xff);
	out[15] = static_cast<std::uint8_t>(h >> 8);
	out[16] = 32;
	out[17] = 0x28; // 8 bitów alfa, początek w lewym górnym rogu
	for (size_t i = 0; i < size_t(w) * h; ++i) {
		out[18 + i * 4 + 0] = rgba[i * 4 + 2];
		out[18 + i * 4 + 1] = rgba[i * 4 + 1];
		out[18 + i * 4 + 2] = rgba[i * 4 + 0];
		out[18 + i * 4 + 3] = rgba[i * 4 + 3];
	}
	return out;
}

std::string mesh_to_obj(const zenkit::MultiResolutionMesh& mesh) {
	std::ostringstream o;
	o << "# ZenBridge OBJ export (hipoteza: układ współrzędnych jak w ZenGin, bez konwersji osi)\n";
	for (auto const& p : mesh.positions) o << "v " << p.x << ' ' << p.y << ' ' << p.z << '\n';
	size_t vt_base = 0, vn_base = 0;
	for (auto const& sm : mesh.sub_meshes) {
		for (auto const& w : sm.wedges) o << "vt " << w.texture.x << ' ' << w.texture.y << '\n';
		for (auto const& w : sm.wedges) o << "vn " << w.normal.x << ' ' << w.normal.y << ' ' << w.normal.z << '\n';
		o << "g " << (sm.mat.name.empty() ? "material" : sm.mat.name) << '\n';
		for (auto const& tri : sm.triangles) {
			o << 'f';
			for (int i = 0; i < 3; ++i) {
				size_t wi = tri.wedges[i];
				if (wi >= sm.wedges.size() || sm.wedges[wi].index >= mesh.positions.size()) {
					throw OfflineError("asset_corrupt", "trójkąt odwołuje się do nieistniejącego wedge'a lub wierzchołka");
				}
				o << ' ' << (sm.wedges[wi].index + 1) << '/' << (vt_base + wi + 1) << '/' << (vn_base + wi + 1);
			}
			o << '\n';
		}
		vt_base += sm.wedges.size();
		vn_base += sm.wedges.size();
	}
	return o.str();
}

json AssetCatalog::export_asset(const std::string& name, const std::filesystem::path& output, std::uint32_t level) const {
	auto n = upper(name);
	auto* e = find_entry(n);
	if (!e) throw OfflineError("asset_not_found", "brak zasobu w katalogu", {{"name", n}});
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik wynikowy już istnieje; eksport nie nadpisuje plików", {{"output", output.string()}});
	}
	auto ext = extension_of(n);
	std::vector<std::uint8_t> bytes;
	std::string kind = "raw";
	try {
		auto r = e->node->open_read();
		if (ext == ".TEX") {
			zenkit::Texture t;
			t.load(r.get());
			bytes = texture_to_tga(t, level);
			kind = "tga";
		} else if (ext == ".MRM") {
			zenkit::MultiResolutionMesh m;
			m.load(r.get());
			auto text = mesh_to_obj(m);
			bytes.assign(text.begin(), text.end());
			kind = "obj";
		} else {
			r->seek(0, zenkit::Whence::END);
			auto sz = r->tell();
			r->seek(0, zenkit::Whence::BEG);
			bytes.resize(sz);
			if (sz > 0) r->read(bytes.data(), sz);
		}
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& ex) {
		throw OfflineError("asset_corrupt", std::string("nie udało się odczytać zasobu: ") + ex.what(), {{"name", n}});
	}
	std::ofstream f(output, std::ios::binary);
	if (!f) throw OfflineError("write_failed", "nie można utworzyć pliku wynikowego", {{"output", output.string()}});
	f.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
	f.close();
	if (!f) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", "zapis pliku nie powiódł się", {{"output", output.string()}});
	}
	return json {{"name", n}, {"output", output.string()}, {"format", kind}, {"bytes", bytes.size()}};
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
		} else if (ext == ".MDH") {
			zenkit::ModelHierarchy mh;
			mh.load(r.get());
			json names = json::array();
			for (size_t i = 0; i < mh.nodes.size() && i < 64; ++i) names.push_back(mh.nodes[i].name);
			out["hierarchy"] = {{"nodes", mh.nodes.size()}, {"node_names", names}};
		} else if (ext == ".MAN") {
			zenkit::ModelAnimation an;
			an.load(r.get());
			out["animation"] = {{"name", an.name}, {"next", an.next}, {"layer", an.layer}, {"frames", an.frame_count},
			                    {"nodes", an.node_count}, {"fps", an.fps}, {"events", an.events.size()},
			                    {"samples", an.samples.size()}};
		} else if (ext == ".MDM") {
			zenkit::ModelMesh mm;
			mm.load(r.get());
			out["model_mesh"] = {{"soft_skin_meshes", mm.meshes.size()}, {"attachments", mm.attachments.size()}};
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
