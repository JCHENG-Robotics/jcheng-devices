# jcheng-devices

**简体中文** | [English](README.md)

`jcheng-devices` 是 JCHENG Robotics 生态的 L3 设备库：一个显式的声明式设备与
能力描述文件注册表，以及一个离线校验器，检查标识、Schema、交叉引用与验证标记。
它只描述设备；从不打开设备、不加入运行时图、不发送运动命令，也不绕过
`jcheng-system`。

> 状态：**实验性**，截至 2026-12-10。版本 0.2.0（release candidate，独立发布
> QA 待完成）。仅离线校验：本仓库尚未打开任何设备，也没有任何描述文件通过实机
> 验证。`device-profile.v2` 增加协议感知的传输/寻址、控制器、节点映射、安全
> 包络、末端附着与安装块；registry 按 `schema_version` 分派并保留 v1 可加载。
> JCR 身份标准 **v0.2.0**（JCR-NAMING-001）增加组件角色、`kind: asset` 类与
> 强制类别↔描述匹配，并登记双 PiPER X 平台（`JCR-MMR-003`）及其 AGX Thor
> 主机（`JCR-EDGE-001`）；`JCR-EDGE-002` 将第二台 aarch64 边缘单元登记为无设备
> 档案的资产。PiPER X、AGX 夹爪与 AR5 系列现已记录官方厂商数据
> （`data_status: partial`），但仍属候选或规划描述。
> 本文为英文主文档的中文对照；如有歧义，以英文版为准。

## 身份登记更新（2026-12-28）

登记松灵 NERO 七轴机械臂 `agilex.nero`（`JCR-ARM-006`），状态为候选，厂商数据为
`partial`。两台实物已用外部工具做过台架观察，见
[evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md)；描述文件
仍为 `unverified`。仓库门禁与 169 项测试在本地通过。

## 身份登记更新（2026-12-10）

2026-12-07 同步之后身份、描述文件与 Schema 均未变化。双 AR5 平台保持正式标识
`JCR-MMR-002`，双 PiPER X 采集平台为 `JCR-MMR-003`，Thor 主机为
`JCR-EDGE-001`，第二台边缘单元 `JCR-EDGE-002` 为资产（未验证）。仓库门禁与
168 项测试在 2026-12-10 的 `origin/main` 树上本地通过；没有任何描述文件通过实机验证。

## 身份登记更新（2026-12-07）

[设备身份映射](docs/DEVICE_IDENTITY_MAPPING.md)登记 JCR-EDGE-002 为无设备档案的计算资产，双臂平台使用正式标识 JCR-MMR-002。

## 范围与边界

| 项 | 本仓库 |
|---|---|
| 层 | L3 |
| 输入 | `registry/registry.yaml`；`registry/identity.yaml`；设备与能力描述 YAML；三个内置 JSON Schema |
| 输出 | 校验后的描述数据、确定性列表、注册表摘要 |
| 硬件访问 | `none`（`capability.yaml`） |
| 拥有设备 | 无——设备 I/O 仍归 `jcheng-system` |
| 禁止 | 设备访问、加入运行时图、运动或租约权限、厂商代码、独立控制通道 |

v0.1.0 提供：

- 设备注册表与十一个描述文件：ArmPi Ultra 机械臂、夹爪、底盘、前置 D435i
  相机、规划中的 M10 激光雷达、候选设备 PiPER X 及其可选 AGX 夹爪、候选设备 NERO，以及
  AR5 系列与 AR5L/AR5R 两个单元。
- 七个设备能力描述：机械臂位置控制与反馈、夹爪位置控制、底盘速度意图，以及
  RGB、深度与激光扫描数据流。
- `device-profile.v1`/`v2` 与 `capability-profile.v1` JSON Schema、离线校验器、
  七个命令的 CLI 以及失败关闭的仓库门禁。
- JCR 生态身份索引（`registry/identity.yaml`）：把每个已注册设备映射到稳定的
  `JCR-*` 身份并解析历史别名，不改写厂商字段或运行时名称。标准 v0.2.0 增加
  多单元平台的组件角色/数量、无设备描述的算力单元的 `kind: asset` 类，以及
  强制的类别↔描述匹配。详见
  [docs/JCR_NAMING_STANDARD.md](docs/JCR_NAMING_STANDARD.md) 与
  [docs/DEVICE_IDENTITY_MAPPING.md](docs/DEVICE_IDENTITY_MAPPING.md)。
- 规范化内容哈希、确定性的 `jcheng.device_snapshot.v1` 快照（可附带只收紧的
  安全覆盖）以及离线能力兼容性匹配。详见
  [docs/SOURCE_OF_TRUTH.md](docs/SOURCE_OF_TRUTH.md)。
- 已离线提取并交叉核对 PiPER X（手册 V1.1.0、产品页、CAN 协议手册、URDF/SDK
  仓库）、可选 AGX 夹爪与 AR5/AR5L/AR5R 的官方厂商数据；所有值均为基于
  数据手册的 `partial` 记录，不是实测。
- URDF/Xacro、标定、硬件配置与仿真资产的组织规范。v0.1.0 不复制任何资产。

本仓库明确不做：

- 不打开串口、USB、CAN、GPIO 或视频设备。
- 不发布、不订阅任何话题，不启动运行时节点。
- 不定义命令通道，不持有租约。系统层仍是唯一运动来源。
- 不复制厂商代码、厂商网格模型或实测数据。
- 不猜测未验证参数。未验证的值要么明确标记，要么不写入。

设备描述只描述设备型号与能力。`jcheng-system` 中每台机器人的
`robot-profile.v1` 仍是伺服映射、关节限位、工作空间与工作台平面的运行时权威；
本仓库不替代、也不导出运行时配置。

## 仓库结构

```text
jcheng-devices/
├── capability.yaml
├── VERSION
├── README.md / README.zh-CN.md
├── ROADMAP.md / CHANGELOG.md / ACCEPTANCE.md
├── SCHEMA_OWNERSHIP.md        # Schema 归属、状态、消费方与提升触发条件
├── registry/
│   ├── registry.yaml          # 显式索引
│   ├── identity.yaml          # JCR 生态身份索引与别名
│   ├── devices/               # 十一个设备描述文件
│   └── capabilities/          # 七个能力描述文件
├── src/jcheng_devices/
│   ├── schemas/               # device-profile.v1/v2、capability-profile.v1
│   ├── registry.py            # 加载与交叉引用校验
│   ├── identity.py            # JCR 身份校验与别名解析
│   ├── hashing.py             # 规范化 YAML 与内容哈希
│   ├── snapshot.py            # 部署快照与安全覆盖
│   ├── compatibility.py       # 需求与快照的匹配
│   └── cli.py                 # list / show / validate / digest / snapshot / compatibility / identity
├── tests/
├── docs/                      # 架构、Schema、真源与安全文档
├── assets/                    # 仅目录规范；未提交资产
├── scripts/check_repo_gate.sh
└── evidence/
```

## 依赖

- Python 3.10 或更高版本（宿主工具链在 3.12 上验证）。
- `PyYAML==6.0.2` 与 `jsonschema==4.26.0`；测试使用 `pytest==9.0.3`。
- 不需要 ROS 发行版，不需要机器人。
- 任何环节都不使用硬件访问。

## 快速开始

```bash
python3 -m pip install -e '.[test]'

# 校验注册表与全部描述文件。
jcheng-devices validate

# 查看注册表。
jcheng-devices list
jcheng-devices show hiwonder.armpi-ultra --json
jcheng-devices digest

# 查看或解析 JCR 生态身份（支持历史别名）。
jcheng-devices identity list
jcheng-devices identity check
jcheng-devices identity resolve "ArmPi Ultra"

# 生成仅以文件形式消费的部署快照。
jcheng-devices snapshot hiwonder.armpi-ultra --json

# 不安装包也能运行测试与仓库门禁。
python3 -m pytest -q tests
bash scripts/check_repo_gate.sh
```

仅当所有描述文件都能加载、匹配 Schema、解析能力引用，并带有前后一致的验证声明
时，`validate` 才返回 `0`。发现问题返回 `1`；注册表完全无法读取时返回 `2`。

## 验证状态

| 结论 | 状态 | 证据 |
|---|---|---|
| 注册表、Schema、CLI 与交叉引用校验（离线） | 已验证（L0/L1，2026-12-03） | 168 项测试；[evidence/20261127_scaffold/](evidence/20261127_scaffold/README.md) |
| JCR 身份索引、别名与类别↔描述匹配 | 已验证（L0/L1，2026-12-03） | `registry/identity.yaml`；`tests/test_identity.py`（34 项测试）；[docs/JCR_NAMING_STANDARD.md](docs/JCR_NAMING_STANDARD.md) |
| 快照哈希与兼容性匹配 | 已验证（L0/L1，2026-11-28） | `tests/test_snapshot.py`、`tests/test_compatibility.py` |
| ArmPi Ultra 参考设备事实 | 部分验证（2026-11-25） | `registry/devices/hiwonder.armpi-ultra.yaml`；系统验收与安全文档 |
| PiPER X 与 AGX 夹爪官方厂商数据 | 已离线提取，`partial`（2026-11-28） | [evidence/20261128_agilex_piper_x/](evidence/20261128_agilex_piper_x/README.md) |
| AR5 / AR5L / AR5R 官方厂商数据 | 已离线提取，`partial`（2026-11-28） | [evidence/20261128_rokae_ar5/](evidence/20261128_rokae_ar5/README.md) |
| PiPER X 候选描述 | 实机未验证 | `registry/devices/agilex.piper-x.yaml`；工作区无该硬件 |
| M10 激光雷达规划描述 | 未验证 | `registry/devices/lslidar.m10.yaml`；设备未连接 |
| 本仓库在实机上测得的任何描述参数 | 未验证 | 无实机会话，本仓库未记录任何实测 |

完整报告：[ACCEPTANCE.md](ACCEPTANCE.md)。

## 相关仓库

- [`jcheng-interfaces`](https://github.com/JCHENG-Robotics/jcheng-interfaces) — 契约来源、Schema 与契约哈希。
- [`jcheng-system`](https://github.com/JCHENG-Robotics/jcheng-system) — 特权运行时；硬件 I/O 与运动的唯一归属。
- [`jcheng-simulation`](https://github.com/JCHENG-Robotics/jcheng-simulation) — 域 43 离线被控对象；设备描述的未来使用方。
- [`jcheng-learning`](https://github.com/JCHENG-Robotics/jcheng-learning) — 机器人适配描述；本仓库不替代它们。
- [`jcheng-perception`](https://github.com/JCHENG-Robotics/jcheng-perception) — 相机部署与标定证据。
- [`jcheng-mobile`](https://github.com/JCHENG-Robotics/jcheng-mobile) — 底盘意图与激光雷达接口预期。
- [`jcheng-teleop`](https://github.com/JCHENG-Robotics/jcheng-teleop) — 遥操作设备类别的未来使用方。
- [`jcheng-ops`](https://github.com/JCHENG-Robotics/jcheng-ops) — 无人值守巡检与看门狗。
- [`.github`](https://github.com/JCHENG-Robotics/.github) — 分类、文档标准、生态路线图与[职责边界规范](https://github.com/JCHENG-Robotics/.github/blob/main/docs/repo-boundaries.md)。

## 许可

MIT，见 [LICENSE](LICENSE)。第三方依赖保留各自的许可证，清单见
[LICENSE-REVIEW.md](LICENSE-REVIEW.md)。
