# -*- coding: utf-8 -*-
"""
磁盘空间扫描脚本 - 统一入口
支持三种模式：quick（快速C盘）、deep（深度C盘）、all（全盘扫描）
输出统一JSON格式
"""

import os
import sys
import json
import shutil


def fmt(b):
    """格式化字节大小"""
    if b < 1024:
        return f"{b} B"
    if b < 1024 ** 2:
        return f"{b / 1024:.1f} KB"
    if b < 1024 ** 3:
        return f"{b / (1024 ** 2):.1f} MB"
    return f"{b / (1024 ** 3):.2f} GB"


def dir_size(path, max_depth=3, _d=0):
    """递归计算目录大小，限制深度"""
    total = 0
    file_count = 0
    try:
        for e in os.scandir(path):
            try:
                if e.is_file(follow_symlinks=False):
                    total += e.stat(follow_symlinks=False).st_size
                    file_count += 1
                elif e.is_dir(follow_symlinks=False) and _d < max_depth:
                    s, c = dir_size(e.path, max_depth, _d + 1)
                    total += s
                    file_count += c
            except (PermissionError, OSError):
                pass
    except (PermissionError, OSError):
        pass
    return total, file_count


def make_item(name, path, size_bytes, risk, category, description, file_count=0):
    """构造统一格式的扫描项"""
    return {
        "name": name,
        "path": path,
        "size_bytes": size_bytes,
        "size_readable": fmt(size_bytes),
        "file_count": file_count,
        "risk": risk,
        "category": category,
        "description": description,
    }


# ============================================================
# C盘快速扫描
# ============================================================

def scan_quick():
    """快速C盘扫描 - 仅覆盖常见临时文件和浏览器缓存"""
    items = []
    local = os.environ.get("LOCALAPPDATA", "")
    pdata = os.environ.get("PROGRAMDATA", r"C:\ProgramData")

    # 临时文件
    for name, path in [
        ("用户临时文件", os.environ.get("TEMP", "")),
        ("Windows临时文件", r"C:\Windows\Temp"),
        ("Windows预读取", r"C:\Windows\Prefetch"),
    ]:
        if path and os.path.isdir(path):
            s, c = dir_size(path, max_depth=2)
            if s > 0:
                items.append(make_item(name, path, s, "low", "temp", "临时文件，可安全清理", c))

    # 浏览器缓存
    for name, path in [
        ("Chrome缓存", os.path.join(local, r"Google\Chrome\User Data\Default\Cache")),
        ("Chrome Code Cache", os.path.join(local, r"Google\Chrome\User Data\Default\Code Cache")),
        ("Edge缓存", os.path.join(local, r"Microsoft\Edge\User Data\Default\Cache")),
        ("Edge Code Cache", os.path.join(local, r"Microsoft\Edge\User Data\Default\Code Cache")),
        ("Firefox缓存", os.path.join(local, r"Mozilla\Firefox\Profiles")),
    ]:
        if path and os.path.isdir(path):
            s, c = dir_size(path, max_depth=2)
            if s > 10 * 1024 * 1024:
                items.append(make_item(name, path, s, "low", "browser_cache", "浏览器缓存，清理后网页稍慢", c))

    # 缩略图缓存
    thumb_path = os.path.join(local, r"Microsoft\Windows\Explorer")
    if os.path.isdir(thumb_path):
        thumb_size = 0
        thumb_count = 0
        for f in os.listdir(thumb_path):
            if f.startswith("thumbcache_"):
                try:
                    thumb_size += os.path.getsize(os.path.join(thumb_path, f))
                    thumb_count += 1
                except (PermissionError, OSError):
                    pass
        if thumb_size > 0:
            items.append(make_item("缩略图缓存", thumb_path, thumb_size, "low", "thumbnail_cache",
                                   "缩略图缓存，清理后重新生成", thumb_count))

    # 回收站
    rb = r"C:\$Recycle.Bin"
    if os.path.isdir(rb):
        s, c = dir_size(rb, max_depth=2)
        if s > 0:
            items.append(make_item("回收站", rb, s, "low", "recycle_bin", "回收站文件，可清空", c))

    # 错误报告
    for name, path in [
        ("Windows错误报告", os.path.join(pdata, r"Microsoft\Windows\WER")),
        ("Windows日志", r"C:\Windows\Logs"),
    ]:
        if os.path.isdir(path):
            s, c = dir_size(path, max_depth=2)
            if s > 0:
                items.append(make_item(name, path, s, "low", "error_reports", "错误报告和日志，可安全清理", c))

    return items


# ============================================================
# C盘深度扫描
# ============================================================

def scan_deep():
    """深度C盘扫描 - 覆盖系统文件、应用缓存、用户数据等"""
    items = scan_quick()  # 包含快速扫描的所有项
    local = os.environ.get("LOCALAPPDATA", "")
    roam = os.environ.get("APPDATA", "")
    home = os.environ.get("USERPROFILE", "")
    pdata = os.environ.get("PROGRAMDATA", r"C:\ProgramData")

    # 系统大文件
    for name, path in [
        ("休眠文件", r"C:\hiberfil.sys"),
        ("页面文件", r"C:\pagefile.sys"),
        ("交换文件", r"C:\swapfile.sys"),
    ]:
        try:
            sz = os.path.getsize(path)
            if sz > 0:
                items.append(make_item(name, path, sz, "medium", "system_file",
                                       "系统文件，可通过关闭休眠/调整虚拟内存释放"))
        except (PermissionError, OSError):
            pass

    # Windows.old / 升级残留 + WinSxS
    for win_temp_path, win_temp_name, win_temp_desc in [
        (r"C:\Windows.old", "Windows.old", "旧Windows安装，升级后可删除"),
        (r"C:\$Windows.~BT", "$Windows.~BT", "Windows升级临时文件"),
        (r"C:\$Windows.~WS", "$Windows.~WS", "Windows升级临时文件"),
        (r"C:\$WINRE_BACKUP_PARTITION", "$WINRE_BACKUP_PARTITION", "Windows恢复分区备份"),
    ]:
        if os.path.isdir(win_temp_path):
            s, c = dir_size(win_temp_path, max_depth=3)
            if s > 0:
                items.append(make_item(win_temp_name, win_temp_path, s, "medium",
                                       "windows_upgrade_temp", win_temp_desc, c))

    # WinSxS 组件存储（DISM）
    winsxs = r"C:\Windows\WinSxS"
    if os.path.isdir(winsxs):
        try:
            ws_size = 0
            ws_count = 0
            for root, dirs, files in os.walk(winsxs):
                for f in files:
                    try:
                        fp = os.path.join(root, f)
                        if os.path.isfile(fp):
                            ws_size += os.path.getsize(fp)
                            ws_count += 1
                    except (PermissionError, OSError):
                        pass
            if ws_size > 0:
                items.append(make_item(
                    "WinSxS 组件存储", winsxs, ws_size, "high",
                    "dism_winsxs",
                    "Windows组件存储，不可直接删除。运行 DISM /StartComponentCleanup 可安全清理旧版本组件",
                    ws_count
                ))
        except (PermissionError, OSError):
            pass

    # Windows特殊目录
    for name, path in [
        ("Windows安装器缓存", r"C:\Windows\Installer"),
        ("Windows更新下载", r"C:\Windows\SoftwareDistribution\Download"),
        ("传递优化", r"C:\Windows\SoftwareDistribution\DeliveryOptimization"),
        ("Windows错误报告", os.path.join(pdata, r"Microsoft\Windows\WER")),
        ("Windows搜索索引", os.path.join(pdata, r"Microsoft\Search\Data")),
        ("崩溃转储", r"C:\Windows\Minidump"),
    ]:
        if os.path.isdir(path):
            s, c = dir_size(path, max_depth=2)
            if s > 5 * 1024 * 1024:
                items.append(make_item(name, path, s, "medium", "windows_special",
                                       "Windows系统目录，建议用磁盘清理工具处理", c))

    # 内存转储文件
    if os.path.isfile(r"C:\Windows\MEMORY.DMP"):
        try:
            sz = os.path.getsize(r"C:\Windows\MEMORY.DMP")
            if sz > 1024 * 1024:
                items.append(make_item("内存转储", r"C:\Windows\MEMORY.DMP", sz, "low",
                                       "windows_special", "崩溃转储文件，可安全删除"))
        except (PermissionError, OSError):
            pass

    # 深度AppData扫描
    appdata_targets = [
        # 浏览器
        ("Chrome用户数据", os.path.join(local, r"Google\Chrome\User Data"), "browser_data",
         "浏览器数据，可清理Cache/Code Cache/GPUCache子目录"),
        ("Edge用户数据", os.path.join(local, r"Microsoft\Edge\User Data"), "browser_data",
         "浏览器数据，可清理Cache/Code Cache/GPUCache子目录"),
        ("Firefox用户数据", os.path.join(local, r"Mozilla\Firefox\Profiles"), "browser_data",
         "浏览器数据，可清理cache2子目录"),
        # 通讯/社交
        ("微信缓存", os.path.join(local, r"微信\Files"), "app_cache", "微信缓存，清理前确认不含重要文件"),
        ("QQ缓存", os.path.join(local, r"腾讯QQ"), "app_cache", "QQ缓存，清理前确认不含重要文件"),
        ("钉钉缓存", os.path.join(local, r"DingTalk"), "app_cache", "钉钉缓存"),
        ("飞书缓存", os.path.join(local, r"Bytedance\Feishu"), "app_cache", "飞书缓存"),
        ("企业微信", os.path.join(local, r"企业微信"), "app_cache", "企业微信缓存"),
        # 开发工具
        ("npm缓存", os.path.join(local, r"npm-cache"), "dev_cache", "开发工具缓存，清理后下次使用会重新下载"),
        ("pip缓存", os.path.join(local, r"pip\Cache"), "dev_cache", "pip包缓存，清理后重新下载"),
        ("yarn缓存", os.path.join(local, r"Yarn\Cache"), "dev_cache", "yarn包缓存"),
        ("pnpm缓存", os.path.join(local, r"pnpm-cache"), "dev_cache", "pnpm包缓存"),
        ("Maven缓存", os.path.join(home, r".m2\repository"), "dev_cache", "Maven依赖缓存"),
        ("Gradle缓存", os.path.join(home, r".gradle\caches"), "dev_cache", "Gradle构建缓存"),
        ("Cargo缓存", os.path.join(home, r".cargo\registry"), "dev_cache", "Rust Cargo缓存"),
        ("Go模块缓存", os.path.join(home, r".cache\go-build"), "dev_cache", "Go构建缓存"),
        ("Conda缓存", os.path.join(home, r".conda\pkgs"), "dev_cache", "Conda包缓存"),
        # 编辑器
        ("VS Code缓存", os.path.join(local, r"Microsoft\VS Code\Cache"), "app_cache", "VS Code缓存"),
        ("VS Code CachedData", os.path.join(local, r"Microsoft\VS Code\CachedData"), "app_cache", "VS Code缓存数据"),
        ("VS Code扩展缓存", os.path.join(local, r"Microsoft\VS Code\CachedExtensionVSIXs"), "app_cache",
         "VS Code扩展安装包缓存"),
        ("Cursor缓存", os.path.join(local, r"Cursor\Cache"), "app_cache", "Cursor编辑器缓存"),
        ("Cursor CachedData", os.path.join(local, r"Cursor\CachedData"), "app_cache", "Cursor缓存数据"),
        # 其他应用
        ("Docker桌面", os.path.join(local, r"Docker"), "app_cache", "Docker数据，谨慎清理"),
        ("OneDrive缓存", os.path.join(local, r"Microsoft\OneDrive"), "app_cache", "OneDrive缓存"),
        ("Teams缓存", os.path.join(local, r"Microsoft\Teams"), "app_cache", "Teams缓存"),
        ("WPS缓存", os.path.join(local, r"Kingsoft\WPS Office"), "app_cache", "WPS Office数据"),
        ("搜狗输入法", os.path.join(local, r"Sogou"), "app_cache", "搜狗输入法缓存"),
        ("迅雷缓存", os.path.join(local, r"Thunder"), "app_cache", "迅雷下载缓存"),
        ("Steam缓存", os.path.join(local, r"Steam"), "app_cache", "Steam游戏数据"),
        ("Epic缓存", os.path.join(local, r"Epic Games"), "app_cache", "Epic游戏数据"),
    ]

    for name, path, cat, desc in appdata_targets:
        if path and os.path.isdir(path):
            s, c = dir_size(path)
            if s > 10 * 1024 * 1024:
                risk = "medium" if cat in ("browser_data", "app_cache") else "low"
                items.append(make_item(name, path, s, risk, cat, desc, c))

    # ProgramData
    for name, path in [
        ("Package缓存", os.path.join(pdata, r"Package Cache")),
        ("NuGet系统缓存", os.path.join(pdata, r"NuGet")),
    ]:
        if os.path.isdir(path):
            s, c = dir_size(path)
            if s > 10 * 1024 * 1024:
                items.append(make_item(name, path, s, "medium", "programdata", "系统级包缓存，谨慎清理", c))

    # 用户目录
    for d in ["Desktop", "Downloads", "Documents", "Videos", "Pictures", "Music", "3D Objects"]:
        p = os.path.join(home, d)
        if os.path.isdir(p):
            s, c = dir_size(p)
            if s > 50 * 1024 * 1024:
                items.append(make_item(f"用户: {d}", p, s, "high", "user_data",
                                       "用户数据，需人工判断是否迁移或删除", c))

    # 桌面/下载大文件
    for dn in ["Desktop", "Downloads"]:
        dp = os.path.join(home, dn)
        if not os.path.isdir(dp):
            continue
        big = []
        for e in os.scandir(dp):
            try:
                if e.is_file(follow_symlinks=False):
                    sz = e.stat(follow_symlinks=False).st_size
                    if sz > 100 * 1024 * 1024:
                        big.append({"name": e.name, "size": sz})
            except (PermissionError, OSError):
                pass
        if big:
            big.sort(key=lambda x: x["size"], reverse=True)
            total = sum(f["size"] for f in big)
            desc = "大文件: " + ", ".join(
                f["name"] + f"({fmt(f['size'])})" for f in big[:5])
            items.append(make_item(f"{dn}大文件({len(big)}个>100MB)", dp, total, "high",
                                   "big_files", desc))

    return items


# ============================================================
# 全盘扫描
# ============================================================

def scan_all_drives():
    """扫描所有驱动器"""
    # 先做C盘深度扫描
    c_items = scan_deep()

    # 发现所有驱动器
    drives = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = letter + ":\\"
        if os.path.isdir(root):
            try:
                t, u, f = shutil.disk_usage(root)
                drives.append({
                    "letter": letter, "root": root,
                    "total_gb": round(t / 1024 ** 3, 1),
                    "used_gb": round(u / 1024 ** 3, 1),
                    "free_gb": round(f / 1024 ** 3, 1),
                    "used_pct": round(u / t * 100, 1),
                })
            except (PermissionError, OSError):
                pass

    all_results = {}
    cache_keywords = ["temp", "cache", "tmp", "log", "download", "backup", "旧", "备份"]

    for drv in drives:
        letter = drv["letter"]
        root = drv["root"]

        if letter == "C":
            items = c_items
        else:
            items = []

            # 回收站
            rb = os.path.join(root, "$Recycle.Bin")
            if os.path.isdir(rb):
                s, c = dir_size(rb, max_depth=2)
                if s > 1024 * 1024:
                    items.append(make_item("回收站", rb, s, "low", "recycle_bin", "回收站文件，可清空", c))

            # 根目录大型文件夹
            try:
                for e in os.scandir(root):
                    if e.name in ("$Recycle.Bin", "System Volume Information", "$RECYCLE.BIN"):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            s, c = dir_size(e.path, max_depth=2)
                            if s > 100 * 1024 * 1024:
                                items.append(make_item(e.name, e.path, s, "high", "folder",
                                                       "大型文件夹，需人工判断", c))
                        elif e.is_file(follow_symlinks=False):
                            sz = e.stat(follow_symlinks=False).st_size
                            if sz > 100 * 1024 * 1024:
                                items.append(make_item(e.name, e.path, sz, "high", "big_file",
                                                       "大型文件，需人工判断"))
                    except (PermissionError, OSError):
                        pass
            except (PermissionError, OSError):
                pass

            # 缓存/临时关键词目录
            try:
                for e in os.scandir(root):
                    try:
                        if e.is_dir(follow_symlinks=False):
                            nl = e.name.lower()
                            if any(kw in nl for kw in cache_keywords):
                                s, c = dir_size(e.path, max_depth=2)
                                if s > 10 * 1024 * 1024:
                                    items.append(make_item(f"[缓存] {e.name}", e.path, s, "medium",
                                                           "cache_dir",
                                                           "名称含缓存关键词，可能可清理", c))
                    except (PermissionError, OSError):
                        pass
            except (PermissionError, OSError):
                pass

            # 子目录中的缓存
            try:
                for e in os.scandir(root):
                    if e.name in ("$Recycle.Bin", "System Volume Information", "$RECYCLE.BIN"):
                        continue
                    if not e.is_dir(follow_symlinks=False):
                        continue
                    try:
                        for sub in os.scandir(e.path):
                            try:
                                if sub.is_dir(follow_symlinks=False):
                                    nl = sub.name.lower()
                                    if any(kw in nl for kw in cache_keywords):
                                        s, c = dir_size(sub.path, max_depth=2)
                                        if s > 50 * 1024 * 1024:
                                            items.append(make_item(
                                                f"{e.name}/{sub.name}", sub.path, s, "medium",
                                                "sub_cache", "子目录缓存，可能可清理", c))
                            except (PermissionError, OSError):
                                pass
                    except (PermissionError, OSError):
                        pass
            except (PermissionError, OSError):
                pass

        items.sort(key=lambda x: x["size_bytes"], reverse=True)
        cleanable = sum(i["size_bytes"] for i in items if i["risk"] in ("low", "medium"))
        all_results[letter] = {
            "disk": drv,
            "items": items,
            "cleanable_bytes": cleanable,
            "cleanable_readable": fmt(cleanable),
        }

    return all_results


# ============================================================
# 主入口
# ============================================================

def main():
    mode = "deep"
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower().strip("--")

    if mode == "quick":
        items = scan_quick()
        disk = _get_c_disk_info()
        cleanable = sum(i["size_bytes"] for i in items if i["risk"] in ("low", "medium"))
        result = {
            "disk": disk,
            "items": items,
            "summary": {
                "total_items": len(items),
                "cleanable_bytes": cleanable,
                "cleanable_readable": fmt(cleanable),
                "low": len([i for i in items if i["risk"] == "low"]),
                "medium": len([i for i in items if i["risk"] == "medium"]),
                "high": len([i for i in items if i["risk"] == "high"]),
            }
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif mode == "deep":
        items = scan_deep()
        disk = _get_c_disk_info()
        cleanable = sum(i["size_bytes"] for i in items if i["risk"] in ("low", "medium"))
        result = {
            "disk": disk,
            "items": items,
            "summary": {
                "total_items": len(items),
                "cleanable_bytes": cleanable,
                "cleanable_readable": fmt(cleanable),
                "low": len([i for i in items if i["risk"] == "low"]),
                "medium": len([i for i in items if i["risk"] == "medium"]),
                "high": len([i for i in items if i["risk"] == "high"]),
            }
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif mode == "all":
        result = scan_all_drives()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    else:
        print(f"未知模式: {mode}，支持: quick / deep / all", file=sys.stderr)
        sys.exit(1)


def _get_c_disk_info():
    """获取C盘磁盘信息"""
    try:
        t, u, f = shutil.disk_usage("C:\\")
        return {
            "total_gb": round(t / 1024 ** 3, 2),
            "used_gb": round(u / 1024 ** 3, 2),
            "free_gb": round(f / 1024 ** 3, 2),
            "used_pct": round(u / t * 100, 1),
        }
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    main()
