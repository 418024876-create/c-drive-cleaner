# 磁盘清理目标详细参考

## 一、低风险清理项（可安全清理）

### 1. 临时文件
| 目录 | 说明 |
|------|------|
| `%TEMP%` | 用户临时文件，应用关闭后可安全删除 |
| `C:\Windows\Temp` | 系统临时文件 |
| `C:\Windows\Prefetch` | 预读取文件，系统会自动重建 |

### 2. 浏览器缓存
| 目录 | 说明 |
|------|------|
| `%LOCALAPPDATA%\Google\Chrome\User Data\Default\Cache` | Chrome缓存 |
| `%LOCALAPPDATA%\Google\Chrome\User Data\Default\Code Cache` | Chrome代码缓存 |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Cache` | Edge缓存 |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Code Cache` | Edge代码缓存 |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\GPUCache` | Edge GPU缓存 |
| `%LOCALAPPDATA%\Mozilla\Firefox\Profiles\*\cache2` | Firefox缓存 |

> 清理后首次访问网页会稍慢，不影响书签、密码、历史记录。建议只清理Cache/Code Cache/GPUCache子目录，不删整个User Data

### 3. 缩略图缓存
| 目录 | 说明 |
|------|------|
| `%LOCALAPPDATA%\Microsoft\Windows\Explorer\thumbcache_*` | 文件资源管理器缩略图 |

> 清理后打开含图片/视频的文件夹会重新生成缩略图

### 4. 错误报告和日志
| 目录 | 说明 |
|------|------|
| `%PROGRAMDATA%\Microsoft\Windows\WER` | Windows错误报告 |
| `C:\Windows\Logs` | Windows日志文件 |
| `C:\Windows\Minidump` | 崩溃转储文件 |
| `C:\Windows\MEMORY.DMP` | 内存转储文件（如存在） |

### 5. 回收站
| 位置 | 说明 |
|------|------|
| `X:\$Recycle.Bin` | 各盘回收站文件，清空后不可恢复 |

### 6. 旧系统备份
| 目录 | 说明 |
|------|------|
| `C:\Windows.old` | 旧Windows系统备份，确认不需要后可删除 |

## 二、中风险清理项（谨慎清理）

### 1. Windows更新缓存
| 目录 | 说明 |
|------|------|
| `C:\Windows\SoftwareDistribution\Download` | 已下载的更新包 |
| `C:\Windows\SoftwareDistribution\DeliveryOptimization` | 传递优化缓存 |
| `C:\Windows\Installer` | Windows安装器缓存 |

> **推荐使用 `cleanmgr.exe`（磁盘清理）清理此类文件**，直接删除可能导致更新异常或软件无法卸载

### 2. 系统大文件（可通过系统设置调整）
| 文件 | 说明 |
|------|------|
| `C:\hiberfil.sys` | 休眠文件，关闭休眠可释放：`powercfg /h off` |
| `C:\pagefile.sys` | 页面文件（虚拟内存），可调整大小或移到其他盘 |
| `C:\swapfile.sys` | 交换文件 |

### 3. 应用缓存
| 目录 | 说明 |
|------|------|
| `%LOCALAPPDATA%\npm-cache` | npm包缓存，清理后重新下载 |
| `%LOCALAPPDATA%\pip\Cache` | pip包缓存，清理后重新下载 |
| `%LOCALAPPDATA%\Yarn\Cache` | yarn包缓存 |
| `%LOCALAPPDATA%\pnpm-cache` | pnpm包缓存 |
| `%USERPROFILE%\.m2\repository` | Maven依赖缓存 |
| `%USERPROFILE%\.gradle\caches` | Gradle构建缓存 |
| `%USERPROFILE%\.cargo\registry` | Rust Cargo缓存 |
| `%USERPROFILE%\.conda\pkgs` | Conda包缓存 |

> 开发工具缓存清理后，下次使用会重新下载，不影响功能

### 4. 通讯/办公应用缓存
| 目录 | 说明 |
|------|------|
| `%LOCALAPPDATA%\微信\Files` | 微信缓存，**可能含聊天记录**，谨慎清理 |
| `%LOCALAPPDATA%\腾讯QQ` | QQ缓存 |
| `%LOCALAPPDATA%\DingTalk` | 钉钉缓存 |
| `%LOCALAPPDATA%\Bytedance\Feishu` | 飞书缓存 |
| `%LOCALAPPDATA%\企业微信` | 企业微信缓存 |
| `%LOCALAPPDATA%\Kingsoft\WPS Office` | WPS数据，含程序文件，**不建议整体删除** |

> 清理前确认不包含重要的聊天记录或工作文件

### 5. 浏览器用户数据（整体目录较大）
| 目录 | 说明 |
|------|------|
| `%LOCALAPPDATA%\Google\Chrome\User Data` | Chrome完整数据，建议只清理Cache子目录 |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data` | Edge完整数据，建议只清理Cache子目录 |

### 6. 其他盘缓存目录
非系统盘根目录下名称含 temp/cache/tmp/log/download/backup/备份/旧 的文件夹，可能为可清理缓存。

## 三、高风险项（需人工判断）

### 1. 用户大型文件夹
- 桌面、下载、文档、视频等用户数据
- 不可自动清理，仅做展示供参考
- 由用户决定哪些文件可以删除或迁移到其他盘

### 2. WinSxS组件存储
- `C:\Windows\WinSxS` — 含大量硬链接，显示大小远大于实际占用
- 仅可通过DISM清理：`dism /Online /Cleanup-Image /StartComponentCleanup /ResetBase`

### 3. 非系统盘大型文件夹
- 各盘根目录下的大文件夹，需人工判断是否可清理

## 四、系统内置清理工具

| 工具 | 启动方式 | 适用场景 |
|------|----------|----------|
| 磁盘清理 | `cleanmgr.exe` | 临时文件、更新缓存、系统错误报告 |
| 磁盘清理(系统文件) | `cleanmgr /sageset` | 安装器缓存、旧Windows更新 |
| 存储感知 | 设置→系统→存储 | 自动定期清理 |
| DISM | `dism /Online /Cleanup-Image /StartComponentCleanup` | 清理组件存储 |
| 存储设置 | 设置→系统→存储→临时文件 | 图形化清理界面 |

## 五、删除策略说明

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| 回收站 | 文件移至回收站，可恢复 | 优先使用 |
| 永久删除 | 直接删除，不可恢复 | 回收站失败时，经用户二次确认后使用 |

> 回收站在沙箱/受限环境下可能失败（SHFileOperationW返回错误），此时需回退到永久删除并通知用户。

## 六、安全红线

**绝对禁止删除的目录：**
- `C:\Windows\System32`
- `C:\Windows\SysWOW64`
- `C:\Program Files`（根目录）
- `C:\Program Files (x86)`（根目录）
- `C:\ProgramData`（根目录）
- `C:\Users`（根目录）
- `C:\Windows`（根目录）

**禁止删除的文件类型：**
- `.sys` `.dll` `.drv` `.inf`
