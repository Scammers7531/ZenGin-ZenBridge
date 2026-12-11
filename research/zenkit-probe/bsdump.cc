// ZenBridge research prototype - NOT product code.
// bsdump: structural dump of a ZenGin "BIN_SAFE" archive (.ZEN), written from the
// format description (ZenKit docs, docs/engine/formats/archive.md) without using ZenKit,
// so it can serve as an independent cross-check of ZenKit read/write results.
//
// Usage:
//   bsdump <file.zen> [--no-index] [--summary]
//
// Output (stdout): one line per object begin/end and per entry. Floats are printed as
// raw hex bits so that comparisons are exact. The MeshAndBsp raw block is listed as a
// sequence of chunks (id, length, FNV-1a 64 hash). With --summary only counts are printed.

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <stdexcept>
#include <sstream>
#include <string>
#include <vector>

namespace {
	struct Reader {
		std::vector<uint8_t> data;
		size_t pos = 0;

		bool need(size_t n) const { return pos + n <= data.size(); }
		uint8_t u8() { check(1); return data[pos++]; }
		uint16_t u16() { check(2); uint16_t v; std::memcpy(&v, &data[pos], 2); pos += 2; return v; }
		uint32_t u32() { check(4); uint32_t v; std::memcpy(&v, &data[pos], 4); pos += 4; return v; }
		std::string str(size_t n) { check(n); std::string s(reinterpret_cast<char const*>(&data[pos]), n); pos += n; return s; }
		void check(size_t n) const {
			if (!need(n)) throw std::runtime_error("unexpected end of data at offset " + std::to_string(pos));
		}
		std::string line() {
			std::string s;
			while (true) {
				char c = static_cast<char>(u8());
				if (c == '\n') break;
				if (c != '\r') s.push_back(c);
			}
			return s;
		}
	};

	uint64_t fnv1a(uint8_t const* p, size_t n) {
		uint64_t h = 1469598103934665603ull;
		for (size_t i = 0; i < n; ++i) { h ^= p[i]; h *= 1099511628211ull; }
		return h;
	}

	std::string hex32(uint32_t v) { char b[16]; std::snprintf(b, sizeof b, "%08X", v); return b; }
	std::string hex64(uint64_t v) { char b[24]; std::snprintf(b, sizeof b, "%016llX", static_cast<unsigned long long>(v)); return b; }

	std::string escape(std::string const& s) {
		std::string o;
		for (unsigned char c : s) {
			if (c < 32 || c == '\\' || c >= 127) { char b[8]; std::snprintf(b, sizeof b, "\\x%02X", c); o += b; }
			else o.push_back(static_cast<char>(c));
		}
		return o;
	}
}

int main(int argc, char** argv) {
	if (argc < 2) {
		std::cerr << "usage: bsdump <file.zen> [--no-index] [--summary]\n";
		return 2;
	}
	bool no_index = false, summary = false;
	for (int i = 2; i < argc; ++i) {
		if (std::strcmp(argv[i], "--no-index") == 0) no_index = true;
		else if (std::strcmp(argv[i], "--summary") == 0) summary = true;
	}

	Reader r;
	{
		std::ifstream f(argv[1], std::ios::binary);
		if (!f) { std::cerr << "cannot open " << argv[1] << "\n"; return 2; }
		r.data.assign(std::istreambuf_iterator<char>(f), {});
	}

	try {
		// Text header: lines up to and including "END".
		std::vector<std::string> header;
		while (true) {
			auto l = r.line();
			header.push_back(l);
			if (l == "END") break;
			if (header.size() > 32) throw std::runtime_error("header too long");
		}
		bool binsafe = false;
		for (auto& h : header) if (h == "BIN_SAFE") binsafe = true;
		if (!binsafe) { std::cerr << "not a BIN_SAFE archive\n"; return 3; }

		uint32_t bs_version = r.u32();
		uint32_t object_count = r.u32();
		uint32_t hash_off = r.u32();
		size_t body = r.pos;

		// Hash table with entry keys.
		std::map<uint32_t, std::string> keys;
		r.pos = hash_off;
		uint32_t key_count = r.u32();
		for (uint32_t i = 0; i < key_count; ++i) {
			uint16_t len = r.u16();
			uint16_t idx = r.u16();
			(void) r.u32(); // hash value
			keys[idx] = r.str(len);
		}
		r.pos = body;

		std::ostringstream out;
		std::map<std::string, uint64_t> class_hist;
		std::map<std::string, uint64_t> type_hist;
		uint64_t objects = 0, entries = 0, refs = 0;
		int depth = 0;

		auto ind = [&] { return std::string(static_cast<size_t>(depth) * 2, ' '); };

		if (!summary) {
			for (auto& h : header) {
				if (h.rfind("date ", 0) == 0 || h.rfind("user ", 0) == 0) continue; // volatile
				out << "# " << h << "\n";
			}
			out << "# bs_version " << bs_version << "\n";
		}

		std::string pending_key;
		bool has_key = false;

		while (r.pos < hash_off) {
			uint8_t type = r.u8();
			if (type == 0x12) { // HASH -> key of next entry
				uint32_t k = r.u32();
				auto it = keys.find(k);
				pending_key = it == keys.end() ? ("#" + std::to_string(k)) : it->second;
				has_key = true;
				continue;
			}

			if (!has_key && type == 0x01) { // object begin / end marker
				uint16_t len = r.u16();
				auto s = r.str(len);
				if (s == "[]") {
					--depth;
					if (!summary) out << ind() << "[]\n";
					continue;
				}
				// "[name class version index]"
				std::string inner = s.substr(1, s.size() - 2);
				std::istringstream is(inner);
				std::string oname, cname, ver, idx;
				is >> oname >> cname >> ver >> idx;
				++objects;
				if (cname == "\xA7") ++refs; // reference marker
				class_hist[cname]++;
				if (!summary) {
					out << ind() << "[" << escape(oname) << " " << escape(cname) << " " << ver;
					if (!no_index) out << " " << idx;
					out << "]\n";
				}
				++depth;

				if (oname == "MeshAndBsp") {
					uint32_t bsp_ver = r.u32();
					uint32_t size = r.u32();
					size_t start = r.pos, end = r.pos + size;
					r.check(size);
					if (!summary) out << ind() << "RAW MeshAndBsp version=" << hex32(bsp_ver) << " size=" << size
					                  << " fnv64=" << hex64(fnv1a(&r.data[start], size)) << "\n";
					while (r.pos + 6 <= end) {
						uint16_t cid = r.u16();
						uint32_t clen = r.u32();
						if (r.pos + clen > end) { out << ind() << "  CHUNK " << std::hex << cid << std::dec << " len=" << clen << " OVERFLOW\n"; break; }
						if (!summary) out << ind() << "  CHUNK 0x" << std::hex << cid << std::dec << " len=" << clen
						                  << " fnv64=" << hex64(fnv1a(&r.data[r.pos], clen)) << "\n";
						class_hist["<chunk 0x" + hex32(cid).substr(4) + ">"]++;
						r.pos += clen;
					}
					r.pos = end;
				}
				continue;
			}

			// Typed entry.
			++entries;
			std::string v, tname;
			switch (type) {
			case 0x01: tname = "string"; { uint16_t n = r.u16(); v = escape(r.str(n)); } break;
			case 0x02: tname = "int"; v = std::to_string(static_cast<int32_t>(r.u32())); break;
			case 0x03: tname = "float"; v = hex32(r.u32()); break;
			case 0x04: tname = "byte"; v = std::to_string(r.u8()); break;
			case 0x05: tname = "word"; v = std::to_string(r.u16()); break;
			case 0x06: tname = "bool"; v = std::to_string(r.u32()); break;
			case 0x07: tname = "vec3"; v = hex32(r.u32()) + "," + hex32(r.u32()) + "," + hex32(r.u32()); break;
			case 0x08: tname = "color"; v = hex32(r.u32()); break;
			case 0x09:
			case 0x10: {
				tname = type == 0x09 ? "raw" : "rawFloat";
				uint16_t n = r.u16();
				r.check(n);
				v = "len=" + std::to_string(n) + " fnv64=" + hex64(fnv1a(&r.data[r.pos], n));
				r.pos += n;
			} break;
			case 0x11: tname = "enum"; v = std::to_string(r.u32()); break;
			default:
				throw std::runtime_error("unknown entry type " + std::to_string(type) + " at offset " + std::to_string(r.pos - 1));
			}
			type_hist[tname]++;
			if (!summary) out << ind() << escape(pending_key) << ":" << tname << "=" << v << "\n";
			has_key = false;
		}

		if (summary) {
			std::cout << "file " << argv[1] << "\n";
			std::cout << "bs_version " << bs_version << "\nheader_object_count " << object_count << "\n";
			std::cout << "objects_seen " << objects << "\nreferences " << refs << "\nentries " << entries
			          << "\nkeys " << key_count << "\nfinal_depth " << depth << "\n";
			for (auto& [k, n] : class_hist) std::cout << "class " << escape(k) << " " << n << "\n";
			for (auto& [k, n] : type_hist) std::cout << "type " << k << " " << n << "\n";
		} else {
			std::cout << out.str();
		}
		return depth == 0 ? 0 : 4;
	} catch (std::exception const& e) {
		std::cerr << "error: " << e.what() << "\n";
		return 1;
	}
}
