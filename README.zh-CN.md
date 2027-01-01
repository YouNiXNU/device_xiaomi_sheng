<!-- SPDX-License-Identifier: BSD-2-Clause-Patent -->
<!-- Copyright (C) 2026 The YouNiXNU Project -->

<p align="center">
  <a href="README.md">English</a> | 简体中文
</p>

# YouNiXNU sheng

属于 [YouNiXNU](https://github.com/YouNiXNU/manifest)。小米平板 6S Pro 12.4（`sheng`，SM8550）。

目标：**macOS 27.3（`26C5035r`）**（`uni_sheng-macos27-reference`，16K 页）。

## 状态

| 项目 | 状态 | 详情 |
| --- | --- | --- |
| 配置与输入（L1） | 已验证 | 对齐旧线配置 |
| XNU 源码树（L2） | 已验证 | 100 笔 UCK 提交 + 106 条下游补丁 |
| DTB 与 ADT（L3） | 已验证 | 对齐 `hardware.dtb` 与规范化 ADT |
| 内核与预链接（L4） | 已验证（macOS） | 142 MiB `arm64e` `kernel.macho` |
| 打包与启动（L5） | 待完成 | `NativeMetal`、UEFI、`boot.img` 与真机启动 |

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `device.toml` | 设备标识与 SM8550 平台引用 |
| `BoardConfig.toml` | 启动参数、内核入口与 DTB/ADT 配置 |
| `products.toml` | `uni_sheng` 产品定义与 `macos27` 构建配置 |
| `dts/sheng.dts` | 板级 DTS（引用 `sm8550.dtsi`） |
| `adt/macos27.toml` | ADT 与 payload 配置 |
| `configs/sheng_macos_defconfig` | 内核 defconfig |
| `patches/xnu-12377/` | 27 条设备私有 XNU 补丁与 `series.toml` |
| `local_manifests/` | 本地清单片段（`sheng.xml`、`sheng-kernel.xml`） |

## 构建

### 1. 同步工作区

L1-L3 检查使用 `sheng.xml`，macOS 内核与打包构建使用 `sheng-kernel.xml`：

```sh
repo init -u https://github.com/YouNiXNU/manifest -b main -m default.xml
mkdir -p .repo/local_manifests
curl -fsSL https://raw.githubusercontent.com/YouNiXNU/device_xiaomi_sheng/main/local_manifests/sheng-kernel.xml \
  -o .repo/local_manifests/sheng-kernel.xml
repo sync
```

### 2. 配置与验证

```sh
source build/envsetup.sh
lunch uni_sheng-macos27-reference
m nothing
m dtb
m kernel-prep
build/bin/uni verify equivalence --target uni_sheng-macos27-reference --levels l1,l2,l3
```

### 3. 构建内核（macOS）

需要 Xcode SDK、`cmake`、`ninja`、`unifdef`、`dtc` 与 Homebrew `llvm`。

```sh
m -j8 kernel
```

产物：`out/uni_sheng-macos27/global__reference/kernel/obj/kernel.macho`。

### 4. 打包启动镜像（macOS）

```sh
m -j8 package
```

默认参数：`--ram 8gb`、`--data-gib 90`、`--gpu-backend native`、`--skip-setup`、`--auto-login`。可通过 `--ram all` 生成 `8gb`/`12gb`/`16gb` 启动镜像，或通过 `--user-stdin` 经标准输入注入本地账户信息。

产物：`out/uni_sheng-macos27/global__reference/package/`（`boot-8gb.img`、`payload.img`、`data.dbr`、`kernel.macho`、`package.manifest.json`）。

### 5. 构建 userdata 根镜像（macOS）

```sh
m -j8 userdata --partition-gib 112 --compress
```

产物：`out/uni_sheng-macos27/global__reference/userdata/`（`userdata-root.img`、`userdata-root.img.zst`、`userdata-root.json`、`SHA256SUMS`）。

## 许可证

BSD-2-Clause-Patent，详见 [LICENSE](LICENSE)。引入的文件及 `patches/xnu-12377/` 下的补丁保留原始许可证。
