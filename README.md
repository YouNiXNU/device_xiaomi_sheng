<!-- SPDX-License-Identifier: BSD-2-Clause-Patent -->
<!-- Copyright (C) 2026 The YouNiXNU Project -->

<p align="center">
  English | <a href="README.zh-CN.md">简体中文</a>
</p>

# YouNiXNU sheng

Part of [YouNiXNU](https://github.com/YouNiXNU/manifest). Xiaomi Pad 6S Pro 12.4 (`sheng`, SM8550).

Target: **macOS 27.3 (`26C5035r`)** (`uni_sheng-macos27-reference`, 16K pages).

## Status

| Feature | Status | Details |
| --- | --- | --- |
| Config & inputs (L1) | Verified | Matches legacy config |
| XNU source tree (L2) | Verified | 100 UCK commits + 106 downstream patches |
| DTB & ADT (L3) | Verified | Matches `hardware.dtb` and normalized ADT |
| Kernel & prelink (L4) | Verified (macOS) | 142 MiB `arm64e` `kernel.macho` |
| Packaging & boot (L5) | Pending | `NativeMetal`, UEFI, `boot.img`, and hardware boot |

## Layout

| Path | Contents |
| --- | --- |
| `device.toml` | Device identity and SM8550 platform reference |
| `BoardConfig.toml` | Boot parameters, kernel entry, and DTB/ADT config |
| `products.toml` | `uni_sheng` product definition and `macos27` build config |
| `dts/sheng.dts` | Board DTS including `sm8550.dtsi` |
| `adt/macos27.toml` | ADT and payload config |
| `configs/sheng_macos_defconfig` | Kernel defconfig |
| `patches/xnu-12377/` | 27 device-specific XNU patches and `series.toml` |
| `local_manifests/` | Local manifest fragments (`sheng.xml`, `sheng-kernel.xml`) |

## Build

### 1. Sync workspace

Use `sheng.xml` for L1-L3 checks, or `sheng-kernel.xml` for macOS kernel and package builds:

```sh
repo init -u https://github.com/YouNiXNU/manifest -b main -m default.xml
mkdir -p .repo/local_manifests
curl -fsSL https://raw.githubusercontent.com/YouNiXNU/device_xiaomi_sheng/main/local_manifests/sheng-kernel.xml \
  -o .repo/local_manifests/sheng-kernel.xml
repo sync
```

### 2. Configure and verify

```sh
source build/envsetup.sh
lunch uni_sheng-macos27-reference
m nothing
m dtb
m kernel-prep
build/bin/uni verify equivalence --target uni_sheng-macos27-reference --levels l1,l2,l3
```

### 3. Build kernel (macOS)

Requires Xcode SDK, `cmake`, `ninja`, `unifdef`, `dtc`, and Homebrew `llvm`.

```sh
m -j8 kernel
```

Output: `out/uni_sheng-macos27/global__reference/kernel/obj/kernel.macho`.

### 4. Build boot package (macOS)

```sh
m -j8 package
```

Defaults: `--ram 8gb`, `--data-gib 90`, `--gpu-backend native`, `--skip-setup`, `--auto-login`. Use `--ram all` to emit `8gb`/`12gb`/`16gb` boot images or `--user-stdin` to seed a local account over `stdin`.

Output: `out/uni_sheng-macos27/global__reference/package/` (`boot-8gb.img`, `payload.img`, `data.dbr`, `kernel.macho`, `package.manifest.json`).

### 5. Build userdata root image (macOS)

```sh
m -j8 userdata --partition-gib 112 --compress
```

Output: `out/uni_sheng-macos27/global__reference/userdata/` (`userdata-root.img`, `userdata-root.img.zst`, `userdata-root.json`, `SHA256SUMS`).

## License

BSD-2-Clause-Patent. See [LICENSE](LICENSE). Imported files and patches under `patches/xnu-12377/` keep their original licenses.
