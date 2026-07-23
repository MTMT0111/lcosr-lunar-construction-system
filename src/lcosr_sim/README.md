# lcosr_sim

LCOS-R 的 Gazebo Classic 双车仿真包，负责 `robot_a` / `robot_b` 的月面世界、模型资产和 world 入口。

## 可用 Worlds

- `lunar_base`：V5A-D-BaseScene 月面基地场景，默认推荐用于展示、SLAM smoke、后续 Nav2 场景准备。
- `lunar_exploration`：探索建图场景，保留 V5A-D 探索式 SLAM 入口；源码 world 已移除 `__LUNAR_*__` 占位符。
- `enhanced_lunar_yard`：旧 V4F-Vis 演示场景，继续保留。
- `simple_lunar_yard`：最小双车 smoke 场景，继续保留。

## 生成高度图

`lunar_exploration` 使用离线生成的 129x129 PNG 高度图；`lunar_base` 第一版为保证 Gazebo Classic headless smoke 稳定，使用 plane 地面叠加固定陨石坑/岩石 visual。高度图脚本仍作为月壤资源生成入口保留，后续可切回 heightmap terrain。脚本只要求 `numpy`，有 `cv2` 时优先 `cv2.imwrite`，否则回退到标准库 `struct + zlib` 写 PNG。

```bash
cd ~/lcosr_ws
python3 src/lcosr_sim/scripts/generate_lunar_heightmap.py
ls -lh src/lcosr_sim/materials/textures/lunar_heightmap.png
```

高度图覆盖约 20m x 20m，中心基地区和 `robot_a` / `robot_b` 起点附近保持平整，外围包含低高差月壤起伏和 5 个陨石坑。

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## 启动月面基地

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=lunar_base \
  gui:=true
```

Headless smoke：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=lunar_base \
  gui:=false
```

也可以直接走 sim 包入口：

```bash
ros2 launch lcosr_sim gazebo_two_robots.launch.py world_name:=lunar_base gui:=false
```

## lunar_base 场景元素

`worlds/lunar_base.world` 包含：

- 稳定 plane 月面地形，摩擦 `mu=3.0` / `mu2=3.0`，配合固定陨石坑/岩石 visual 表现月面起伏
- 8m x 8m 深灰着陆平台和浅色十字/边界标记
- 横放 cylinder 栖息舱、三块倾斜太阳能板、3m 通讯天线
- 保留施工演示对象：`main_transit_pad`、`connector_station`、`truss_assembly_zone`、`aruco_board_tag4`
- 5 个外围陨石坑和 20 个固定月岩
- 低角度单方向太阳光、黑色背景、关闭 grid、GUI 默认俯视基地

## 资源路径说明

`gazebo_two_robots.launch.py` 会在启动 `lunar_base` / `lunar_exploration` 时生成 `/tmp/lcosr_<world>.generated.world`，把高度图和材质目录替换成安装目录中的绝对路径，避免 Gazebo Classic 对 heightmap 相对 URI 的解析问题。生成后的 world 不会残留 `__LUNAR_*__` 占位符。

如果 Gazebo 找不到 heightmap：

1. 重新生成高度图：`python3 src/lcosr_sim/scripts/generate_lunar_heightmap.py`
2. 重新 build 并 source：`colcon build --symlink-install && source install/setup.bash`
3. 确认安装目录存在：`ls install/lcosr_sim/share/lcosr_sim/materials/textures/lunar_heightmap.png`
4. 用 launch 启动，不要直接手写 `gzserver` 相对路径。

## Basic Checks

```bash
ros2 topic list | grep robot_a
ros2 topic echo /robot_a/odom --once
ros2 topic echo /robot_a/scan --once
```

本场景只增强仿真 world 和双车 Gazebo 入口，不修改 V4F 主任务链路，不启动 Nav2、AMCL、V4F mission 或 `simple_waypoint_controller`。
