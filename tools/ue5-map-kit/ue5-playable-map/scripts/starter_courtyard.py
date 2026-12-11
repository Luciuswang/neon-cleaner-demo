"""
AIMapLab - 小庭院白盒起步 (Starter Courtyard Blockout)   [可选的制作加速工具]

用途
    在全新的非 World Partition 空关卡 /Game/AIMapLab/L_StarterCourtyard 中生成一个
    小庭院白盒: 地面、分段围墙、一座桥(桥面 + 两个桥墩)、两条斜坡、一个 120cm 尺度箱、
    一个 PlayerStart、一盏方向光和一盏天空光。

使用方法 (仅在人主动执行时运行)
    1. 请只在安全的临时工程, 或已保存的新工作副本中使用。
    2. 先保存所有未保存的关卡和资产。本脚本绝不替你自动保存, 发现未保存内容会直接中止。
    3. 编辑器菜单 Tools > Execute Python Script, 选择本文件。
    无窗口方式 (供测试, 需自行验证):
        UnrealEditor-Cmd.exe <工程.uproject> -run=pythonscript -script="<本文件绝对路径>"
    本文件被 import 时不会执行任何操作; 不要把它改名为 init_unreal.py 或放进自动启动目录。

安全约束
    - 目标路径固定为 /Game/AIMapLab/L_StarterCourtyard; 已存在则拒绝执行, 不覆盖。
    - 只读取引擎内置的 /Engine/BasicShapes/Cube.Cube (默认 100cm 立方体); 无付费资源, 无网络。
    - 不修改蓝图和项目设置, 不删除任何已有资产。
    - 注意: 创建新关卡会切换当前编辑器打开的关卡, 所以要求事先全部保存。

布局 (单位 cm; UE 坐标: +X 前, +Y 右, +Z 上; 地面顶面 Z=0)
    - 地面 4000 x 4000; 围墙高 300, 每边 2 段。
    - 桥面沿 Y 方向横跨, 顶面 Z=300, 底面 Z=270; 两个桥墩位于 Y=+-500。
    - 通路 A (上平台): 西侧斜坡 (Y=-650) 上桥面, 再经东侧斜坡 (Y=+650) 下到另一侧。
    - 通路 B (桥下/旁路): 从两桥墩之间 (净宽约 900, 净高 270) 穿过, 或从桥面两端外侧绕行。
    - 斜坡是单块倾斜箱体 (非楼梯堆砌): 升 300 / 跑 900, 约 18.4 度,
      低于角色默认可行走坡度 (约 44.8 度)。默认角色胶囊高约 176cm, 小于桥下净高 270。

声明
    以上尺寸与通行性是设计预期。本脚本不运行碰撞、导航或试玩验证, 请在 PIE 中实际走一遍确认。
    天空光已设为实时捕获, 但关卡内没有天空来源 (未生成 SkyAtmosphere), 在添加天空之前
    它几乎不贡献环境光; 可按需自行添加。
"""

import math
import os

import unreal

LOG_PREFIX = "[AIMapLab]"
TARGET_DIR = "/Game/AIMapLab"
LEVEL_NAME = "L_StarterCourtyard"
LEVEL_PATH = TARGET_DIR + "/" + LEVEL_NAME
CUBE_PATH = "/Engine/BasicShapes/Cube.Cube"
CUBE_SIZE = 100.0  # 引擎 Basic Cube 的默认边长 (cm)
ACTOR_TAG = "AIMapLab_StarterWhitebox"
OUTLINER_FOLDER = "AIMapLab/StarterCourtyard"

# ---- 尺寸 (cm) ----
GROUND_SIZE = 4000.0
GROUND_THICKNESS = 20.0
WALL_HEIGHT = 300.0
WALL_THICKNESS = 50.0
DECK_TOP_Z = 300.0
DECK_THICKNESS = 30.0
DECK_LENGTH_Y = 1600.0
DECK_WIDTH_X = 400.0
PIER_OFFSET_Y = 500.0
PIER_THICKNESS_Y = 100.0
RAMP_RUN = 900.0
RAMP_WIDTH = 300.0
RAMP_THICKNESS = 20.0
RAMP_CENTER_Y = 650.0
CRATE_SIZE = 120.0


def _log(message):
    unreal.log("{} {}".format(LOG_PREFIX, message))


def _require_subsystem(subsystem_class):
    subsystem = unreal.get_editor_subsystem(subsystem_class)
    if subsystem is None:
        raise RuntimeError(
            "无法获取编辑器子系统 {}; 请在 UE 编辑器 (或编辑器 commandlet) 中运行。".format(
                subsystem_class.__name__
            )
        )
    return subsystem


def _level_file_on_disk():
    content_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    return os.path.join(content_dir, "AIMapLab", LEVEL_NAME + ".umap")


def _check_nothing_unsaved():
    dirty_maps = list(unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages())
    dirty_content = list(unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages())
    if not dirty_maps and not dirty_content:
        return
    names = [package.get_name() for package in dirty_maps + dirty_content]
    shown = ", ".join(names[:10])
    if len(names) > 10:
        shown += " ... (共 {} 个)".format(len(names))
    raise RuntimeError(
        "检测到未保存的关卡或内容包: {}。请先手动保存 (或确认放弃修改) 后再运行; "
        "本脚本不会自动保存你的关卡。未创建任何内容。".format(shown)
    )


def _check_target_is_free():
    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL_PATH) or os.path.isfile(_level_file_on_disk()):
        raise RuntimeError(
            "拒绝执行: {} 已存在。本脚本不覆盖、不删除已有资产。"
            "如需重新生成, 请先由人工确认并自行移走或删除该关卡。未创建任何内容。".format(LEVEL_PATH)
        )


def _load_cube():
    cube = unreal.load_asset(CUBE_PATH)
    if cube is None or not isinstance(cube, unreal.StaticMesh):
        raise RuntimeError("无法加载引擎内置立方体 {}。未创建任何内容。".format(CUBE_PATH))
    return cube


def _finish_actor(actor, label, created):
    if actor is None:
        raise RuntimeError("生成 Actor 失败: {}".format(label))
    actor.set_actor_label(label)
    actor.set_folder_path(OUTLINER_FOLDER)
    actor.set_editor_property("tags", [unreal.Name(ACTOR_TAG)])
    created.append(actor)
    return actor


def _spawn_box(actor_subsystem, cube, label, center, size, created, pitch=0.0):
    """用 Basic Cube 生成一个箱体: center 为箱体中心 (cm), size 为 XYZ 尺寸 (cm)。"""
    actor = actor_subsystem.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(center[0], center[1], center[2]),
        unreal.Rotator(roll=0.0, pitch=pitch, yaw=0.0),
    )
    _finish_actor(actor, label, created)
    actor.static_mesh_component.set_static_mesh(cube)
    actor.set_actor_scale3d(
        unreal.Vector(size[0] / CUBE_SIZE, size[1] / CUBE_SIZE, size[2] / CUBE_SIZE)
    )
    return actor


def _spawn_ramp(actor_subsystem, cube, label, bottom_x, top_x, center_y, created):
    """生成单块斜坡: 顶面从 (bottom_x, Z=0) 连到 (top_x, Z=DECK_TOP_Z)。

    UE 中正 pitch 使本地 +X 轴抬头向上, 所以朝 +X 上升用正 pitch, 朝 -X 上升用负 pitch。
    箱体中心 = 顶面中点沿顶面法线向下偏移半个厚度, 这样顶面两端正好与地面和桥面齐平。
    """
    run = top_x - bottom_x
    direction = 1.0 if run > 0.0 else -1.0
    angle = math.atan2(DECK_TOP_Z, abs(run))
    slope_length = math.hypot(run, DECK_TOP_Z)
    normal_x = -direction * math.sin(angle)
    normal_z = math.cos(angle)
    half_thickness = RAMP_THICKNESS * 0.5
    center = (
        (bottom_x + top_x) * 0.5 - normal_x * half_thickness,
        center_y,
        DECK_TOP_Z * 0.5 - normal_z * half_thickness,
    )
    return _spawn_box(
        actor_subsystem,
        cube,
        label,
        center,
        (slope_length, RAMP_WIDTH, RAMP_THICKNESS),
        created,
        pitch=direction * math.degrees(angle),
    )


def _build_blockout(actor_subsystem, cube):
    created = []
    half_ground = GROUND_SIZE * 0.5
    wall_z = WALL_HEIGHT * 0.5
    wall_edge = half_ground - WALL_THICKNESS * 0.5

    # 地面: 顶面在 Z=0
    _spawn_box(
        actor_subsystem, cube, "Ground_4000x4000",
        (0.0, 0.0, -GROUND_THICKNESS * 0.5),
        (GROUND_SIZE, GROUND_SIZE, GROUND_THICKNESS), created,
    )

    # 围墙: 每边 2 段。X 两侧的墙占满整边, Y 两侧的墙缩进一个墙厚以避免转角重叠。
    x_wall_length = GROUND_SIZE * 0.5
    for side_name, x in (("West", -wall_edge), ("East", wall_edge)):
        for index, y in enumerate((-x_wall_length * 0.5, x_wall_length * 0.5), start=1):
            _spawn_box(
                actor_subsystem, cube, "Wall_{}_{:02d}".format(side_name, index),
                (x, y, wall_z), (WALL_THICKNESS, x_wall_length, WALL_HEIGHT), created,
            )
    y_wall_length = (GROUND_SIZE - 2.0 * WALL_THICKNESS) * 0.5
    for side_name, y in (("South", -wall_edge), ("North", wall_edge)):
        for index, x in enumerate((-y_wall_length * 0.5, y_wall_length * 0.5), start=1):
            _spawn_box(
                actor_subsystem, cube, "Wall_{}_{:02d}".format(side_name, index),
                (x, y, wall_z), (y_wall_length, WALL_THICKNESS, WALL_HEIGHT), created,
            )

    # 桥面: 顶面 Z=300, 底面 Z=270
    deck_bottom_z = DECK_TOP_Z - DECK_THICKNESS
    _spawn_box(
        actor_subsystem, cube, "Bridge_Deck",
        (0.0, 0.0, DECK_TOP_Z - DECK_THICKNESS * 0.5),
        (DECK_WIDTH_X, DECK_LENGTH_Y, DECK_THICKNESS), created,
    )

    # 桥墩: 从地面顶到桥面底; 两墩之间和桥面两端外侧都可通行
    for pier_name, y in (("A", -PIER_OFFSET_Y), ("B", PIER_OFFSET_Y)):
        _spawn_box(
            actor_subsystem, cube, "Bridge_Pier_{}".format(pier_name),
            (0.0, y, deck_bottom_z * 0.5),
            (DECK_WIDTH_X, PIER_THICKNESS_Y, deck_bottom_z), created,
        )

    # 斜坡: 西侧从 -X 方向上桥, 东侧从 +X 方向上桥, 分别接在桥面两条长边上
    deck_half_width = DECK_WIDTH_X * 0.5
    _spawn_ramp(
        actor_subsystem, cube, "Ramp_West_Up",
        -deck_half_width - RAMP_RUN, -deck_half_width, -RAMP_CENTER_Y, created,
    )
    _spawn_ramp(
        actor_subsystem, cube, "Ramp_East_Up",
        deck_half_width + RAMP_RUN, deck_half_width, RAMP_CENTER_Y, created,
    )

    # 120cm 尺度参考箱
    _spawn_box(
        actor_subsystem, cube, "Scale_Crate_120cm",
        (-900.0, 700.0, CRATE_SIZE * 0.5),
        (CRATE_SIZE, CRATE_SIZE, CRATE_SIZE), created,
    )

    # PlayerStart: 面向 +X, 正前方是桥下通路, 左前方是西侧斜坡
    player_start = actor_subsystem.spawn_actor_from_class(
        unreal.PlayerStart,
        unreal.Vector(-1600.0, 0.0, 100.0),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    _finish_actor(player_start, "PlayerStart_Courtyard", created)

    # 方向光 (Movable, 无需构建光照)
    sun = actor_subsystem.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 1000.0),
        unreal.Rotator(roll=0.0, pitch=-50.0, yaw=35.0),
    )
    _finish_actor(sun, "Light_Sun", created)
    sun_component = sun.get_component_by_class(unreal.DirectionalLightComponent)
    if sun_component is None:
        raise RuntimeError("方向光缺少 DirectionalLightComponent。")
    sun_component.set_mobility(unreal.ComponentMobility.MOVABLE)

    # 天空光 (Movable, 实时捕获; 需要天空来源才有实际贡献, 见文件头说明)
    sky = actor_subsystem.spawn_actor_from_class(
        unreal.SkyLight,
        unreal.Vector(0.0, 0.0, 1200.0),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    _finish_actor(sky, "Light_Sky", created)
    sky_component = sky.get_component_by_class(unreal.SkyLightComponent)
    if sky_component is None:
        raise RuntimeError("天空光缺少 SkyLightComponent。")
    sky_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky_component.set_editor_property("real_time_capture", True)

    return created


def main():
    level_subsystem = _require_subsystem(unreal.LevelEditorSubsystem)
    actor_subsystem = _require_subsystem(unreal.EditorActorSubsystem)
    editor_subsystem = _require_subsystem(unreal.UnrealEditorSubsystem)

    # 以下检查全部通过之前, 不创建也不修改任何内容
    _check_nothing_unsaved()
    _check_target_is_free()
    cube = _load_cube()

    # 创建新的非 World Partition 空关卡 (第二个参数 is_partitioned_world=False)
    if not level_subsystem.new_level(LEVEL_PATH, False):
        raise RuntimeError("创建新关卡失败: {}。未生成白盒。".format(LEVEL_PATH))

    partial_hint = (
        "注意: {} 可能已作为空关卡或不完整关卡留在磁盘上; 本脚本不会删除它, "
        "请人工检查后再决定是否移除。".format(LEVEL_PATH)
    )

    # 确认当前编辑的确实是新关卡, 避免把白盒生成到别的关卡里
    world = editor_subsystem.get_editor_world()
    expected_world_path = "{}.{}".format(LEVEL_PATH, LEVEL_NAME)
    if world is None or world.get_path_name() != expected_world_path:
        raise RuntimeError(
            "当前编辑器关卡不是预期的 {}; 已停止, 未生成白盒。{}".format(LEVEL_PATH, partial_hint)
        )

    try:
        created = _build_blockout(actor_subsystem, cube)
    except Exception as error:
        raise RuntimeError("白盒生成中途失败, 未保存: {}。{}".format(error, partial_hint))

    if not level_subsystem.save_current_level():
        raise RuntimeError("关卡保存失败, 白盒未落盘。{}".format(partial_hint))
    if not os.path.isfile(_level_file_on_disk()):
        raise RuntimeError(
            "保存后未在磁盘上找到 {}。{}".format(_level_file_on_disk(), partial_hint)
        )

    # 只有保存成功才输出正向创建标记
    _log(
        "WHITEBOX_STARTER_CREATED level={} actors={} world_partition=false tag={}".format(
            LEVEL_PATH, len(created), ACTOR_TAG
        )
    )
    _log("已创建并保存。通行性与碰撞未经本脚本验证, 请在 PIE 中实际走一遍。")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        unreal.log_error("{} WHITEBOX_STARTER_FAILED 未成功完成: {}".format(LOG_PREFIX, error))
        raise