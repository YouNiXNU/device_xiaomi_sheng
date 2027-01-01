#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
# Copyright (C) 2026 The YouNiXNU Project
"""Build libQcomXnuUsbDebug.a from QcomXnuUsbDebug sources and board glue."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

UNITS = (
    "kernel/QcomXnuUsbDebug.c",
    "kernel/QcomUsbScreenshot.c",
    "kernel/QcomUsbDiagSteps.c",
    "usb/Dwc3.c",
    "soc/QcomUsbQualify.c",
    "soc/QcomUsbDmaDomain.c",
)

SOC_HEADER_REL = "soc/Sm8550.h"
LOG_BUFFER_BYTES = 65536


def parse_compile_flags(record: dict) -> tuple[list[str], Path]:
    args = record.get("arguments")
    if not isinstance(args, list) or not args or not all(isinstance(a, str) for a in args):
        raise ValueError("compile record must contain a non-empty string arguments array")
    cwd = Path(record["directory"]).resolve()
    src = Path(record["file"])
    src = (src if src.is_absolute() else cwd / src).resolve()
    if not cwd.is_dir() or not src.is_file():
        raise ValueError(f"compile record directory or source unavailable: {cwd}")

    consumes = {
        "-o",
        "-MF",
        "-MT",
        "-MQ",
        "-MJ",
        "-dependency-file",
        "--serialize-diagnostics",
        "-serialize-diagnostics",
    }
    discard = {
        "-c",
        "-fsyntax-only",
        "-M",
        "-MM",
        "-MD",
        "-MMD",
        "-MP",
        "-MG",
        "-save-temps",
        "-save-temps=obj",
    }
    flags = [args[0]]
    idx = 1
    while idx < len(args):
        arg = args[idx]
        if arg in consumes:
            if idx + 1 >= len(args):
                raise ValueError(f"truncated option in compile record: {arg}")
            idx += 2
            continue
        if arg in discard or arg == record["file"] or arg == str(src):
            idx += 1
            continue
        if not arg.startswith("-") and (cwd / arg).resolve() == src:
            idx += 1
            continue
        if any(arg.startswith(pfx) and len(arg) > len(pfx) for pfx in ("-MF", "-MT", "-MQ", "-MJ")):
            idx += 1
            continue
        flags.append(arg)
        idx += 1
    return flags, cwd


def resolve_tool(
    explicit: str | None,
    llvm_name: str,
    fallback_name: str,
    compiler_arg: str,
) -> str:
    if explicit:
        return explicit
    found = shutil.which(llvm_name)
    if found:
        return found

    candidates: list[Path] = []
    brew = shutil.which("brew")
    if brew:
        try:
            prefix = subprocess.check_output([brew, "--prefix", "llvm"], text=True, stderr=subprocess.DEVNULL).strip()
            if prefix:
                candidates.append(Path(prefix) / "bin" / llvm_name)
        except subprocess.CalledProcessError:
            pass
    candidates.extend([
        Path("/opt/homebrew/opt/llvm/bin") / llvm_name,
        Path("/usr/local/opt/llvm/bin") / llvm_name,
    ])
    if os.sep in compiler_arg or "/" in compiler_arg:
        candidates.append(Path(compiler_arg).parent / llvm_name)

    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)

    fallback = shutil.which(fallback_name)
    if fallback:
        return fallback
    raise FileNotFoundError(f"unable to locate {llvm_name} or {fallback_name}")


def nm_defined_extern_symbols(nm_exe: str, archive_path: Path) -> set[str]:
    if Path(nm_exe).name.startswith("llvm-nm"):
        cmd = [nm_exe, "--defined-only", "--extern-only", str(archive_path)]
    else:
        cmd = [nm_exe, "-gU", str(archive_path)]
    out = subprocess.check_output(cmd, text=True)
    return {line.split()[-1] for line in out.splitlines() if line.strip() and not line.endswith(":")}


def stage_sources(src_root: Path, stage_root: Path) -> None:
    resolved_src = src_root.resolve()
    for sub in ("include", "kernel", "soc", "usb"):
        src_sub = resolved_src / sub
        if src_sub.is_symlink() or not src_sub.is_dir():
            raise FileNotFoundError(f"missing required source directory: {src_sub}")
        for entry in src_sub.rglob("*"):
            if entry.is_symlink():
                target = entry.resolve()
                try:
                    target.relative_to(resolved_src)
                except ValueError as exc:
                    raise RuntimeError(f"symlink escapes source root: {entry}") from exc
        shutil.copytree(src_sub, stage_root / sub, symlinks=True)

    for unit in UNITS:
        unit_path = stage_root / unit
        if unit_path.is_symlink() or not unit_path.is_file():
            raise FileNotFoundError(f"missing required unit: {unit}")
    soc_path = stage_root / SOC_HEADER_REL
    if soc_path.is_symlink() or not soc_path.is_file():
        raise FileNotFoundError(f"missing required SoC header: {SOC_HEADER_REL}")

    buf_hdr = stage_root / "kernel" / "QcomUsbBuffer.h"
    hdr_text = buf_hdr.read_text(encoding="utf-8")
    old_def = "#define SOC_USB_LOG_BUFFER_BYTES (4u * 1024u * 1024u)"
    new_def = f"#ifndef SOC_USB_LOG_BUFFER_BYTES\n#define SOC_USB_LOG_BUFFER_BYTES ({LOG_BUFFER_BYTES}u)\n#endif"
    if old_def not in hdr_text:
        raise RuntimeError(f"unexpected SOC_USB_LOG_BUFFER_BYTES macro in {buf_hdr}")
    buf_hdr.write_text(hdr_text.replace(old_def, new_def, 1), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, required=True, help="QcomXnuUsbDebug source directory")
    parser.add_argument("--compile-record", type=Path, required=True, help="XNU pe_kprintf.o.json compile record")
    parser.add_argument("--output", type=Path, required=True, help="Output static archive path (.a)")
    parser.add_argument("--glue", type=Path, default=None, help="Optional board glue C source")
    parser.add_argument("--ar", default=None, help="Optional ar / llvm-ar executable")
    parser.add_argument("--nm", default=None, help="Optional nm / llvm-nm executable")
    args = parser.parse_args()

    src_root = args.src.resolve()
    archive_out = args.output.resolve()
    out_dir = archive_out.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    rec_bytes = args.compile_record.read_bytes()
    record = json.loads(rec_bytes.decode("utf-8").rstrip().rstrip(","))
    flags, cwd = parse_compile_flags(record)
    if not any("arm64" in f or "aarch64" in f for f in flags):
        raise RuntimeError("compile record must target arm64")

    ar = resolve_tool(args.ar, "llvm-ar", "ar", flags[0])
    nm = resolve_tool(args.nm, "llvm-nm", "nm", flags[0])

    with tempfile.TemporaryDirectory(prefix="qcom-usb-debug-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        stage_root = tmp_path / "src"
        obj_dir = tmp_path / "obj"
        obj_dir.mkdir(parents=True, exist_ok=True)

        stage_sources(src_root, stage_root)

        defines = [
            f"-I{stage_root}",
            f"-I{stage_root / 'kernel'}",
            f"-I{stage_root / 'include'}",
            f'-DQUD_SOC_HEADER="{SOC_HEADER_REL}"',
            "-Dmaster_cpu=boot_cpu_id",
            f"-DSOC_USB_LOG_BUFFER_BYTES={LOG_BUFFER_BYTES}u",
            "-Wno-reserved-identifier",
            "-Wno-pre-c11-compat",
            "-Wno-switch-default",
        ]

        objects: list[Path] = []
        for unit in UNITS:
            src_file = stage_root / unit
            obj_file = obj_dir / f"{src_file.stem}.o"
            cmd = [*flags, *defines, "-c", str(src_file), "-o", str(obj_file)]
            log_path = obj_dir / f"{src_file.stem}.log"
            with log_path.open("wb") as log_f:
                proc = subprocess.run(cmd, cwd=cwd, stdout=log_f, stderr=subprocess.STDOUT)
            if proc.returncode != 0:
                sys.stderr.write(log_path.read_text(encoding="utf-8", errors="replace"))
                raise RuntimeError(f"failed compiling {unit} (rc={proc.returncode})")
            objects.append(obj_file)

        if args.glue is not None:
            glue_src = args.glue.resolve()
            if not glue_src.is_file():
                raise FileNotFoundError(f"missing glue source: {glue_src}")
            glue_obj = obj_dir / f"{glue_src.stem}.o"
            cmd = [*flags, *defines, "-c", str(glue_src), "-o", str(glue_obj)]
            log_path = obj_dir / f"{glue_src.stem}.log"
            with log_path.open("wb") as log_f:
                proc = subprocess.run(cmd, cwd=cwd, stdout=log_f, stderr=subprocess.STDOUT)
            if proc.returncode != 0:
                sys.stderr.write(log_path.read_text(encoding="utf-8", errors="replace"))
                raise RuntimeError(f"failed compiling glue {glue_src.name} (rc={proc.returncode})")
            objects.append(glue_obj)

        tmp_archive = tmp_path / archive_out.name
        subprocess.run([ar, "rcs", str(tmp_archive), *(str(o) for o in objects)], check=True)

        defined = nm_defined_extern_symbols(nm, tmp_archive)
        required = {
            "_qcom_usb_debug_" + suffix
            for suffix in (
                "init",
                "write",
                "putc",
                "poll",
                "panic_prepare",
                "panic_drain",
                "stop",
                "get_status",
                "control_start",
                "control_take_reboot",
                "control_arm_reboot",
                "control_take_diag",
                "control_poll_diag",
                "control_run_diag",
                "control_complete_diag",
                "control_reboot_failed",
                "wait_drained",
                "register_screenshot",
                "register_framebuffer",
            )
        }
        missing = sorted(required - defined)
        if missing:
            raise RuntimeError(f"missing required public exports in {archive_out.name}: {missing}")

        shutil.copy2(tmp_archive, archive_out)

    report = {
        "archive": archive_out.name,
        "archive_sha256": hashlib.sha256(archive_out.read_bytes()).hexdigest(),
        "compile_record_sha256": hashlib.sha256(rec_bytes).hexdigest(),
        "log_buffer_bytes": LOG_BUFFER_BYTES,
        "units": list(UNITS),
        "glue": args.glue.name if args.glue is not None else None,
    }
    (out_dir / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(archive_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
