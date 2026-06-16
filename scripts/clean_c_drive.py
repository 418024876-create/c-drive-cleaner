# -*- coding: utf-8 -*-
"""
磁盘清理执行脚本 - 安全清理指定目录
支持两种策略：
1. 回收站删除（优先，但沙箱环境可能失败）
2. 永久删除（需用户确认，回退方案）
"""

import os
import sys
import json
import shutil
import ctypes

# 禁止删除的目录根（绝对保护）
FORBIDDEN_PATHS = {
    r"C:\Windows\System32",
    r"C:\Windows\SysWOW64",
    r"C:\Windows\System",
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    r"C:\ProgramData",
    r"C:\Users",
    r"C:\Windows",
}

# 禁止删除的文件扩展名
FORBIDDEN_EXTENSIONS = {
    ".sys", ".dll", ".drv", ".inf",
}


def fmt(b):
    if b < 1024:
        return f"{b} B"
    if b < 1024 ** 2:
        return f"{b / 1024:.1f} KB"
    if b < 1024 ** 3:
        return f"{b / (1024 ** 2):.1f} MB"
    return f"{b / (1024 ** 3):.2f} GB"


def is_path_safe(path):
    """检查路径是否安全可操作"""
    norm = os.path.normpath(os.path.abspath(path)).upper()
    for forbidden in FORBIDDEN_PATHS:
        if norm == os.path.normpath(forbidden).upper():
            return False
    return True


def send_to_recycle_bin(path):
    """尝试将文件/目录移至回收站，返回是否成功"""
    try:
        from ctypes import wintypes

        class SHFILEOPSTRUCT(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("wFunc", ctypes.c_uint),
                ("pFrom", ctypes.c_wchar_p),
                ("pTo", ctypes.c_wchar_p),
                ("fFlags", wintypes.WORD),
                ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", ctypes.c_wchar_p),
            ]

        op = SHFILEOPSTRUCT()
        op.hwnd = 0
        op.wFunc = 3  # FO_DELETE
        op.pFrom = path + '\0'
        op.pTo = None
        op.fFlags = 0x40 | 0x10 | 0x04  # FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
        op.fAnyOperationsAborted = False
        op.hNameMappings = None
        op.lpszProgressTitle = None

        result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        return result == 0
    except Exception:
        return False


def permanent_delete_dir(path):
    """永久删除目录（shutil.rmtree），不可恢复"""
    try:
        shutil.rmtree(path)
        return True
    except Exception as e:
        return False


def permanent_delete_file(path):
    """永久删除单个文件"""
    try:
        os.remove(path)
        return True
    except Exception:
        return False


def clean_dir(path, method="recycle_bin", max_files=0):
    """
    清理指定目录
    method: "recycle_bin" (回收站) 或 "permanent" (永久删除)
    max_files: 0=不限制，N=最多处理N个文件后停止
    返回清理结果JSON
    """
    if not os.path.exists(path):
        return {"error": f"路径不存在: {path}"}

    if not is_path_safe(path):
        return {"error": f"禁止操作的系统目录: {path}"}

    deleted = []
    skipped = []
    errors = []
    freed = 0
    count = 0

    if os.path.isdir(path):
        # 如果目标是目录本身要删除
        if method == "recycle_bin":
            if send_to_recycle_bin(path):
                # 计算大小（在删除前无法精确获得，用扫描结果）
                return {"method": "recycle_bin", "deleted": path, "success": True}
            else:
                return {"method": "recycle_bin", "deleted": path, "success": False,
                        "message": "回收站操作失败，请使用永久删除（需用户确认）"}

        elif method == "permanent":
            # 先计算大小
            total_size = 0
            file_count = 0
            for root, dirs, files in os.walk(path):
                for f in files:
                    try:
                        total_size += os.path.getsize(os.path.join(root, f))
                        file_count += 1
                    except (PermissionError, OSError):
                        pass

            if permanent_delete_dir(path):
                return {
                    "method": "permanent",
                    "deleted": path,
                    "success": True,
                    "freed_bytes": total_size,
                    "freed_readable": fmt(total_size),
                    "file_count": file_count,
                }
            else:
                return {"method": "permanent", "deleted": path, "success": False,
                        "message": "永久删除失败，可能权限不足"}

    else:
        # 单文件
        try:
            sz = os.path.getsize(path)
        except (PermissionError, OSError):
            sz = 0

        ext = os.path.splitext(path)[1].lower()
        if ext in FORBIDDEN_EXTENSIONS:
            return {"error": f"禁止删除的文件类型: {ext}"}

        if method == "recycle_bin":
            if send_to_recycle_bin(path):
                return {"method": "recycle_bin", "deleted": path, "success": True,
                        "freed_bytes": sz, "freed_readable": fmt(sz)}
            else:
                return {"method": "recycle_bin", "deleted": path, "success": False}

        elif method == "permanent":
            if permanent_delete_file(path):
                return {"method": "permanent", "deleted": path, "success": True,
                        "freed_bytes": sz, "freed_readable": fmt(sz)}
            else:
                return {"method": "permanent", "deleted": path, "success": False}

    return {"deleted_count": len(deleted), "freed_bytes": freed, "freed_readable": fmt(freed)}


def run_dism_cleanup():
    """运行DISM组件清理"""
    import subprocess
    try:
        result = subprocess.run(
            ["DISM.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup", "/ResetBase"],
            capture_output=True, text=True, timeout=300
        )
        output = (result.stdout + result.stderr)[:500]
        if result.returncode == 0:
            return {"success": True, "message": "DISM 组件清理完成（含ResetBase）"}
        else:
            # 降级尝试不含ResetBase
            try:
                result2 = subprocess.run(
                    ["DISM.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
                    capture_output=True, text=True, timeout=300
                )
                if result2.returncode == 0:
                    return {"success": True, "message": "DISM 标准组件清理完成"}
                else:
                    return {"success": False, "error": output}
            except subprocess.TimeoutExpired:
                return {"success": False, "error": "DISM 执行超时"}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "DISM 执行超时"}
    except FileNotFoundError:
        return {"success": False, "error": "DISM.exe 未找到"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def empty_recycle_bin():
    """清空回收站"""
    try:
        result = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
        if result == 0:
            return {"success": True, "message": "回收站已清空"}
        else:
            return {"success": False, "error": f"API返回错误码: {result}",
                    "fallback": "请手动右键回收站→清空回收站，或使用PowerShell: Clear-RecycleBin -Force"}
    except Exception as e:
        return {"success": False, "error": str(e),
                "fallback": "请手动右键回收站→清空回收站"}


def run_disk_cleanup():
    """启动Windows自带磁盘清理工具"""
    try:
        os.startfile("cleanmgr.exe")
        return {"success": True, "message": "已启动Windows磁盘清理工具"}
    except Exception as e:
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python clean_c_drive.py <command> [args]")
        print("命令:")
        print("  clean_dir <path> [recycle_bin|permanent]  - 清理指定目录")
        print("  empty_recycle_bin                         - 清空回收站")
        print("  dism_cleanup                              - 运行DISM组件清理")
        print("  disk_cleanup                              - 启动Windows磁盘清理")
    sys.exit(1)

    command = sys.argv[1]

    if command == "clean_dir":
        if len(sys.argv) < 3:
            print("错误: 需要指定目录路径")
            sys.exit(1)
        path = sys.argv[2]
        method = sys.argv[3] if len(sys.argv) > 3 else "recycle_bin"
        result = clean_dir(path, method=method)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif command == "empty_recycle_bin":
        result = empty_recycle_bin()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif command == "dism_cleanup":
        result = run_dism_cleanup()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif command == "disk_cleanup":
        result = run_disk_cleanup()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    else:
        print(f"未知命令: {command}")
        sys.exit(1)
