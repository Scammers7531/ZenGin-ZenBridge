#include <map>
#include <typeindex>
#include <typeinfo>
#include <unordered_map>
#include "offline/class_properties.hh"

#include "offline/world_session.hh"

#include "offline/errors.hh"

#include <zenkit/vobs/Camera.hh>
#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/Trigger.hh>
#include <zenkit/vobs/Zone.hh>

#include <array>
#include <cmath>
#include <functional>
#include <cstdint>
#include <limits>
#include <type_traits>

namespace zenbridge::offline {

using json = nlohmann::json;
using zenkit::VirtualObject;

namespace {

[[noreturn]] void bad(const std::string& name, const char* expected) {
	throw OfflineError("invalid_params", "niepoprawna wartość właściwości " + name,
	                   {{"property", name}, {"expected", expected}});
}

template <class T, class C, class M>
ClassProperty make(const char* owner, const char* name, M C::*member) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return json(static_cast<const T&>(o).*member); };
	std::string n = name;
	if constexpr (std::is_same_v<M, bool>) {
		p.kind = PropKind::Bool;
		p.set = [member, n](VirtualObject& o, const json& v) {
			if (!v.is_boolean()) bad(n, "boolean");
			static_cast<T&>(o).*member = v.get<bool>();
		};
	} else if constexpr (std::is_integral_v<M>) {
		p.kind = PropKind::Int;
		p.set = [member, n](VirtualObject& o, const json& v) {
			if (!v.is_number_integer()) bad(n, "integer");
			auto x = v.get<int64_t>();
			if (x < std::numeric_limits<M>::min() || x > std::numeric_limits<M>::max()) bad(n, "integer in range");
			static_cast<T&>(o).*member = static_cast<M>(x);
		};
	} else if constexpr (std::is_floating_point_v<M>) {
		p.kind = PropKind::Float;
		p.set = [member, n](VirtualObject& o, const json& v) {
			if (!v.is_number()) bad(n, "number");
			auto x = v.get<double>();
			if (!std::isfinite(x) || std::fabs(x) > 1.0e9) bad(n, "finite number");
			static_cast<T&>(o).*member = static_cast<M>(x);
		};
	} else {
		static_assert(std::is_same_v<M, std::string>);
		p.kind = PropKind::String;
		p.set = [member, n](VirtualObject& o, const json& v) {
			if (!v.is_string()) bad(n, "string");
			auto s = v.get<std::string>();
			if (s.size() > 1024) bad(n, "string up to 1024 bytes");
			for (unsigned char c : s) {
				if (c < 0x20 || c == 0x7f) bad(n, "string without control characters");
			}
			static_cast<T&>(o).*member = std::move(s);
		};
	}
	return p;
}

ClassProperty mover_enum(const char* name, uint32_t max_value, bool speed) {
	ClassProperty p;
	p.name = name;
	p.owner_class = "VMover";
	p.kind = PropKind::Int;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VMover*>(&o) != nullptr; };
	p.get = [speed](const VirtualObject& o) {
		auto const& m = static_cast<const zenkit::VMover&>(o);
		return json(static_cast<uint32_t>(speed ? static_cast<uint32_t>(m.speed_mode) : static_cast<uint32_t>(m.lerp_mode)));
	};
	std::string n = name;
	p.set = [speed, n, max_value](VirtualObject& o, const json& v) {
		if (!v.is_number_integer() || v.get<int64_t>() < 0 || v.get<int64_t>() > static_cast<int64_t>(max_value)) {
			bad(n, "integer in enum range");
		}
		auto& m = static_cast<zenkit::VMover&>(o);
		auto x = v.get<uint32_t>();
		if (speed) m.speed_mode = static_cast<zenkit::MoverSpeedType>(x);
		else m.lerp_mode = static_cast<zenkit::MoverLerpType>(x);
	};
	return p;
}

// Cele listy wyzwalaczy (zCTriggerList): tablica {"name": "<vobName>", "delay": <sekundy>}.
ClassProperty trigger_list_targets() {
	ClassProperty p;
	p.name = "targets";
	p.owner_class = "VTriggerList";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VTriggerList*>(&o) != nullptr; };
	p.get = [](const VirtualObject& o) {
		json arr = json::array();
		for (auto const& t : static_cast<const zenkit::VTriggerList&>(o).targets) arr.push_back({{"name", t.name}, {"delay", t.delay}});
		return arr;
	};
	p.set = [](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 1000) bad("targets", "array of up to 1000 {name, delay}");
		std::vector<zenkit::VTriggerList::Target> out;
		for (auto const& item : v) {
			if (!item.is_object() || !item.contains("name") || !item["name"].is_string()) bad("targets", "objects with a string name");
			zenkit::VTriggerList::Target t;
			t.name = item["name"].get<std::string>();
			for (unsigned char c : t.name) if (c < 0x20 || c == 0x7f) bad("targets", "names without control characters");
			if (item.contains("delay")) {
				if (!item["delay"].is_number()) bad("targets", "numeric delay");
				t.delay = item["delay"].get<float>();
				if (!std::isfinite(t.delay) || t.delay < 0) bad("targets", "delay >= 0");
			}
			out.push_back(std::move(t));
		}
		static_cast<zenkit::VTriggerList&>(o).targets = std::move(out);
	};
	return p;
}

// Klatki kluczowe movera: tablica {"position":[x,y,z], "rotation":[x,y,z,w]} (kwaternion).
ClassProperty mover_keyframes() {
	ClassProperty p;
	p.name = "keyframes";
	p.owner_class = "VMover";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VMover*>(&o) != nullptr; };
	p.get = [](const VirtualObject& o) {
		json arr = json::array();
		for (auto const& k : static_cast<const zenkit::VMover&>(o).keyframes) {
			arr.push_back({{"position", json::array({k.position.x, k.position.y, k.position.z})},
			               {"rotation", json::array({k.rotation.x, k.rotation.y, k.rotation.z, k.rotation.w})}});
		}
		return arr;
	};
	p.set = [](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 1000) bad("keyframes", "array of up to 1000 {position[3], rotation[4]}");
		std::vector<zenkit::AnimationSample> out;
		for (auto const& k : v) {
			if (!k.is_object() || !k.contains("position") || !k.contains("rotation")) bad("keyframes", "objects with position and rotation");
			auto const& pos = k["position"];
			auto const& rot = k["rotation"];
			if (!pos.is_array() || pos.size() != 3 || !rot.is_array() || rot.size() != 4) bad("keyframes", "position[3], rotation[4]");
			float f[7];
			for (int i = 0; i < 3; ++i) {
				if (!pos[i].is_number()) bad("keyframes", "numbers");
				f[i] = pos[i].get<float>();
			}
			for (int i = 0; i < 4; ++i) {
				if (!rot[i].is_number()) bad("keyframes", "numbers");
				f[3 + i] = rot[i].get<float>();
			}
			for (float x : f) if (!std::isfinite(x) || std::fabs(x) > 1.0e9f) bad("keyframes", "finite numbers");
			out.push_back(zenkit::AnimationSample {{f[0], f[1], f[2]}, zenkit::Quat {f[6], f[3], f[4], f[5]}});
		}
		static_cast<zenkit::VMover&>(o).keyframes = std::move(out);
	};
	return p;
}

// ZEN zapisuje flagi wyzwalacza jako surowe bajty `flags` i `filterFlags` (Trigger.cc), a nie z pól logicznych. Ustawienie samego pola
// logicznego znikałoby przy zapisie (weryfikacja zgłaszała różnicę), więc setter aktualizuje też bit w bajcie.
// Pola zapisywane tylko w zapisie gry (ZenKit: VItem::save przy is_save_game): plik świata ich nie zawiera,
// więc niezerowa wartość nie przetrwałaby zapisu i blokowała zapis całego świata (N12). Dopuszczamy tylko 0.
template <class T, class C, class M>
ClassProperty make_save_game_only(const char* owner, const char* name, M C::*member) {
	ClassProperty p = make<T, C, M>(owner, name, member);
	auto inner = p.set;
	std::string n = name;
	p.set = [inner, n](VirtualObject& o, const json& v) {
		if (v.is_number() && v.get<double>() != 0.0) {
			throw OfflineError("invalid_params", "pole istnieje tylko w zapisie gry; plik świata go nie przechowuje (wartość musi wynosić 0)",
			                   {{"property", n}, {"value", v}});
		}
		inner(o, v);
	};
	return p;
}

ClassProperty make_trigger_flag(const char* name, bool zenkit::VTrigger::*member, std::uint8_t zenkit::VTrigger::*raw, int bit) {
	ClassProperty p;
	p.name = name;
	p.owner_class = "VTrigger";
	p.kind = PropKind::Bool;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VTrigger*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return json(static_cast<const zenkit::VTrigger&>(o).*member); };
	std::string n = name;
	p.set = [member, raw, bit, n](VirtualObject& o, const json& v) {
		if (!v.is_boolean()) bad(n, "boolean");
		auto& t = static_cast<zenkit::VTrigger&>(o);
		const bool on = v.get<bool>();
		t.*member = on;
		const auto mask = static_cast<std::uint8_t>(1u << bit);
		t.*raw = on ? static_cast<std::uint8_t>(t.*raw | mask) : static_cast<std::uint8_t>(t.*raw & ~mask);
	};
	return p;
}

template <class T, class E, class C, class M>
ClassProperty make_enum(const char* owner, const char* name, M C::*member, std::int32_t max_value, std::int32_t min_value = 0) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.kind = PropKind::Int;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return json(static_cast<std::int32_t>(static_cast<const T&>(o).*member)); };
	std::string n = name;
	p.set = [member, n, max_value, min_value](VirtualObject& o, const json& v) {
		if (!v.is_number_integer() || v.get<int64_t>() < min_value || v.get<int64_t>() > static_cast<int64_t>(max_value)) bad(n, "integer in enum range");
		static_cast<T&>(o).*member = static_cast<E>(v.get<std::int32_t>());
	};
	return p;
}

json color_json(const zenkit::Color& c) {
	return json::array({c.r, c.g, c.b, c.a});
}
zenkit::Color color_from(const json& v, const std::string& n) {
	if (!v.is_array() || v.size() != 4) bad(n, "color [r,g,b,a] 0..255");
	unsigned char c[4];
	for (int i = 0; i < 4; ++i) {
		if (!v[i].is_number_integer() || v[i].get<int64_t>() < 0 || v[i].get<int64_t>() > 255) bad(n, "color [r,g,b,a] 0..255");
		c[i] = static_cast<unsigned char>(v[i].get<int64_t>());
	}
	return zenkit::Color {c[0], c[1], c[2], c[3]};
}

ClassProperty light_color() {
	ClassProperty p;
	p.name = "color";
	p.owner_class = "VLight";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VLight*>(&o) != nullptr; };
	p.get = [](const VirtualObject& o) { return color_json(static_cast<const zenkit::VLight&>(o).color); };
	p.set = [](VirtualObject& o, const json& v) { static_cast<zenkit::VLight&>(o).color = color_from(v, "color"); };
	return p;
}

ClassProperty light_color_list() {
	ClassProperty p;
	p.name = "color_animation_list";
	p.owner_class = "VLight";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VLight*>(&o) != nullptr; };
	p.get = [](const VirtualObject& o) {
		json a = json::array();
		for (auto const& c : static_cast<const zenkit::VLight&>(o).color_animation_list) a.push_back(color_json(c));
		return a;
	};
	p.set = [](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 256) bad("color_animation_list", "array of up to 256 colors [r,g,b,a]");
		std::vector<zenkit::Color> out;
		for (auto const& c : v) out.push_back(color_from(c, "color_animation_list"));
		static_cast<zenkit::VLight&>(o).color_animation_list = std::move(out);
	};
	return p;
}

template <class T, class C>
ClassProperty make_color(const char* owner, const char* name, zenkit::Color C::*member) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return color_json(static_cast<const T&>(o).*member); };
	std::string n = name;
	p.set = [member, n](VirtualObject& o, const json& v) { static_cast<T&>(o).*member = color_from(v, n); };
	return p;
}

template <class T, class C>
ClassProperty make_vec3(const char* owner, const char* name, zenkit::Vec3 C::*member) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) {
		auto const& v = static_cast<const T&>(o).*member;
		return json::array({v.x, v.y, v.z});
	};
	std::string n = name;
	p.set = [member, n](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() != 3) bad(n, "array of 3 finite numbers");
		float f[3];
		for (int i = 0; i < 3; ++i) {
			if (!v[i].is_number() || !std::isfinite(v[i].get<double>()) || std::fabs(v[i].get<double>()) > 1.0e9) bad(n, "array of 3 finite numbers");
			f[i] = v[i].get<float>();
		}
		static_cast<T&>(o).*member = zenkit::Vec3 {f[0], f[1], f[2]};
	};
	return p;
}

template <class T, class C>
ClassProperty make_string_list(const char* owner, const char* name, std::vector<std::string> C::*member) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return json(static_cast<const T&>(o).*member); };
	std::string n = name;
	p.set = [member, n](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 1024) bad(n, "array of up to 1024 strings");
		std::vector<std::string> out;
		for (auto const& x : v) {
			if (!x.is_string() || x.get<std::string>().size() > 256) bad(n, "array of strings up to 256 bytes");
			for (unsigned char c : x.get<std::string>()) if (c < 0x20 || c == 0x7f) bad(n, "strings without control characters");
			out.push_back(x.get<std::string>());
		}
		static_cast<T&>(o).*member = std::move(out);
	};
	return p;
}

ClassProperty light_range_scale() {
	ClassProperty p;
	p.name = "range_animation_scale";
	p.owner_class = "VLight";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VLight*>(&o) != nullptr; };
	p.get = [](const VirtualObject& o) { return json(static_cast<const zenkit::VLight&>(o).range_animation_scale); };
	p.set = [](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 256) bad("range_animation_scale", "array of up to 256 numbers");
		std::vector<float> out;
		for (auto const& x : v) {
			if (!x.is_number() || !std::isfinite(x.get<double>()) || std::fabs(x.get<double>()) > 1.0e6) bad("range_animation_scale", "finite numbers");
			out.push_back(x.get<float>());
		}
		static_cast<zenkit::VLight&>(o).range_animation_scale = std::move(out);
	};
	return p;
}

json mat3_flat(const zenkit::Mat3& m) {
	json a = json::array();
	for (int c = 0; c < 3; ++c) for (int r = 0; r < 3; ++r) a.push_back(m.columns[c][r]);
	return a;
}

json frame_json(const zenkit::VCameraTrajectoryFrame& f) {
	json pose = json::array();
	for (int c = 0; c < 4; ++c) for (int r = 0; r < 4; ++r) pose.push_back(f.original_pose.columns[c][r]);
	return json {{"position", json::array({f.position.x, f.position.y, f.position.z})}, {"rotation", mat3_flat(f.rotation)},
	             {"time", f.time}, {"roll_angle", f.roll_angle}, {"fov_scale", f.fov_scale},
	             {"motion_type", static_cast<std::uint32_t>(f.motion_type)}, {"motion_type_fov", static_cast<std::uint32_t>(f.motion_type_fov)},
	             {"motion_type_roll", static_cast<std::uint32_t>(f.motion_type_roll)},
	             {"motion_type_time_scale", static_cast<std::uint32_t>(f.motion_type_time_scale)},
	             {"tension", f.tension}, {"bias", f.cam_bias}, {"continuity", f.continuity}, {"time_scale", f.time_scale},
	             {"time_fixed", f.time_fixed}, {"original_pose", pose}};
}

float num_field(const json& o, const char* key, float def, const std::string& n) {
	if (!o.contains(key)) return def;
	if (!o[key].is_number() || !std::isfinite(o[key].get<double>()) || std::fabs(o[key].get<double>()) > 1.0e9) bad(n, "finite numbers in frame fields");
	return o[key].get<float>();
}
std::uint32_t enum_field(const json& o, const char* key, const std::string& n) {
	if (!o.contains(key)) return 0;
	if (!o[key].is_number_integer() || o[key].get<int64_t>() < 0 || o[key].get<int64_t>() > 6) bad(n, "motion type 0..6");
	return o[key].get<std::uint32_t>();
}

std::shared_ptr<zenkit::VCameraTrajectoryFrame> frame_from(const json& o, const std::string& n) {
	if (!o.is_object() || !o.contains("position")) bad(n, "frame objects with position [x,y,z]");
	auto f = std::make_shared<zenkit::VCameraTrajectoryFrame>();
	f->type = zenkit::VirtualObjectType::zCCamTrj_KeyFrame;
	auto const& pos = o["position"];
	if (!pos.is_array() || pos.size() != 3) bad(n, "position [x,y,z]");
	float pv[3];
	for (int i = 0; i < 3; ++i) {
		if (!pos[i].is_number() || !std::isfinite(pos[i].get<double>()) || std::fabs(pos[i].get<double>()) > 1.0e9) bad(n, "finite position");
		pv[i] = pos[i].get<float>();
	}
	f->position = zenkit::Vec3(pv[0], pv[1], pv[2]);
	f->rotation = zenkit::Mat3(zenkit::Vec3(1, 0, 0), zenkit::Vec3(0, 1, 0), zenkit::Vec3(0, 0, 1));
	if (o.contains("rotation")) {
		auto const& r = o["rotation"];
		if (!r.is_array() || r.size() != 9) bad(n, "rotation: 9 numbers (column-major as returned)");
		for (int c = 0; c < 3; ++c) for (int rr = 0; rr < 3; ++rr) {
			if (!r[c * 3 + rr].is_number() || !std::isfinite(r[c * 3 + rr].get<double>())) bad(n, "finite rotation");
			f->rotation.columns[c][rr] = r[c * 3 + rr].get<float>();
		}
	}
	f->time = num_field(o, "time", 0.0f, n);
	f->roll_angle = num_field(o, "roll_angle", 0.0f, n);
	f->fov_scale = num_field(o, "fov_scale", 1.0f, n);
	f->motion_type = static_cast<zenkit::CameraMotion>(enum_field(o, "motion_type", n));
	f->motion_type_fov = static_cast<zenkit::CameraMotion>(enum_field(o, "motion_type_fov", n));
	f->motion_type_roll = static_cast<zenkit::CameraMotion>(enum_field(o, "motion_type_roll", n));
	f->motion_type_time_scale = static_cast<zenkit::CameraMotion>(enum_field(o, "motion_type_time_scale", n));
	f->tension = num_field(o, "tension", 0.0f, n);
	f->cam_bias = num_field(o, "bias", 0.0f, n);
	f->continuity = num_field(o, "continuity", 0.0f, n);
	f->time_scale = num_field(o, "time_scale", 1.0f, n);
	f->time_fixed = o.contains("time_fixed") && o["time_fixed"].is_boolean() && o["time_fixed"].get<bool>();
	if (o.contains("original_pose")) {
		auto const& m = o["original_pose"];
		if (!m.is_array() || m.size() != 16) bad(n, "original_pose: 16 numbers");
		for (int c = 0; c < 4; ++c) for (int r = 0; r < 4; ++r) {
			if (!m[c * 4 + r].is_number() || !std::isfinite(m[c * 4 + r].get<double>())) bad(n, "finite original_pose");
			f->original_pose.columns[c][r] = m[c * 4 + r].get<float>();
		}
	} else {
		// Hipoteza: originalPose to macierz położenia klatki w chwili utworzenia (obrót + przesunięcie).
		for (int c = 0; c < 3; ++c) for (int r = 0; r < 3; ++r) f->original_pose.columns[c][r] = f->rotation.columns[c][r];
		f->original_pose.columns[3] = zenkit::Vec4(f->position.x, f->position.y, f->position.z, 1.0f);
		f->original_pose.columns[0][3] = f->original_pose.columns[1][3] = f->original_pose.columns[2][3] = 0.0f;
	}
	return f;
}

ClassProperty camera_frames(const char* name, bool target) {
	ClassProperty p;
	p.name = name;
	p.owner_class = "VCutsceneCamera";
	p.kind = PropKind::Json;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const zenkit::VCutsceneCamera*>(&o) != nullptr; };
	p.get = [target](const VirtualObject& o) {
		auto const& c = static_cast<const zenkit::VCutsceneCamera&>(o);
		json arr = json::array();
		for (auto const& f : target ? c.target_frames : c.trajectory_frames) {
			if (f) arr.push_back(frame_json(*f));
		}
		return arr;
	};
	std::string n = name;
	p.set = [target, n](VirtualObject& o, const json& v) {
		if (!v.is_array() || v.size() > 1000) bad(n, "array of up to 1000 frame objects");
		std::vector<std::shared_ptr<zenkit::VCameraTrajectoryFrame>> out;
		for (auto const& e : v) out.push_back(frame_from(e, n));
		auto& c = static_cast<zenkit::VCutsceneCamera&>(o);
		(target ? c.target_frames : c.trajectory_frames) = std::move(out);
		(target ? c.target_count : c.position_count) = static_cast<std::int32_t>((target ? c.target_frames : c.trajectory_frames).size());
	};
	return p;
}

#define ZB_P(T, field) make<zenkit::T>(#T, #field, &zenkit::T::field)
#define ZB_PN(T, field, exposed) make<zenkit::T>(#T, exposed, &zenkit::T::field)

// G-03: pola dekalu (zCDecal) leżą w wizualizacji VOba (ZenKit VisualDecal), nie w samym VObie.
const zenkit::VisualDecal* decal_of(const VirtualObject& o) { return dynamic_cast<const zenkit::VisualDecal*>(o.visual.get()); }
zenkit::VisualDecal* decal_of_mut(VirtualObject& o) { return dynamic_cast<zenkit::VisualDecal*>(o.visual.get()); }

std::array<float, 2> decal_vec2(const json& v, const std::string& name, bool non_negative) {
	if (!v.is_array() || v.size() != 2) bad(name, "[x, y]");
	std::array<float, 2> out {};
	for (std::size_t i = 0; i < 2; ++i) {
		if (!v[i].is_number()) bad(name, "[x, y] liczby");
		const auto x = v[i].get<double>();
		if (!std::isfinite(x) || std::fabs(x) > 1.0e9 || (non_negative && x < 0.0)) bad(name, non_negative ? "[x, y] nieujemne" : "[x, y] skończone");
		out[i] = static_cast<float>(x);
	}
	return out;
}

// Właściwość dekalu: dostępna tylko dla VOba z wizualizacją zCDecal; zapis walidowany.
ClassProperty decal_property(const char* name, PropKind kind, std::function<json(const zenkit::VisualDecal&)> get,
                             std::function<void(zenkit::VisualDecal&, const json&)> set) {
	ClassProperty p;
	p.name = name;
	p.kind = kind;
	p.owner_class = "VirtualObject";
	p.applies = [](const VirtualObject& o) { return decal_of(o) != nullptr; };
	p.get = [get](const VirtualObject& o) { return get(*decal_of(o)); };
	const std::string n = name;
	p.set = [set, n](VirtualObject& o, const json& v) {
		auto* d = decal_of_mut(o);
		if (!d) throw OfflineError("invalid_params", "VOb nie ma wizualizacji dekalu (zCDecal)", {{"property", n}});
		set(*d, v);
	};
	return p;
}

// ZB-14: tekst w polach klas zapisujemy tak samo jak nazwy, w CP1250; inaczej np. cel triggera nie trafi w grze w obiekt o tej nazwie.
std::vector<ClassProperty> with_engine_text(std::vector<ClassProperty> all) {
	for (auto& p : all) {
		if (p.kind != PropKind::String && p.kind != PropKind::Json) continue;
		p.set = [set = std::move(p.set)](VirtualObject& o, const json& v) { set(o, text_in_engine_bytes(v)); };
	}
	return all;
}

const std::vector<ClassProperty>& registry() {
	static const std::vector<ClassProperty> all = with_engine_text({
	    // Pola wspólne dla każdego VOba (zCVob); ZenKit zapisuje je w każdym VObie (G-03).
	    ZB_P(VirtualObject, far_clip_scale),
	    ZB_P(VirtualObject, bias),
	    ZB_P(VirtualObject, ambient),
	    ZB_P(VirtualObject, anim_strength),
	    make_enum<zenkit::VirtualObject, zenkit::SpriteAlignment>("VirtualObject", "sprite_camera_facing_mode", &zenkit::VirtualObject::sprite_camera_facing_mode, 2, -2), // silnik zapisuje to dwubitowe pole ze znakiem: -2 to FULL
	    make_enum<zenkit::VirtualObject, zenkit::AnimationType>("VirtualObject", "anim_mode", &zenkit::VirtualObject::anim_mode, 2),
	    make_enum<zenkit::VirtualObject, zenkit::ShadowType>("VirtualObject", "dynamic_shadows", &zenkit::VirtualObject::dynamic_shadows, 1),
	    ZB_P(VLight, range),
	    ZB_P(VLight, is_static),
	    ZB_P(VLight, cone_angle),
	    ZB_P(VLight, on),
	    ZB_P(VLight, preset),
	    ZB_P(VLight, lensflare_fx),
	    ZB_P(VLight, range_animation_fps),
	    ZB_P(VLight, range_animation_smooth),
	    ZB_P(VLight, color_animation_fps),
	    ZB_P(VLight, color_animation_smooth),
	    ZB_P(VLight, can_move),
	    make_enum<zenkit::VLight, zenkit::LightType>("VLight", "light_type", &zenkit::VLight::light_type, 3),
	    make_enum<zenkit::VLight, zenkit::LightQuality>("VLight", "quality", &zenkit::VLight::quality, 2),
	    light_color(),
	    light_color_list(),
	    light_range_scale(),

	    ZB_P(VCutsceneCamera, ignore_for_vob_rotation),
	    ZB_P(VCutsceneCamera, ignore_for_vob_rotation_target),
	    ZB_P(VCutsceneCamera, adapt),
	    ZB_P(VCutsceneCamera, ease_first),
	    ZB_P(VCutsceneCamera, ease_last),
	    ZB_P(VCutsceneCamera, total_duration),
	    ZB_P(VCutsceneCamera, auto_focus_vob),
	    ZB_P(VCutsceneCamera, auto_player_movable),
	    ZB_P(VCutsceneCamera, auto_untrigger_last),
	    ZB_P(VCutsceneCamera, auto_untrigger_last_delay),
	    make_enum<zenkit::VCutsceneCamera, zenkit::CameraCoordinateReference>("VCutsceneCamera", "trajectory_for", &zenkit::VCutsceneCamera::trajectory_for, 1),
	    make_enum<zenkit::VCutsceneCamera, zenkit::CameraCoordinateReference>("VCutsceneCamera", "target_trajectory_for", &zenkit::VCutsceneCamera::target_trajectory_for, 1),
	    make_enum<zenkit::VCutsceneCamera, zenkit::CameraLoop>("VCutsceneCamera", "loop_mode", &zenkit::VCutsceneCamera::loop_mode, 2),
	    make_enum<zenkit::VCutsceneCamera, zenkit::CameraLerpType>("VCutsceneCamera", "lerp_mode", &zenkit::VCutsceneCamera::lerp_mode, 3),
	    camera_frames("position_frames", false),
	    camera_frames("target_frames", true),

	    ZB_P(VSound, volume),
	    ZB_P(VSound, random_delay),
	    ZB_P(VSound, random_delay_var),
	    ZB_P(VSound, initially_playing),
	    ZB_P(VSound, ambient3d),
	    ZB_P(VSound, obstruction),
	    ZB_P(VSound, cone_angle),
	    ZB_P(VSound, radius),
	    ZB_P(VSound, sound_name),
	    ZB_P(VSoundDaytime, start_time),
	    ZB_P(VSoundDaytime, end_time),
	    ZB_P(VSoundDaytime, sound_name2),

	    ZB_P(VItem, instance),
	    make_save_game_only<zenkit::VItem>("VItem", "amount", &zenkit::VItem::s_amount),
	    make_save_game_only<zenkit::VItem>("VItem", "flags", &zenkit::VItem::s_flags),

	    ZB_P(VMessageFilter, target),
	    make_enum<zenkit::VMessageFilter, zenkit::MessageFilterAction>("VMessageFilter", "on_trigger", &zenkit::VMessageFilter::on_trigger, 5),
	    make_enum<zenkit::VMessageFilter, zenkit::MessageFilterAction>("VMessageFilter", "on_untrigger", &zenkit::VMessageFilter::on_untrigger, 5),
	    make_string_list<zenkit::VCodeMaster>("VCodeMaster", "slaves", &zenkit::VCodeMaster::slaves),
	    make_enum<zenkit::VMoverController, zenkit::MoverMessageType>("VMoverController", "message", &zenkit::VMoverController::message, 3),
	    ZB_P(VMoverController, key),
	    make_vec3<zenkit::VEarthquake>("VEarthquake", "amplitude", &zenkit::VEarthquake::amplitude),
	    make_color<zenkit::VZoneFog>("VZoneFog", "color", &zenkit::VZoneFog::color),
	    make_enum<zenkit::VTouchDamage, zenkit::TouchCollisionType>("VTouchDamage", "collision", &zenkit::VTouchDamage::collision, 2),
	    make_vec3<zenkit::VNpc>("VNpc", "model_scale", &zenkit::VNpc::model_scale),
	    ZB_P(VNpc, flags),
	    ZB_P(VNpc, guild),
	    ZB_P(VNpc, guild_true),
	    ZB_P(VNpc, level),
	    ZB_P(VNpc, xp),
	    ZB_P(VNpc, xp_next_level),
	    ZB_P(VNpc, lp),
	    ZB_P(VNpc, fight_tactic),
	    ZB_P(VNpc, fight_mode),
	    ZB_P(VNpc, wounded),
	    ZB_P(VNpc, mad),
	    ZB_P(VNpc, mad_time),
	    ZB_P(VNpc, player),
	    ZB_P(VNpc, start_ai_state),
	    ZB_P(VNpc, script_waypoint),
	    ZB_P(VNpc, attitude),
	    ZB_P(VNpc, attitude_temp),
	    ZB_P(VNpc, name_nr),
	    ZB_P(VNpc, move_lock),
	    ZB_P(VNpc, respawn),
	    ZB_P(VNpc, respawn_time),
	    make_string_list<zenkit::VNpc>("VNpc", "overlays", &zenkit::VNpc::overlays),
	    ZB_P(VCodeMaster, target),
	    ZB_P(VCodeMaster, ordered),
	    ZB_P(VCodeMaster, first_false_is_failure),
	    ZB_P(VCodeMaster, failure_target),
	    ZB_P(VCodeMaster, untriggered_cancels),

	    ZB_P(VTrigger, target),
	    make_trigger_flag("start_enabled", &zenkit::VTrigger::start_enabled, &zenkit::VTrigger::flags, 0),
	    make_trigger_flag("send_untrigger", &zenkit::VTrigger::send_untrigger, &zenkit::VTrigger::flags, 2),
	    make_trigger_flag("react_to_on_trigger", &zenkit::VTrigger::react_to_on_trigger, &zenkit::VTrigger::filter_flags, 0),
	    make_trigger_flag("react_to_on_touch", &zenkit::VTrigger::react_to_on_touch, &zenkit::VTrigger::filter_flags, 1),
	    make_trigger_flag("react_to_on_damage", &zenkit::VTrigger::react_to_on_damage, &zenkit::VTrigger::filter_flags, 2),
	    make_trigger_flag("respond_to_object", &zenkit::VTrigger::respond_to_object, &zenkit::VTrigger::filter_flags, 3),
	    make_trigger_flag("respond_to_pc", &zenkit::VTrigger::respond_to_pc, &zenkit::VTrigger::filter_flags, 4),
	    make_trigger_flag("respond_to_npc", &zenkit::VTrigger::respond_to_npc, &zenkit::VTrigger::filter_flags, 5),
	    ZB_P(VTrigger, vob_target),
	    ZB_P(VTrigger, max_activation_count),
	    ZB_P(VTrigger, retrigger_delay_sec),
	    ZB_P(VTrigger, damage_threshold),
	    ZB_P(VTrigger, fire_delay_sec),
	    ZB_P(VTriggerScript, function),
	    ZB_P(VTriggerChangeLevel, level_name),
	    ZB_P(VTriggerChangeLevel, start_vob),

	    ZB_PN(VMovableObject, name, "mob_name"),
	    ZB_P(VMovableObject, hp),
	    ZB_P(VMovableObject, damage),
	    ZB_P(VMovableObject, movable),
	    ZB_P(VMovableObject, takable),
	    ZB_P(VMovableObject, focus_override),
	    // Dźwięk uderzenia: 0 drewno, 1 kamień, 2 metal, 3 skóra, 4 glina, 5 szkło.
	    make_enum<zenkit::VMovableObject, zenkit::SoundMaterialType>("VMovableObject", "sound_material", &zenkit::VMovableObject::material, 5),
	    ZB_P(VMovableObject, visual_destroyed),
	    ZB_P(VMovableObject, owner),
	    ZB_P(VMovableObject, owner_guild),
	    ZB_P(VMovableObject, destroyed),
	    ZB_PN(VInteractiveObject, state_count, "state_count"),
	    ZB_PN(VInteractiveObject, target, "mob_target"),
	    ZB_P(VInteractiveObject, item),
	    ZB_P(VInteractiveObject, condition_function),
	    ZB_P(VInteractiveObject, on_state_change_function),
	    ZB_P(VInteractiveObject, rewind),
	    ZB_PN(VContainer, locked, "locked"),
	    ZB_PN(VContainer, key, "key"),
	    ZB_PN(VContainer, pick_string, "pick_string"),
	    ZB_P(VContainer, contents),
	    ZB_PN(VDoor, locked, "locked"),
	    ZB_PN(VDoor, key, "key"),
	    ZB_PN(VDoor, pick_string, "pick_string"),
	    ZB_P(VFire, slot),
	    ZB_P(VFire, vob_tree),

	    ZB_PN(VZoneMusic, enabled, "enabled"),
	    ZB_PN(VZoneMusic, priority, "priority"),
	    ZB_P(VZoneMusic, ellipsoid),
	    ZB_P(VZoneMusic, reverb),
	    ZB_PN(VZoneMusic, volume, "volume"),
	    ZB_PN(VZoneMusic, loop, "loop"),
	    ZB_P(VZoneFog, range_center),
	    ZB_PN(VZoneFog, inner_range_percentage, "inner_range_percentage"),
	    ZB_P(VZoneFog, fade_out_sky),
	    ZB_P(VZoneFog, override_color),
	    ZB_P(VZoneFarPlane, vob_far_plane_z),
	    ZB_P(VAnimate, start_on),
	    ZB_P(VTouchDamage, damage),
	    ZB_P(VTouchDamage, barrier),
	    ZB_P(VTouchDamage, blunt),
	    ZB_P(VTouchDamage, edge),
	    ZB_P(VTouchDamage, fire),
	    ZB_P(VTouchDamage, fly),
	    ZB_P(VTouchDamage, magic),
	    ZB_P(VTouchDamage, point),
	    ZB_P(VTouchDamage, fall),
	    ZB_P(VTouchDamage, repeat_delay_sec),
	    ZB_P(VTouchDamage, volume_scale),
	    ZB_P(VEarthquake, radius),
	    ZB_P(VEarthquake, duration),
	    ZB_P(VMover, touch_blocker_damage),
	    ZB_P(VMover, stay_open_time_sec),
	    ZB_P(VMover, locked),
	    ZB_P(VMover, auto_link),
	    ZB_P(VMover, auto_rotate),
	    ZB_P(VMover, speed),
	    ZB_P(VMover, sfx_open_start),
	    ZB_P(VMover, sfx_open_end),
	    ZB_P(VMover, sfx_transitioning),
	    ZB_P(VMover, sfx_close_start),
	    ZB_P(VMover, sfx_close_end),
	    ZB_P(VMover, sfx_lock),
	    ZB_P(VMover, sfx_unlock),
	    ZB_P(VMover, sfx_use_locked),
	    ZB_P(VTriggerWorldStart, target),
	    ZB_P(VTriggerWorldStart, fire_once),
	    ZB_P(VTriggerUntouch, target),
	    ZB_P(VMoverController, target),
	    ZB_P(VParticleEffectController, pfx_name),
	    ZB_P(VParticleEffectController, kill_when_done),
	    ZB_P(VParticleEffectController, initially_running),
	    ZB_P(VLensFlare, fx),
	    ZB_P(VNpc, npc_instance),
	    ZB_P(VNpc, model_fatness),
	    ZB_PN(VZoneFarPlane, inner_range_percentage, "inner_range_percentage"),
	    mover_enum("lerp_mode", 1, false),
	    mover_enum("speed_mode", 6, true),
	    mover_keyframes(),
	    // Zachowanie movera: 0 przełącznik, 1 sterowany wyzwalaczem (otwarcie/zamknięcie), 2 otwarcie na stay_open_time_sec, 3 pętla.
	    make_enum<zenkit::VMover, zenkit::MoverBehavior>("VMover", "behavior", &zenkit::VMover::behavior, 3),
	    // Dźwięk: tryb 0 pętla, 1 jednorazowo, 2 losowo; kształt strefy 0 kula, 1 elipsoida.
	    make_enum<zenkit::VSound, zenkit::SoundMode>("VSound", "mode", &zenkit::VSound::mode, 2),
	    make_enum<zenkit::VSound, zenkit::SoundTriggerVolumeType>("VSound", "volume_type", &zenkit::VSound::volume_type, 1),
	    // Lista wyzwalaczy: tryb 0 wszystkie, 1 kolejny, 2 losowy; cele z opóźnieniami.
	    make_enum<zenkit::VTriggerList, zenkit::TriggerBatchMode>("VTriggerList", "mode", &zenkit::VTriggerList::mode, 2),
	    trigger_list_targets(),
	    // G-03: pola dekalu (ZenKit VisualDecal); zakresy zgodne z zapisem ZenKit.
	    decal_property("decal_dimension", PropKind::Json,
	                   [](const zenkit::VisualDecal& d) { return json::array({d.dimension.x, d.dimension.y}); },
	                   [](zenkit::VisualDecal& d, const json& v) { auto xy = decal_vec2(v, "decal_dimension", true); d.dimension = zenkit::Vec2(xy[0], xy[1]); }),
	    decal_property("decal_offset", PropKind::Json,
	                   [](const zenkit::VisualDecal& d) { return json::array({d.offset.x, d.offset.y}); },
	                   [](zenkit::VisualDecal& d, const json& v) { auto xy = decal_vec2(v, "decal_offset", false); d.offset = zenkit::Vec2(xy[0], xy[1]); }),
	    decal_property("decal_two_sided", PropKind::Bool,
	                   [](const zenkit::VisualDecal& d) { return json(d.two_sided); },
	                   [](zenkit::VisualDecal& d, const json& v) { if (!v.is_boolean()) bad("decal_two_sided", "boolean"); d.two_sided = v.get<bool>(); }),
	    decal_property("decal_ignore_daylight", PropKind::Bool,
	                   [](const zenkit::VisualDecal& d) { return json(d.ignore_daylight); },
	                   [](zenkit::VisualDecal& d, const json& v) { if (!v.is_boolean()) bad("decal_ignore_daylight", "boolean"); d.ignore_daylight = v.get<bool>(); }),
	    decal_property("decal_alpha_weight", PropKind::Int,
	                   [](const zenkit::VisualDecal& d) { return json(static_cast<int>(d.alpha_weight)); },
	                   [](zenkit::VisualDecal& d, const json& v) {
		                   if (!v.is_number_integer() || v.get<int64_t>() < 0 || v.get<int64_t>() > 255) bad("decal_alpha_weight", "liczba całkowita 0..255");
		                   d.alpha_weight = static_cast<std::uint8_t>(v.get<int64_t>());
	                   }),
	    decal_property("decal_tex_ani_fps", PropKind::Float,
	                   [](const zenkit::VisualDecal& d) { return json(d.texture_anim_fps); },
	                   [](zenkit::VisualDecal& d, const json& v) {
		                   if (!v.is_number()) bad("decal_tex_ani_fps", "number");
		                   const auto x = v.get<double>();
		                   if (!std::isfinite(x) || x < 0.0 || x > 1.0e6) bad("decal_tex_ani_fps", "liczba nieujemna");
		                   d.texture_anim_fps = static_cast<float>(x);
	                   }),
	    decal_property("decal_alpha_func", PropKind::Int,
	                   [](const zenkit::VisualDecal& d) { return json(static_cast<int>(d.alpha_func)); },
	                   [](zenkit::VisualDecal& d, const json& v) {
		                   if (!v.is_number_integer() || v.get<int64_t>() < 0 || v.get<int64_t>() > 6) bad("decal_alpha_func", "0..6 (AlphaFunction)");
		                   d.alpha_func = static_cast<zenkit::AlphaFunction>(v.get<int64_t>());
	                   }),
	});
	return all;
}

} // namespace

const char* prop_kind_name(PropKind kind) {
	switch (kind) {
	case PropKind::Bool: return "boolean";
	case PropKind::Int: return "integer";
	case PropKind::Float: return "number";
	case PropKind::String: return "string";
	case PropKind::Json: return "array/object";
	}
	return "unknown";
}

namespace {
// Wszystkie predykaty `applies` zależą wyłącznie od dynamicznego typu obiektu (dynamic_cast na klasę),
// więc listę właściwości można zapamiętać per typ (istotne przy dziesiątkach tysięcy obiektów).
const std::vector<const ClassProperty*>& applicable_for(const VirtualObject& obj) {
	// Klucz: klasa C++ oraz to, czy VOb ma wizualizację dekalu (właściwości dekalu zależą od wizualizacji, nie od klasy).
	thread_local std::map<std::pair<std::type_index, bool>, std::vector<const ClassProperty*>> cache;
	auto key = std::make_pair(std::type_index(typeid(obj)), decal_of(obj) != nullptr);
	auto it = cache.find(key);
	if (it == cache.end()) {
		std::vector<const ClassProperty*> out;
		for (auto const& p : registry()) {
			if (p.applies(obj)) out.push_back(&p);
		}
		it = cache.emplace(key, std::move(out)).first;
	}
	return it->second;
}
} // namespace

std::vector<std::string> lost_class_properties(const VirtualObject& from, const VirtualObject& to) {
	std::vector<std::string> out;
	for (auto const& p : registry()) {
		if (p.applies(from) && !p.applies(to)) out.push_back(p.name);
	}
	return out;
}

std::vector<const ClassProperty*> class_properties_for(const VirtualObject& obj) {
	return applicable_for(obj);
}

void require_world_npc_field(const VirtualObject& obj, std::string_view field, const json& value) {
	if (dynamic_cast<const zenkit::VNpc*>(&obj) == nullptr) return;
	const auto* prop = find_class_property(obj, field);
	if (!prop || prop->owner_class != "VNpc") return;
	if (field != "npc_instance") {
		throw OfflineError("field_not_saved_in_world", "pole oCNpc istnieje tylko w zapisie gry; w świecie ZEN silnik zapisuje samą instancję (npc_instance), a resztę ustawia skrypt NPC",
		                   {{"property", std::string(field)}});
	}
	if (!value.is_string() || value.get<std::string>().empty()) {
		throw OfflineError("invalid_params", "npc_instance musi być nazwą instancji C_NPC ze skryptów gry", {{"property", "npc_instance"}});
	}
}

std::string property_persistence_note(const zenkit::VirtualObject& obj, std::string_view name) {
	// ZenKit zapisuje moveSpeed/speedType/lerpType wyłącznie, gdy mover ma klatki kluczowe (Trigger.cc, VMover::save).
	if (auto const* mover = dynamic_cast<const zenkit::VMover*>(&obj)) {
		if ((name == "speed" || name == "lerp_mode" || name == "speed_mode") && mover->keyframes.empty()) {
			return "mover bez klatek kluczowych: wartość nie jest zapisywana w pliku ZEN (ZenKit pomija ją przy zapisie)";
		}
	}
	return {};
}

const ClassProperty* find_class_property(const VirtualObject& obj, std::string_view name) {
	for (const ClassProperty* p : applicable_for(obj)) {
		if (p->name == name) return p;
	}
	return nullptr;
}

} // namespace zenbridge::offline
