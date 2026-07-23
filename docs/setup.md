# 安装与构建指南

## 前置条件

- Ubuntu 22.04 (WSL2)
- ROS2 Humble (已安装)
- Python 3.10+

## 构建

```bash
# 1. 加载 ROS2 环境
source /opt/ros/humble/setup.bash

# 2. 安装依赖
cd ~/lcosr_ws
rosdep install -i --from-path src --rosdistro humble -y

# 3. 编译
colcon build --symlink-install

# 4. 加载工作空间
source install/setup.bash
```

## 可选：设置别名

```bash
echo 'alias lcosr-build="cd ~/lcosr_ws && colcon build --symlink-install && source install/setup.bash"' >> ~/.bashrc
echo 'alias lcosr-start="cd ~/lcosr_ws && source install/setup.bash && ros2 launch lcosr_bringup lcosr_core.launch.py"' >> ~/.bashrc
source ~/.bashrc
```

## 常见问题

### colcon build 失败
```bash
# 确保 ROS2 环境已加载
source /opt/ros/humble/setup.bash

# 清理重建
rm -rf build/ install/ log/
colcon build --symlink-install
```

### 找不到消息类型
```bash
# 构建后必须 source install/setup.bash
source ~/lcosr_ws/install/setup.bash
```
