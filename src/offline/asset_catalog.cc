#include "offline/asset_catalog.hh"

#include "offline/errors.hh"

#include <zenkit/Model.hh>
#include <zenkit/ModelMesh.hh>
#include <zenkit/ModelAnimation.hh>
#include <zenkit/ModelHierarchy.hh>
#include <zenkit/MultiResolutionMesh.hh>
#include <zenkit/Stream.hh>
#include <zenkit/SoftSkinMesh.hh>
#include <zenkit/Texture.hh>

#include <algorithm>
#include <set>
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

const zenkit::VfsNode* AssetCatalog::node_in(size_t m, const std::string& n) const {
	auto const& files = mounts_[m].files;
	auto it = std::lower_bound(files.begin(), files.end(), n, [](auto const& f, std::string const& v) { return f.first < v; });
	return (it != files.end() && it->first == n) ? it->second : nullptr;
}

void AssetCatalog::rebuild_index() {
	index_.clear();
	providers_.clear();
	std::vector<size_t> order(mounts_.size());
	for (size_t i = 0; i < order.size(); ++i) order[i] = i;
	std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return mounts_[a].priority < mounts_[b].priority; });
	for (auto m : order) {
		for (auto const& f : mounts_[m].files) providers_[f.first].push_back(m);
	}
	index_.reserve(providers_.size());
	for (auto const& [name, ms] : providers_) {
		index_.push_back({name, node_in(ms.back(), name), ms.back()});
	}
}

json AssetCatalog::mount(const std::filesystem::path& path, int priority) {
	std::error_code ec;
	if (!std::filesystem::exists(path, ec)) {
		throw OfflineError("file_not_found", "nie znaleziono ścieżki", {{"path", path.string()}});
	}
	size_t before = index_.size();
	Mount m;
	m.path = path.string();
	m.priority = priority;
	m.vfs = std::make_unique<zenkit::Vfs>();
	try {
		if (std::filesystem::is_directory(path, ec)) {
			m.vfs->mount_host(path, "/");
		} else {
			m.vfs->mount_disk(path);
		}
	} catch (std::exception const& e) {
		throw OfflineError("mount_failed", std::string("nie udało się zamontować: ") + e.what(), {{"path", path.string()}});
	}
	std::function<void(const zenkit::VfsNode&)> walk = [&](const zenkit::VfsNode& n) {
		for (auto const& c : n.children()) {
			if (c.type() == zenkit::VfsNodeType::DIRECTORY) {
				walk(c);
			} else {
				m.files.push_back({upper(c.name()), &c});
			}
		}
	};
	walk(m.vfs->root());
	std::stable_sort(m.files.begin(), m.files.end(), [](auto const& a, auto const& b) { return a.first < b.first; });
	size_t file_count = m.files.size();
	mounts_.push_back(std::move(m));
	rebuild_index();
	return json {{"mounted", path.string()}, {"mount_index", mounts_.size() - 1}, {"priority", priority},
	             {"archive_files", file_count}, {"entries", index_.size()}, {"entries_before", before}};
}

json AssetCatalog::mounts() const {
	json items = json::array();
	for (size_t i = 0; i < mounts_.size(); ++i) {
		items.push_back({{"index", i}, {"path", mounts_[i].path}, {"priority", mounts_[i].priority}, {"files", mounts_[i].files.size()}});
	}
	return json {{"count", items.size()}, {"mounts", items}};
}

json AssetCatalog::stats() const {
	std::map<std::string, size_t> by_ext;
	for (auto const& e : index_) by_ext[extension_of(e.name)]++;
	return json {{"mounts", mounts_.size()}, {"entries", index_.size()}, {"by_extension", by_ext}};
}

json AssetCatalog::list(const std::string& contains, const std::string& extension, size_t limit, size_t offset) const {
	auto needle = upper(contains);
	auto ext = upper(extension);
	if (!ext.empty() && ext[0] != '.') ext = "." + ext;
	json items = json::array();
	size_t total = 0;
	for (auto const& e : index_) {
		if (!needle.empty() && e.name.find(needle) == std::string::npos) continue;
		if (!ext.empty() && extension_of(e.name) != ext) continue;
		++total;
		if (total > offset && items.size() < limit) items.push_back(json {{"name", e.name}, {"source", mounts_[e.mount].path}, {"providers", providers_.at(e.name).size()}});
	}
	return json {{"total_matches", total}, {"returned", items.size()}, {"offset", offset},
	             {"has_more", offset + items.size() < total}, {"entries", items}};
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


namespace {
std::uint64_t file_size(const zenkit::VfsNode& n) {
	auto r = n.open_read();
	r->seek(0, zenkit::Whence::END);
	return r->tell();
}
bool safe_flat_name(const std::string& n) {
	if (n.empty() || n == "." || n == ".." || n.size() > 200) return false;
	for (unsigned char c : n) {
		if (c < 0x20 || c == '/' || c == '\\' || c == ':' || c == '*' || c == '?' || c == '"' || c == '<' || c == '>' || c == '|') return false;
	}
	return true;
}
} // namespace

json AssetCatalog::duplicates(size_t limit) const {
	json items = json::array();
	size_t total = 0, size_differs = 0;
	for (auto const& [name, ms] : providers_) {
		if (ms.size() < 2) continue;
		++total;
		if (items.size() >= limit) continue;
		json prov = json::array();
		bool differs = false;
		std::uint64_t first = 0;
		for (size_t i = 0; i < ms.size(); ++i) {
			std::uint64_t sz = 0;
			try {
				sz = file_size(*node_in(ms[i], name));
			} catch (std::exception const&) {
			}
			if (i == 0) first = sz;
			differs = differs || sz != first;
			prov.push_back({{"mount", ms[i]}, {"path", mounts_[ms[i]].path}, {"priority", mounts_[ms[i]].priority}, {"size", sz}});
		}
		size_differs += differs ? 1 : 0;
		items.push_back({{"name", name}, {"winner", ms.back()}, {"providers", prov}, {"sizes_differ", differs}});
	}
	return json {{"duplicate_names", total}, {"returned", items.size()}, {"items", items},
	             {"note", "zwycięzca = najwyższy priorytet, przy remisie późniejsze montowanie (hipoteza: tak gra rozstrzyga konflikty VDF; niepotwierdzone)"}};
}

json AssetCatalog::compare_archives(size_t a, size_t b, size_t limit) const {
	if (a >= mounts_.size() || b >= mounts_.size()) throw OfflineError("invalid_params", "nieznany indeks archiwum", {{"count", mounts_.size()}});
	json only_a = json::array(), only_b = json::array(), differ = json::array();
	size_t na = 0, nb = 0, common = 0, ndiff = 0;
	for (auto const& f : mounts_[a].files) {
		auto* other = node_in(b, f.first);
		if (!other) {
			++na;
			if (only_a.size() < limit) only_a.push_back(f.first);
			continue;
		}
		++common;
		std::uint64_t sa = 0, sb = 0;
		try {
			sa = file_size(*f.second);
			sb = file_size(*other);
		} catch (std::exception const&) {
		}
		if (sa != sb) {
			++ndiff;
			if (differ.size() < limit) differ.push_back({{"name", f.first}, {"size_a", sa}, {"size_b", sb}});
		}
	}
	for (auto const& f : mounts_[b].files) {
		if (!node_in(a, f.first)) {
			++nb;
			if (only_b.size() < limit) only_b.push_back(f.first);
		}
	}
	return json {{"a", mounts_[a].path}, {"b", mounts_[b].path}, {"only_in_a", na}, {"only_in_b", nb}, {"common", common},
	             {"size_differs", ndiff}, {"only_in_a_sample", only_a}, {"only_in_b_sample", only_b}, {"differing", differ},
	             {"note", "porównanie po nazwie i rozmiarze (bez skrótu zawartości)"}};
}

json AssetCatalog::extract(const std::string& contains, const std::string& extension, const std::filesystem::path& directory,
                           size_t max_files) const {
	auto needle = upper(contains);
	auto ext = upper(extension);
	if (!ext.empty() && ext[0] != '.') ext = "." + ext;
	if (needle.empty() && ext.empty()) throw OfflineError("invalid_params", "podaj contains lub extension (nie wypakowujemy całego katalogu naraz)");
	std::error_code ec;
	std::filesystem::create_directories(directory, ec);
	auto root = std::filesystem::weakly_canonical(directory, ec);
	if (ec || !std::filesystem::is_directory(root)) throw OfflineError("write_failed", "nie można użyć katalogu docelowego", {{"directory", directory.string()}});
	json written = json::array(), skipped = json::array();
	size_t matched = 0;
	for (auto const& e : index_) {
		if (!needle.empty() && e.name.find(needle) == std::string::npos) continue;
		if (!ext.empty() && extension_of(e.name) != ext) continue;
		++matched;
		if (written.size() >= max_files) continue;
		if (!safe_flat_name(e.name)) {
			skipped.push_back({{"name", e.name}, {"reason", "niebezpieczna nazwa"}});
			continue;
		}
		auto target = root / e.name;
		if (std::filesystem::weakly_canonical(target, ec).parent_path() != root) {
			skipped.push_back({{"name", e.name}, {"reason", "ścieżka poza katalogiem docelowym"}});
			continue;
		}
		if (std::filesystem::exists(target, ec)) {
			skipped.push_back({{"name", e.name}, {"reason", "plik już istnieje (nie nadpisujemy)"}});
			continue;
		}
		try {
			auto r = e.node->open_read();
			r->seek(0, zenkit::Whence::END);
			auto sz = r->tell();
			r->seek(0, zenkit::Whence::BEG);
			std::vector<char> buf(sz);
			if (sz) r->read(buf.data(), sz);
			std::ofstream f(target, std::ios::binary);
			f.write(buf.data(), static_cast<std::streamsize>(buf.size()));
			f.close();
			if (!f) {
				std::filesystem::remove(target, ec);
				skipped.push_back({{"name", e.name}, {"reason", "błąd zapisu"}});
				continue;
			}
			written.push_back({{"name", e.name}, {"bytes", sz}, {"source", mounts_[e.mount].path}});
		} catch (std::exception const& ex) {
			std::filesystem::remove(target, ec);
			skipped.push_back({{"name", e.name}, {"reason", std::string("odczyt nieudany: ") + ex.what()}});
		}
	}
	return json {{"directory", root.string()}, {"matched", matched}, {"written", written}, {"skipped", skipped}};
}

json AssetCatalog::dependencies(const std::string& name) const {
	auto n = upper(name);
	auto* e = find_entry(n);
	if (!e) throw OfflineError("asset_not_found", "brak zasobu w katalogu", {{"name", n}});
	auto ext = extension_of(n);
	std::set<std::string> textures;
	auto collect = [&](const zenkit::MultiResolutionMesh& m) {
		for (auto const& mat : m.materials) {
			if (!mat.texture.empty()) textures.insert(upper(mat.texture));
		}
		for (auto const& sm : m.sub_meshes) {
			if (!sm.mat.texture.empty()) textures.insert(upper(sm.mat.texture));
		}
	};
	try {
		auto r = e->node->open_read();
		if (ext == ".MRM") {
			zenkit::MultiResolutionMesh m;
			m.load(r.get());
			collect(m);
		} else if (ext == ".MDM") {
			zenkit::ModelMesh mm;
			mm.load(r.get());
			for (auto const& s : mm.meshes) collect(s.mesh);
			for (auto const& [k, v] : mm.attachments) collect(v);
		} else if (ext == ".MDL") {
			zenkit::Model m;
			m.load(r.get());
			for (auto const& s : m.mesh.meshes) collect(s.mesh);
			for (auto const& [k, v] : m.mesh.attachments) collect(v);
		} else {
			throw OfflineError("unsupported_asset", "zależności są analizowane dla MRM, MDM i MDL", {{"type", ext}});
		}
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& ex) {
		throw OfflineError("asset_corrupt", std::string("nie udało się odczytać zasobu: ") + ex.what(), {{"name", n}});
	}
	json items = json::array();
	size_t missing = 0;
	for (auto const& t : textures) {
		auto r = resolve_visual(t);
		bool found = !r["found"].is_null();
		missing += found ? 0 : 1;
		items.push_back({{"texture", t}, {"resolved", r["found"]}, {"candidates", r["candidates"]}});
	}
	return json {{"asset", n}, {"textures", items}, {"missing", missing},
	             {"status", "hipoteza: nazwa tekstury materiału (.TGA) -> plik -C.TEX"}};
}

json AssetCatalog::thumbnail(const std::string& name, std::uint32_t max_size, const std::filesystem::path& output) const {
	if (max_size == 0 || max_size > 1024) throw OfflineError("invalid_params", "max_size musi mieścić się w 1..1024");
	auto n = upper(name);
	auto* e = find_entry(n);
	if (!e) throw OfflineError("asset_not_found", "brak zasobu w katalogu", {{"name", n}});
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) throw OfflineError("output_exists", "plik wynikowy już istnieje", {{"output", output.string()}});
	std::vector<std::uint8_t> tga;
	std::uint32_t tw = 0, th = 0;
	try {
		auto r = e->node->open_read();
		zenkit::Texture t;
		t.load(r.get());
		// Najmniejsza mipmapa nie mniejsza niż żądany rozmiar (mipmapy są już uśrednione przez grę/narzędzie).
		std::uint32_t level = 0;
		while (level + 1 < t.mipmaps() && t.mipmap_width(level + 1) >= max_size && t.mipmap_height(level + 1) >= max_size) ++level;
		auto full = texture_to_tga(t, level);
		std::uint32_t w = t.mipmap_width(level), h = t.mipmap_height(level);
		double scale = std::min(1.0, double(max_size) / std::max(w, h));
		tw = std::max<std::uint32_t>(1, static_cast<std::uint32_t>(w * scale));
		th = std::max<std::uint32_t>(1, static_cast<std::uint32_t>(h * scale));
		tga.assign(18 + size_t(tw) * th * 4, 0);
		std::copy(full.begin(), full.begin() + 18, tga.begin());
		tga[12] = static_cast<std::uint8_t>(tw & 0xff);
		tga[13] = static_cast<std::uint8_t>(tw >> 8);
		tga[14] = static_cast<std::uint8_t>(th & 0xff);
		tga[15] = static_cast<std::uint8_t>(th >> 8);
		for (std::uint32_t y = 0; y < th; ++y) {
			for (std::uint32_t x = 0; x < tw; ++x) {
				// uśrednianie prostokąta źródłowego (box filter)
				std::uint32_t x0 = x * w / tw, x1 = std::max(x0 + 1, (x + 1) * w / tw);
				std::uint32_t y0 = y * h / th, y1 = std::max(y0 + 1, (y + 1) * h / th);
				std::uint64_t acc[4] = {0, 0, 0, 0};
				std::uint64_t cnt = 0;
				for (std::uint32_t yy = y0; yy < y1 && yy < h; ++yy) {
					for (std::uint32_t xx = x0; xx < x1 && xx < w; ++xx) {
						for (int k = 0; k < 4; ++k) acc[k] += full[18 + (size_t(yy) * w + xx) * 4 + static_cast<size_t>(k)];
						++cnt;
					}
				}
				for (int k = 0; k < 4; ++k) tga[18 + (size_t(y) * tw + x) * 4 + static_cast<size_t>(k)] = static_cast<std::uint8_t>(cnt ? acc[k] / cnt : 0);
			}
		}
	} catch (OfflineError const&) {
		throw;
	} catch (std::exception const& ex) {
		throw OfflineError("asset_corrupt", std::string("nie udało się odczytać tekstury: ") + ex.what(), {{"name", n}});
	}
	std::ofstream f(output, std::ios::binary);
	if (!f) throw OfflineError("write_failed", "nie można utworzyć pliku wynikowego", {{"output", output.string()}});
	f.write(reinterpret_cast<const char*>(tga.data()), static_cast<std::streamsize>(tga.size()));
	f.close();
	return json {{"name", n}, {"output", output.string()}, {"width", tw}, {"height", th}};
}

json AssetCatalog::create_archive(const std::filesystem::path& source_dir, const std::filesystem::path& output, bool gothic1) {
	std::error_code ec;
	if (!std::filesystem::is_directory(source_dir, ec)) throw OfflineError("file_not_found", "brak katalogu źródłowego", {{"path", source_dir.string()}});
	if (std::filesystem::exists(output, ec)) throw OfflineError("output_exists", "archiwum już istnieje; nie nadpisujemy", {{"output", output.string()}});
	zenkit::Vfs vfs;
	try {
		vfs.mount_host(source_dir, "/");
		auto w = zenkit::Write::to(output);
		vfs.save(w.get(), gothic1 ? zenkit::GameVersion::GOTHIC_1 : zenkit::GameVersion::GOTHIC_2);
	} catch (std::exception const& ex) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", std::string("tworzenie archiwum nie powiodło się: ") + ex.what());
	}
	size_t files = 0;
	std::function<void(const zenkit::VfsNode&)> walk = [&](const zenkit::VfsNode& n) {
		for (auto const& c : n.children()) {
			if (c.type() == zenkit::VfsNodeType::DIRECTORY) walk(c); else ++files;
		}
	};
	walk(vfs.root());
	return json {{"output", output.string()}, {"files", files}, {"version", gothic1 ? "GOTHIC_1" : "GOTHIC_2"},
	             {"status", "zapis ZenKit; gra czyta takie archiwum z katalogu Data (sprawdzone w Gothic II)"}};
}

bool AssetCatalog::has(const std::string& name) const { return find_entry(upper(name)) != nullptr; }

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
			out["hierarchy"] = {{"nodes", mh.nodes.size()}, {"node_names", names},
			                    {"bbox_min", {mh.bbox.min.x, mh.bbox.min.y, mh.bbox.min.z}}, {"bbox_max", {mh.bbox.max.x, mh.bbox.max.y, mh.bbox.max.z}}};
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
			                {"nodes", m.hierarchy.nodes.size()},
			                {"bbox_min", {m.hierarchy.bbox.min.x, m.hierarchy.bbox.min.y, m.hierarchy.bbox.min.z}},
			                {"bbox_max", {m.hierarchy.bbox.max.x, m.hierarchy.bbox.max.y, m.hierarchy.bbox.max.z}}};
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
	if (ext == ".TEX" || ext == ".MRM" || ext == ".MDL" || ext == ".MMB" || ext == ".MDM" || ext == ".MDH" || ext == ".MSH") return {n};
	return {};
}

json AssetCatalog::resolve_visual(const std::string& visual) const {
	auto cands = candidates_for(visual);
	json out {{"visual", upper(visual)}, {"candidates", cands}, {"found", nullptr}, {"known_extension", !cands.empty()}};
	for (auto const& c : cands) {
		if (auto const* e = find_entry(c)) {
			out["found"] = c;
			out["archive"] = mounts_[e->mount].path;
			break;
		}
	}
	return out;
}

json AssetCatalog::check_visuals(const std::map<std::string, size_t>& visuals, size_t limit) const {
	size_t found = 0, missing = 0, unknown = 0, effects = 0;
	json missing_list = json::array(), unknown_list = json::array();
	std::map<std::string, size_t> missing_by_ext;
	for (auto const& [name, uses] : visuals) {
		if (extension_of(upper(name)) == ".PFX") { ++effects; continue; } // efekt cząsteczkowy: instancja C_PARTICLEFX w skryptach, nie plik (check_world_scripts)
		auto r = resolve_visual(name);
		if (!r["known_extension"].get<bool>()) {
			++unknown;
			if (unknown_list.size() < limit) unknown_list.push_back(json {{"visual", name}, {"uses", uses}});
		} else if (!r["found"].is_null()) {
			++found;
		} else {
			++missing;
			++missing_by_ext[extension_of(upper(name))];
			if (missing_list.size() < limit) missing_list.push_back(json {{"visual", name}, {"uses", uses}, {"candidates", r["candidates"]}});
		}
	}
	json mount_names = json::array();
	for (auto const& m : mounts_) mount_names.push_back(std::filesystem::path(m.path).filename().string());
	return json {{"distinct_visuals", visuals.size()}, {"found", found}, {"missing", missing}, {"particle_effect_visuals", effects},
	             {"missing_by_extension", missing_by_ext}, {"mounted_sources", mount_names},
	             {"hint", missing ? "brakujące zasoby mogą należeć do niezamontowanych archiwów (np. dodatku Noc Kruka: *_Addon.vdf); użyj asset_mount_game" : ""},
	             {"unknown_extension", unknown}, {"missing_list", missing_list}, {"unknown_list", unknown_list},
	             {"status", "hipoteza: mapowanie rozszerzeń (3DS->MRM, MDS->MDL, MMS->MMB, TGA->-C.TEX) niepotwierdzone na danych gry"}};
}

} // namespace zenbridge::offline
