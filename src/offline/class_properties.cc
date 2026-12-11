#include "offline/class_properties.hh"

#include "offline/errors.hh"

#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/Trigger.hh>
#include <zenkit/vobs/Zone.hh>

#include <cmath>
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

template <class T, class E, class C, class M>
ClassProperty make_enum(const char* owner, const char* name, M C::*member, std::uint32_t max_value) {
	ClassProperty p;
	p.name = name;
	p.owner_class = owner;
	p.kind = PropKind::Int;
	p.applies = [](const VirtualObject& o) { return dynamic_cast<const T*>(&o) != nullptr; };
	p.get = [member](const VirtualObject& o) { return json(static_cast<std::uint32_t>(static_cast<const T&>(o).*member)); };
	std::string n = name;
	p.set = [member, n, max_value](VirtualObject& o, const json& v) {
		if (!v.is_number_integer() || v.get<int64_t>() < 0 || v.get<int64_t>() > static_cast<int64_t>(max_value)) bad(n, "integer in enum range");
		static_cast<T&>(o).*member = static_cast<E>(v.get<std::uint32_t>());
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

#define ZB_P(T, field) make<zenkit::T>(#T, #field, &zenkit::T::field)
#define ZB_PN(T, field, exposed) make<zenkit::T>(#T, exposed, &zenkit::T::field)

const std::vector<ClassProperty>& registry() {
	static const std::vector<ClassProperty> all = {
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
	    ZB_PN(VItem, s_amount, "amount"),
	    ZB_PN(VItem, s_flags, "flags"),

	    ZB_P(VMessageFilter, target),
	    ZB_P(VCodeMaster, target),
	    ZB_P(VCodeMaster, ordered),
	    ZB_P(VCodeMaster, first_false_is_failure),
	    ZB_P(VCodeMaster, failure_target),
	    ZB_P(VCodeMaster, untriggered_cancels),

	    ZB_P(VTrigger, target),
	    ZB_P(VTrigger, start_enabled),
	    ZB_P(VTrigger, send_untrigger),
	    ZB_P(VTrigger, react_to_on_trigger),
	    ZB_P(VTrigger, react_to_on_touch),
	    ZB_P(VTrigger, react_to_on_damage),
	    ZB_P(VTrigger, respond_to_object),
	    ZB_P(VTrigger, respond_to_pc),
	    ZB_P(VTrigger, respond_to_npc),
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
	};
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

std::vector<const ClassProperty*> class_properties_for(const VirtualObject& obj) {
	std::vector<const ClassProperty*> out;
	for (auto const& p : registry()) {
		if (p.applies(obj)) out.push_back(&p);
	}
	return out;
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
	for (auto const& p : registry()) {
		if (p.name == name && p.applies(obj)) return &p;
	}
	return nullptr;
}

} // namespace zenbridge::offline
