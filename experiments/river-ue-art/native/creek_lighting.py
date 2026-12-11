"""Correct the two River Village lighting warning conditions. The caller owns the map save."""
import json
import math
import unreal

MAP = "/Game/RiverNative/L_RiverVillage"
CVAR = "r.EyeAdaptation.CachedLightingPreExposure"
CACHE_EV = 8.0
SUN, FILL, PPV = "RF_Sun", "RF_SkyBounce", "RF_FixedExposure"
DLC = unreal.DirectionalLightComponent


def fail(msg):
    unreal.log_error("RIVER_CREEK_LIGHTING_FAILED " + msg)
    raise RuntimeError(msg)


def prio(comp):
    return int(comp.get_editor_property("forward_shading_priority"))


def main():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    path = world.get_path_name().split(".")[0] if world else None
    if path != MAP:
        fail("wrong editor world: %s (expected %s)" % (path, MAP))
    actors = list(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors())

    def unique(label):
        hits = [a for a in actors if a.get_actor_label() == label]
        if len(hits) != 1:
            fail("expected exactly 1 actor labelled %s, found %d" % (label, len(hits)))
        if hits[0].get_world() != world:
            fail("%s is not in the %s editor world" % (label, MAP))
        return hits[0]

    def light(label):
        actor = unique(label)
        comps = list(actor.get_components_by_class(DLC))
        if len(comps) != 1:
            fail("%s must own exactly 1 directional component, found %d" % (label, len(comps)))
        return actor, comps[0]

    sun_a, sun_c = light(SUN)
    fill_a, fill_c = light(FILL)

    def other_priorities():
        return {c.get_path_name(): prio(c) for a in actors if a not in (sun_a, fill_a)
                for c in a.get_components_by_class(DLC)}

    others = other_priorities()
    other_max = max([0, *others.values()])
    sun_before, fill_before = prio(sun_c), prio(fill_c)
    sun_target = max(sun_before, other_max + 1)
    if sun_target > 2147483647:
        fail("cannot give the sun a unique int32 priority without changing another light")

    ppv = unique(PPV)
    if not isinstance(ppv, unreal.PostProcessVolume):
        fail("%s is not a PostProcessVolume" % PPV)
    settings = ppv.get_editor_property("settings")
    ev_min = float(settings.get_editor_property("auto_exposure_min_brightness"))
    ev_max = float(settings.get_editor_property("auto_exposure_max_brightness"))
    bias = float(settings.get_editor_property("auto_exposure_bias"))
    safe = [CACHE_EV - 12.0, CACHE_EV + 8.0]
    # Conservative bracket from authored settings, not measured View.PreExposure.
    band = [min(ev_min, ev_max) - abs(bias), max(ev_min, ev_max) + abs(bias)]
    if not all(math.isfinite(v) for v in (ev_min, ev_max, bias)) or not safe[0] <= band[0] <= band[1] <= safe[1]:
        fail("configured EV band %s outside safe range %s" % (band, safe))

    cvar_before = float(unreal.SystemLibrary.get_console_variable_float_value(CVAR))
    cvar_changed = cvar_before != CACHE_EV
    if cvar_changed:
        unreal.SystemLibrary.execute_console_command(world, "%s %g" % (CVAR, CACHE_EV))
    cvar_after = float(unreal.SystemLibrary.get_console_variable_float_value(CVAR))
    if cvar_after != CACHE_EV:
        fail("%s readback %s != %s (lights untouched)" % (CVAR, cvar_after, CACHE_EV))

    plan = [(a, c, t) for a, c, t in ((sun_a, sun_c, sun_target), (fill_a, fill_c, 0)) if prio(c) != t]
    if plan:
        with unreal.ScopedEditorTransaction("River creek directional light priority"):
            for actor, comp, target in plan:
                actor.modify()
                comp.modify()
                comp.set_forward_shading_priority(target)

    sun_after, fill_after = prio(sun_c), prio(fill_c)
    others_after = other_priorities()
    if others_after != others:
        fail("unrelated directional light priorities changed: %s -> %s" % (others, others_after))
    top = max([fill_after, *others_after.values()])
    if sun_after != sun_target or sun_after <= top or fill_after != 0:
        fail("priority readback mismatch: sun=%d (target %d) fill=%d other_max=%d"
             % (sun_after, sun_target, fill_after, top))

    unreal.log("RIVER_CREEK_LIGHTING_VERIFIED " + json.dumps({
        "map": path, "sun_priority": [sun_before, sun_after], "fill_priority": [fill_before, fill_after],
        "other_directional": sorted(others_after.values()), "light_changes": len(plan),
        "cvar": CVAR, "cvar_before": cvar_before, "cvar_readback": cvar_after, "cvar_changed": cvar_changed,
        "safe_ev_range": safe, "configured_ev_band": band, "change_count": len(plan) + int(cvar_changed),
        "saved": False, "note": "state readbacks only; live viewport warnings not observed",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
