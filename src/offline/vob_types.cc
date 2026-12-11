#include "offline/vob_types.hh"

#include <array>

namespace zenbridge::offline {
namespace {

// Kolejność zgodna z zenkit::VirtualObjectType (wartości 0..43).
constexpr std::array<std::string_view, 44> kNames = {
    "zCVob",
    "zCVobLevelCompo",
    "oCItem",
    "oCNpc",
    "zCMoverController",
    "zCVobScreenFX",
    "zCVobStair",
    "zCPFXController",
    "zCVobAnimate",
    "zCVobLensFlare",
    "zCVobLight",
    "zCVobSpot",
    "zCVobStartpoint",
    "zCMessageFilter",
    "zCCodeMaster",
    "zCTriggerWorldStart",
    "zCCSCamera",
    "zCCamTrj_KeyFrame",
    "oCTouchDamage",
    "zCTriggerUntouch",
    "zCEarthquake",
    "oCMOB",
    "oCMobInter",
    "oCMobBed",
    "oCMobFire",
    "oCMobLadder",
    "oCMobSwitch",
    "oCMobWheel",
    "oCMobContainer",
    "oCMobDoor",
    "zCTrigger",
    "zCTriggerList",
    "oCTriggerScript",
    "oCTriggerChangeLevel",
    "oCCSTrigger",
    "zCMover",
    "zCVobSound",
    "zCVobSoundDaytime",
    "oCZoneMusic",
    "oCZoneMusicDefault",
    "zCZoneZFog",
    "zCZoneZFogDefault",
    "zCZoneVobFarPlane",
    "zCZoneVobFarPlaneDefault",
};

} // namespace

std::string_view vob_type_name(zenkit::VirtualObjectType type) {
	auto index = static_cast<int>(type);
	if (index < 0 || index >= static_cast<int>(kNames.size())) {
		return "unknown";
	}
	return kNames[static_cast<size_t>(index)];
}

std::optional<zenkit::VirtualObjectType> vob_type_from_name(std::string_view name) {
	for (size_t i = 0; i < kNames.size(); ++i) {
		if (kNames[i] == name) {
			return static_cast<zenkit::VirtualObjectType>(i);
		}
	}
	return std::nullopt;
}

bool vob_type_is_creatable(zenkit::VirtualObjectType type) {
	// Tylko zCVob: jedyny typ, którego przetrwanie zapisu i odczytu ZenKit zweryfikowano.
	// zCVobLevelCompo/zCVobSpot/zCVobStartpoint po odczycie wracały jako zCVob (test syntetyczny).
	return type == zenkit::VirtualObjectType::zCVob;
}

} // namespace zenbridge::offline
