#include "offline/vob_types.hh"

#include <zenkit/vobs/Camera.hh>
#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/Misc.hh>
#include <zenkit/vobs/MovableObject.hh>
#include <zenkit/vobs/Sound.hh>
#include <zenkit/vobs/Trigger.hh>
#include <zenkit/vobs/VirtualObject.hh>
#include <zenkit/vobs/Zone.hh>

#include <array>
#include <type_traits>

namespace zenbridge::offline {
namespace {

using zenkit::VirtualObjectType;

// Jedno źródło prawdy: typ wyliczenia i klasa ZenKit (zgodnie z fabryką w ZenKit src/Archive.cc).
#define ZB_VOB_TYPES(X) \
	X(zCVob, VirtualObject) \
	X(zCVobLevelCompo, VLevel) \
	X(oCItem, VItem) \
	X(oCNpc, VNpc) \
	X(zCMoverController, VMoverController) \
	X(zCVobScreenFX, VScreenEffect) \
	X(zCVobStair, VStair) \
	X(zCPFXController, VParticleEffectController) \
	X(zCVobAnimate, VAnimate) \
	X(zCVobLensFlare, VLensFlare) \
	X(zCVobLight, VLight) \
	X(zCVobSpot, VSpot) \
	X(zCVobStartpoint, VStartPoint) \
	X(zCMessageFilter, VMessageFilter) \
	X(zCCodeMaster, VCodeMaster) \
	X(zCTriggerWorldStart, VTriggerWorldStart) \
	X(zCCSCamera, VCutsceneCamera) \
	X(zCCamTrj_KeyFrame, VCameraTrajectoryFrame) \
	X(oCTouchDamage, VTouchDamage) \
	X(zCTriggerUntouch, VTriggerUntouch) \
	X(zCEarthquake, VEarthquake) \
	X(oCMOB, VMovableObject) \
	X(oCMobInter, VInteractiveObject) \
	X(oCMobBed, VBed) \
	X(oCMobFire, VFire) \
	X(oCMobLadder, VLadder) \
	X(oCMobSwitch, VSwitch) \
	X(oCMobWheel, VWheel) \
	X(oCMobContainer, VContainer) \
	X(oCMobDoor, VDoor) \
	X(zCTrigger, VTrigger) \
	X(zCTriggerList, VTriggerList) \
	X(oCTriggerScript, VTriggerScript) \
	X(oCTriggerChangeLevel, VTriggerChangeLevel) \
	X(oCCSTrigger, VCutsceneTrigger) \
	X(zCMover, VMover) \
	X(zCVobSound, VSound) \
	X(zCVobSoundDaytime, VSoundDaytime) \
	X(oCZoneMusic, VZoneMusic) \
	X(oCZoneMusicDefault, VZoneMusicDefault) \
	X(zCZoneZFog, VZoneFog) \
	X(zCZoneZFogDefault, VZoneFogDefault) \
	X(zCZoneVobFarPlane, VZoneFarPlane) \
	X(zCZoneVobFarPlaneDefault, VZoneFarPlaneDefault) \

#define ZB_NAME(e, cls) #e,
constexpr std::array kNames = {ZB_VOB_TYPES(ZB_NAME)};
#undef ZB_NAME

// Typy zweryfikowane testem zapisu i odczytu (tests/offline). oCNpc: instancja skryptu, jak zapisuje silnik (scenario_npc_zen.py).
constexpr bool is_creatable(VirtualObjectType t) {
	return t != VirtualObjectType::UNKNOWN;
}

// VNpc zawiera pola move-only, więc jego kopiowanie jest niedostępne (type trait kłamie dla std::vector).
template <class T>
std::shared_ptr<zenkit::VirtualObject> clone_as(const zenkit::VirtualObject& src) {
	if constexpr (std::is_same_v<T, zenkit::VNpc>) {
		// W świecie (poza zapisem gry) NPC to pola VOba i instancja skryptu; tylko one są kopiowane.
		auto copy = std::make_shared<zenkit::VNpc>();
		copy_vob_base(src, *copy);
		copy->type = src.type;
		copy->npc_instance = static_cast<const zenkit::VNpc&>(src).npc_instance;
		return copy;
	} else {
		return std::make_shared<T>(static_cast<const T&>(src));
	}
}

} // namespace

bool vob_is_kind_of(const zenkit::VirtualObject& obj, VirtualObjectType base) {
	switch (base) {
#define ZB_KIND(e, cls) case VirtualObjectType::e: return dynamic_cast<const zenkit::cls*>(&obj) != nullptr;
		ZB_VOB_TYPES(ZB_KIND)
#undef ZB_KIND
	default: return false;
	}
}

std::string_view vob_type_name(VirtualObjectType type) {
	auto index = static_cast<int>(type);
	if (index < 0 || index >= static_cast<int>(kNames.size())) {
		return "unknown";
	}
	return kNames[static_cast<size_t>(index)];
}

std::optional<VirtualObjectType> vob_type_from_name(std::string_view name) {
	for (size_t i = 0; i < kNames.size(); ++i) {
		if (kNames[i] == name) {
			return static_cast<VirtualObjectType>(i);
		}
	}
	return std::nullopt;
}

VirtualObjectType vob_type_of(const zenkit::VirtualObject& obj) {
	auto t = obj.get_object_type();
	if (zenkit::is_vobject(t)) {
		return static_cast<VirtualObjectType>(t);
	}
	return VirtualObjectType::UNKNOWN;
}

bool vob_type_is_creatable(VirtualObjectType type) {
	return is_creatable(type) && create_vob(type) != nullptr;
}

std::shared_ptr<zenkit::VirtualObject> create_vob(VirtualObjectType type) {
	std::shared_ptr<zenkit::VirtualObject> obj;
	switch (type) {
#define ZB_CREATE(e, cls) \
	case VirtualObjectType::e: \
		obj = std::make_shared<zenkit::cls>(); \
		break;
		ZB_VOB_TYPES(ZB_CREATE)
#undef ZB_CREATE
	default: return nullptr;
	}
	obj->type = type;
	return obj;
}

void copy_vob_base(const zenkit::VirtualObject& from, zenkit::VirtualObject& to) {
	to.id = from.id;
	to.bbox = from.bbox;
	to.position = from.position;
	to.rotation = from.rotation;
	to.show_visual = from.show_visual;
	to.sprite_camera_facing_mode = from.sprite_camera_facing_mode;
	to.cd_static = from.cd_static;
	to.cd_dynamic = from.cd_dynamic;
	to.vob_static = from.vob_static;
	to.dynamic_shadows = from.dynamic_shadows;
	to.anim_mode = from.anim_mode;
	to.bias = from.bias;
	to.ambient = from.ambient;
	to.anim_strength = from.anim_strength;
	to.far_clip_scale = from.far_clip_scale;
	to.preset_name = from.preset_name;
	to.vob_name = from.vob_name;
	to.visual = from.visual;
	to.ai = from.ai;
	to.event_manager = from.event_manager;
	to.sleep_mode = from.sleep_mode;
	to.next_on_timer = from.next_on_timer;
	to.rigid_body = from.rigid_body;
}

std::shared_ptr<zenkit::VirtualObject> clone_vob_shallow(const zenkit::VirtualObject& src) {
	switch (vob_type_of(src)) {
#define ZB_CLONE(e, cls) \
	case VirtualObjectType::e: \
		return clone_as<zenkit::cls>(src);
		ZB_VOB_TYPES(ZB_CLONE)
#undef ZB_CLONE
	default: return nullptr;
	}
}

} // namespace zenbridge::offline
