// ZenBridge offline – klasy obiektów, które zna silnik Gothic II NK (a więc i Spacer), a których nie zna ZenKit (A-01).
//
// Tabela pochodzi z silnika, nie z dokumentacji: polecenie wtyczki class_template tworzy obiekt danej klasy i każe silnikowi go
// zarchiwizować. Stąd kolejność pól, typy, wersje i wartości początkowe. Lista jest zupełna: class_list podaje 57 klas VOb, które silnik umie
// utworzyć; 44 z nich obsługuje ZenKit (add_object), 11 jest tutaj. Pozostałe dwie, oCVisualFX i oCVisFX_MultiTarget, to efekty czasu gry:
// silnik nie zapisuje w archiwum nazwy efektu, więc obiekt takiej klasy w świecie nic nie robi.
#include "offline/engine_classes.hh"

namespace zenbridge::offline {

const std::vector<EngineClass>& engine_classes() {
	static const std::vector<EngineClass> table = {
	    {"zCZoneReverb:zCVob", 52224, true, false,
	     {{"reverbPreset", "enum", "0"}, {"reverbWeight", "float", "1"}, {"innerRangePerc", "float", "0"}}},
	    {"zCZoneReverbDefault:zCZoneReverb:zCVob", 52224, true, false,
	     {{"reverbPreset", "enum", "0"}, {"reverbWeight", "float", "1"}, {"innerRangePerc", "float", "0"}}},
	    {"zCZoneMusic:zCVob", 52224, true, false,
	     {}},
	    {"zCTriggerTeleport:zCTrigger:zCVob", 45570, true, true,
	     {{"triggerTarget", "string", ""}, {"flags", "raw", "07"}, {"filterFlags", "raw", "3f"}, {"respondToVobName", "string", ""}, {"numCanBeActivated", "int", "-1"}, {"retriggerWaitSec", "float", "0"}, {"damageThreshold", "float", "0"}, {"fireDelaySec", "float", "0"}, {"sfxTeleport", "string", ""}}},
	    {"zCTouchDamage:zCVob", 33026, true, true,
	     {{"damage", "float", "0"}, {"damageTypeDefault", "bool", "1"}, {"damageRepeatDelaySec", "float", "0"}, {"damageVolDownScale", "float", "1"}, {"damageCollType", "enum", "1"}}},
	    {"zCTouchAnimate:zCVob", 20483, true, true,
	     {}},
	    {"zCTouchAnimateSound:zCTouchAnimate:zCVob", 20483, true, true,
	     {{"sfxTouch", "string", ""}}},
	    {"zCMusicControler:zCVob", 20483, true, false,
	     {}},
	    {"oCMobItemSlot:oCMobInter:oCMOB:zCVob", 35585, true, false,
	     {{"focusName", "string", ""}, {"hitpoints", "int", "10"}, {"damage", "int", "0"}, {"moveable", "bool", "0"}, {"takeable", "bool", "0"}, {"focusOverride", "bool", "0"}, {"soundMaterial", "enum", "0"}, {"visualDestroyed", "string", ""}, {"owner", "string", ""}, {"ownerGuild", "string", ""}, {"isDestroyed", "bool", "0"}, {"stateNum", "int", "1"}, {"triggerTarget", "string", ""}, {"useWithItem", "string", ""}, {"conditionFunc", "string", ""}, {"onStateFunc", "string", ""}, {"rewind", "bool", "0"}, {"itemRemoveable", "bool", "0"}, {"insertedItem", "object", ""}}},
	    {"oCDummyVobGenerator:zCVob", 20483, false, false,
	     {}},
	    {"zCVobWaypoint:zCVob", 52224, true, false,
	     {}},
	};
	return table;
}

const EngineClass* find_engine_class(const std::string& name) {
	for (auto const& c : engine_classes()) {
		if (c.name() == name) return &c;
	}
	return nullptr;
}

} // namespace zenbridge::offline
