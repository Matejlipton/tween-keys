# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "Tween Keys",
    "author": "Matejlipton",
    "version": (1, 0, 0),
    "blender": (4, 0, 0),
    "location": "Pose Mode > hotkeys (assign in Preferences > Keymap, search 'tweenkeys')",
    "description": "One-shot hotkey tweener: breakdown between keys and blend toward neighbor keys",
    "doc_url": "https://github.com/Matejlipton/blenderanimbotesque#readme",
    "tracker_url": "https://github.com/Matejlipton/blenderanimbotesque/issues",
    "category": "Animation",
}

import bpy
import mathutils
from bpy.types import Operator, AddonPreferences
from bpy.props import FloatProperty


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

class TweenKeysPreferences(AddonPreferences):
    bl_idname = __package__

    blend_percentage: FloatProperty(
        name="Blend to Neighbor %",
        description="How many percent toward the previous/next neighbor keyframe the Blend to Neighbor operators move the pose",
        default=15.0,
        min=1.0,
        max=99.0,
        subtype='PERCENTAGE',
    )

    def draw(self, context):
        layout = self.layout
        layout.label(text="Blend to Neighbor Operators:")
        layout.prop(self, "blend_percentage")
        layout.separator()
        layout.label(text="Assign hotkeys: Edit > Preferences > Keymap > search 'tweenkeys'")


# ---------------------------------------------------------------------------
# Core helpers — direct fcurve math, no built-in operators
# ---------------------------------------------------------------------------

def _iter_action_fcurves(action, anim_data):
    """
    Yield all relevant FCurves from an action.
    Handles both Blender 4.x (action.fcurves) and Blender 5.0+ (layered action slots).
    """
    # Blender 5.0+ layered action system (only if layers actually contain data)
    if hasattr(action, 'layers') and len(action.layers) > 0:
        slot = getattr(anim_data, 'action_slot', None)
        for layer in action.layers:
            for strip in layer.strips:
                cb = None
                if slot is not None and hasattr(strip, 'channelbag'):
                    try:
                        cb = strip.channelbag(slot)
                    except Exception:
                        pass
                # Fallback: iterate all channelbags if slot lookup failed
                if cb is not None:
                    for fc in cb.fcurves:
                        yield fc
                elif hasattr(strip, 'channelbags'):
                    for cb_item in strip.channelbags:
                        for fc in cb_item.fcurves:
                            yield fc
    # Blender 4.x legacy
    elif hasattr(action, 'fcurves'):
        for fc in action.fcurves:
            yield fc


def _find_surrounding_keyframes(action, anim_data, current_frame):
    """Find the nearest prev and next keyframe numbers (globally across all fcurves)."""
    prev_frame = None
    next_frame = None
    for fcurve in _iter_action_fcurves(action, anim_data):
        for kp in fcurve.keyframe_points:
            f = kp.co[0]
            if f < current_frame:
                if prev_frame is None or f > prev_frame:
                    prev_frame = f
            elif f > current_frame:
                if next_frame is None or f < next_frame:
                    next_frame = f
    return prev_frame, next_frame


def _eval_channel(action, anim_data, bone_name, suffix, n_components, frame):
    """
    Evaluate a bone's animated channel at a given frame.
    Returns a list of n_components values, or None if no fcurves exist for this channel.
    """
    data_path = 'pose.bones["{}"].{}'.format(bone_name.replace('"', '\\"'), suffix)
    values = [None] * n_components
    found = False
    for fcurve in _iter_action_fcurves(action, anim_data):
        if fcurve.data_path == data_path:
            idx = fcurve.array_index
            if 0 <= idx < n_components:
                values[idx] = fcurve.evaluate(frame)
                found = True
    return values if found else None


def _lerp(a, b, t):
    return a + (b - a) * t


def _breakdown_transforms(context, factor):
    """
    Compute breakdown pose for selected bones.
    factor 0.0 = fully at prev keyframe (pose A), 1.0 = fully at next keyframe (pose B).
    Returns dict {bone_name: {channel: value}} or None if no surrounding keyframes.
    """
    obj = context.active_object
    anim_data = obj.animation_data
    action = anim_data.action
    current_frame = context.scene.frame_current
    prev_frame, next_frame = _find_surrounding_keyframes(action, anim_data, current_frame)

    # For edge factors we only need one side; for in-between factors we need both
    if factor == 0.0:
        if prev_frame is None:
            return None
        next_frame = prev_frame  # lerp(prev, prev, 0) = prev, so next value unused
    elif factor == 1.0:
        if next_frame is None:
            return None
        prev_frame = next_frame  # lerp(next, next, 1) = next, so prev value unused
    elif prev_frame is None or next_frame is None:
        return None

    result = {}
    for bone in context.selected_pose_bones:
        name = bone.name
        t = {}

        # Location (3 components)
        pv = _eval_channel(action, anim_data, name, 'location', 3, prev_frame)
        nv = _eval_channel(action, anim_data, name, 'location', 3, next_frame)
        if pv and nv:
            loc = [_lerp(
                pv[i] if pv[i] is not None else bone.location[i],
                nv[i] if nv[i] is not None else bone.location[i],
                factor
            ) for i in range(3)]
            t['location'] = mathutils.Vector(loc)

        # Rotation
        if bone.rotation_mode == 'QUATERNION':
            pq = _eval_channel(action, anim_data, name, 'rotation_quaternion', 4, prev_frame)
            nq = _eval_channel(action, anim_data, name, 'rotation_quaternion', 4, next_frame)
            if pq and nq:
                q0 = mathutils.Quaternion([pq[i] if pq[i] is not None else bone.rotation_quaternion[i] for i in range(4)])
                q1 = mathutils.Quaternion([nq[i] if nq[i] is not None else bone.rotation_quaternion[i] for i in range(4)])
                t['rotation_quaternion'] = q0.slerp(q1, factor)
        else:
            pe = _eval_channel(action, anim_data, name, 'rotation_euler', 3, prev_frame)
            ne = _eval_channel(action, anim_data, name, 'rotation_euler', 3, next_frame)
            if pe and ne:
                eul = [_lerp(
                    pe[i] if pe[i] is not None else bone.rotation_euler[i],
                    ne[i] if ne[i] is not None else bone.rotation_euler[i],
                    factor
                ) for i in range(3)]
                t['rotation_euler'] = mathutils.Euler(eul, bone.rotation_euler.order)

        # Scale (3 components)
        ps = _eval_channel(action, anim_data, name, 'scale', 3, prev_frame)
        ns = _eval_channel(action, anim_data, name, 'scale', 3, next_frame)
        if ps and ns:
            sc = [_lerp(
                ps[i] if ps[i] is not None else bone.scale[i],
                ns[i] if ns[i] is not None else bone.scale[i],
                factor
            ) for i in range(3)]
            t['scale'] = mathutils.Vector(sc)

        if t:
            result[name] = t

    return result


def _blend_neighbor_transforms(context, toward_next, pct):
    """
    Compute blend-to-neighbor pose for selected bones.
    toward_next=True  → blend pct% from current pose toward next keyframe.
    toward_next=False → blend pct% from current pose toward prev keyframe.
    pct: 0.0–1.0 (e.g. 0.15 for 15%).
    Returns dict {bone_name: {channel: value}} or None if target frame not found.
    """
    obj = context.active_object
    anim_data = obj.animation_data
    action = anim_data.action
    current_frame = context.scene.frame_current
    prev_frame, next_frame = _find_surrounding_keyframes(action, anim_data, current_frame)

    target_frame = next_frame if toward_next else prev_frame
    if target_frame is None:
        return None

    result = {}
    for bone in context.selected_pose_bones:
        name = bone.name
        t = {}

        # Location
        tv = _eval_channel(action, anim_data, name, 'location', 3, target_frame)
        if tv:
            loc = [_lerp(
                bone.location[i],
                tv[i] if tv[i] is not None else bone.location[i],
                pct
            ) for i in range(3)]
            t['location'] = mathutils.Vector(loc)

        # Rotation
        if bone.rotation_mode == 'QUATERNION':
            tq = _eval_channel(action, anim_data, name, 'rotation_quaternion', 4, target_frame)
            if tq:
                q1 = mathutils.Quaternion([tq[i] if tq[i] is not None else bone.rotation_quaternion[i] for i in range(4)])
                t['rotation_quaternion'] = bone.rotation_quaternion.slerp(q1, pct)
        else:
            te = _eval_channel(action, anim_data, name, 'rotation_euler', 3, target_frame)
            if te:
                eul = [_lerp(
                    bone.rotation_euler[i],
                    te[i] if te[i] is not None else bone.rotation_euler[i],
                    pct
                ) for i in range(3)]
                t['rotation_euler'] = mathutils.Euler(eul, bone.rotation_euler.order)

        # Scale
        ts = _eval_channel(action, anim_data, name, 'scale', 3, target_frame)
        if ts:
            sc = [_lerp(
                bone.scale[i],
                ts[i] if ts[i] is not None else bone.scale[i],
                pct
            ) for i in range(3)]
            t['scale'] = mathutils.Vector(sc)

        if t:
            result[name] = t

    return result


def _autokey_frame(context):
    """Return the current frame if auto-keying is enabled, else None."""
    if context.scene.tool_settings.use_keyframe_insert_auto:
        return context.scene.frame_current
    return None


def _get_keyed_channels(obj):
    """Return set of (data_path, array_index) for all existing fcurves in the action."""
    anim_data = obj.animation_data
    if not anim_data or not anim_data.action:
        return set()
    return {(fc.data_path, fc.array_index) for fc in _iter_action_fcurves(anim_data.action, anim_data)}


def _apply_transforms(obj, transforms, frame=None):
    """Write computed transforms back to pose bones. If frame is given, insert keyframes
    only on channels that already exist in the action (respects Available keying set)."""
    keyed = _get_keyed_channels(obj) if frame is not None else None

    for bone_name, t in transforms.items():
        bone = obj.pose.bones.get(bone_name)
        if not bone:
            continue
        bone_prefix = 'pose.bones["{}"]'.format(bone_name.replace('"', '\\"'))

        if 'location' in t:
            bone.location = t['location']
            if frame is not None:
                dp = bone_prefix + '.location'
                for i in range(3):
                    if (dp, i) in keyed:
                        bone.keyframe_insert(data_path='location', index=i, frame=frame)
        if 'rotation_quaternion' in t:
            bone.rotation_quaternion = t['rotation_quaternion']
            if frame is not None:
                dp = bone_prefix + '.rotation_quaternion'
                for i in range(4):
                    if (dp, i) in keyed:
                        bone.keyframe_insert(data_path='rotation_quaternion', index=i, frame=frame)
        if 'rotation_euler' in t:
            bone.rotation_euler = t['rotation_euler']
            if frame is not None:
                dp = bone_prefix + '.rotation_euler'
                for i in range(3):
                    if (dp, i) in keyed:
                        bone.keyframe_insert(data_path='rotation_euler', index=i, frame=frame)
        if 'scale' in t:
            bone.scale = t['scale']
            if frame is not None:
                dp = bone_prefix + '.scale'
                for i in range(3):
                    if (dp, i) in keyed:
                        bone.keyframe_insert(data_path='scale', index=i, frame=frame)


def _has_action(context):
    obj = context.active_object
    return (
        obj is not None and
        obj.animation_data is not None and
        obj.animation_data.action is not None
    )


# ---------------------------------------------------------------------------
# Shared poll
# ---------------------------------------------------------------------------

def _pose_poll(context):
    return (
        context.mode == 'POSE' and
        bool(context.selected_pose_bones) and
        _has_action(context)
    )


# ---------------------------------------------------------------------------
# Operators — Blend to Neighbor
# ---------------------------------------------------------------------------

class POSE_OT_tweenkeys_blend_minus(Operator):
    """Blend pose toward the previous neighbor keyframe by the configured percentage"""
    bl_idname = "pose.tweenkeys_blend_minus"
    bl_label = "Blend to Neighbor −%"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        pct = prefs.blend_percentage / 100.0
        transforms = _blend_neighbor_transforms(context, toward_next=False, pct=pct)
        if transforms is None:
            self.report({'WARNING'}, "No previous keyframe found")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


class POSE_OT_tweenkeys_blend_plus(Operator):
    """Blend pose toward the next neighbor keyframe by the configured percentage"""
    bl_idname = "pose.tweenkeys_blend_plus"
    bl_label = "Blend to Neighbor +%"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        pct = prefs.blend_percentage / 100.0
        transforms = _blend_neighbor_transforms(context, toward_next=True, pct=pct)
        if transforms is None:
            self.report({'WARNING'}, "No next keyframe found")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Operators — Breakdown Tweener (1/3, 2/3)
# ---------------------------------------------------------------------------

class POSE_OT_tweenkeys_breakdown_third(Operator):
    """Set pose to 1/3 of the way from pose A (prev keyframe) to pose B (next keyframe)"""
    bl_idname = "pose.tweenkeys_breakdown_third"
    bl_label = "Breakdown 1/3 (A→B)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        transforms = _breakdown_transforms(context, factor=1.0 / 3.0)
        if transforms is None:
            self.report({'WARNING'}, "Need both a prev and next keyframe")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


class POSE_OT_tweenkeys_breakdown_two_thirds(Operator):
    """Set pose to 2/3 of the way from pose A (prev keyframe) to pose B (next keyframe)"""
    bl_idname = "pose.tweenkeys_breakdown_two_thirds"
    bl_label = "Breakdown 2/3 (A→B)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        transforms = _breakdown_transforms(context, factor=2.0 / 3.0)
        if transforms is None:
            self.report({'WARNING'}, "Need both a prev and next keyframe")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Operators — Breakdown Tweener (50%)
# ---------------------------------------------------------------------------

class POSE_OT_tweenkeys_breakdown_half(Operator):
    """Set pose to 50% between pose A (prev keyframe) and pose B (next keyframe)"""
    bl_idname = "pose.tweenkeys_breakdown_half"
    bl_label = "Breakdown 50% (A→B)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        transforms = _breakdown_transforms(context, factor=0.5)
        if transforms is None:
            self.report({'WARNING'}, "Need both a prev and next keyframe")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Operators — Breakdown Tweener (−100%, +100%)
# ---------------------------------------------------------------------------

class POSE_OT_tweenkeys_breakdown_a(Operator):
    """Set pose fully to pose A (prev keyframe) — Breakdown −100%"""
    bl_idname = "pose.tweenkeys_breakdown_a"
    bl_label = "Breakdown −100% (Fully A)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        transforms = _breakdown_transforms(context, factor=0.0)
        if transforms is None:
            self.report({'WARNING'}, "No previous keyframe found")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


class POSE_OT_tweenkeys_breakdown_b(Operator):
    """Set pose fully to pose B (next keyframe) — Breakdown +100%"""
    bl_idname = "pose.tweenkeys_breakdown_b"
    bl_label = "Breakdown +100% (Fully B)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _pose_poll(context)

    def execute(self, context):
        transforms = _breakdown_transforms(context, factor=1.0)
        if transforms is None:
            self.report({'WARNING'}, "No next keyframe found")
            return {'CANCELLED'}
        frame = _autokey_frame(context)
        _apply_transforms(context.active_object, transforms, frame=frame)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Keymap registration
# ---------------------------------------------------------------------------

addon_keymaps = []

_KEYMAP_ENTRIES = [
    "pose.tweenkeys_blend_minus",
    "pose.tweenkeys_blend_plus",
    "pose.tweenkeys_breakdown_third",
    "pose.tweenkeys_breakdown_two_thirds",
    "pose.tweenkeys_breakdown_half",
    "pose.tweenkeys_breakdown_a",
    "pose.tweenkeys_breakdown_b",
]


def _register_keymaps():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if not kc:
        return
    km = kc.keymaps.new(name='Pose', space_type='EMPTY')
    for idname in _KEYMAP_ENTRIES:
        kmi = km.keymap_items.new(idname, 'NONE', 'PRESS')
        addon_keymaps.append((km, kmi))


def _unregister_keymaps():
    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()


# ---------------------------------------------------------------------------
# Register / Unregister
# ---------------------------------------------------------------------------

_CLASSES = (
    TweenKeysPreferences,
    POSE_OT_tweenkeys_blend_minus,
    POSE_OT_tweenkeys_blend_plus,
    POSE_OT_tweenkeys_breakdown_third,
    POSE_OT_tweenkeys_breakdown_two_thirds,
    POSE_OT_tweenkeys_breakdown_half,
    POSE_OT_tweenkeys_breakdown_a,
    POSE_OT_tweenkeys_breakdown_b,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    _register_keymaps()


def unregister():
    _unregister_keymaps()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
