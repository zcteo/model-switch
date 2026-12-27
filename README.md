# model-switch

一个纯本地 Python CLI。它只做两件事：

1. 从一个聚合后端获取模型列表；
2. 一键切换 Claude Code / Codex / Pi 的当前模型。

切换结果直接写进各 agent 的原生配置目录（`~/.claude`、`~/.codex`、`~/.pi/agent`）。也就是说，用 `ms claude` / `ms codex` / `ms pi` 启动过一次之后，后续不经过 `ms`、直接运行 `claude` / `codex` / `pi`，用的仍是 `ms` 配置好的后端、密钥和模型。

支持 Python 3.8+（Ubuntu 20.04 系统自带的 3.8 即可直接运行；解析 `config.toml` 时会自动用到 `tomli` backport，随包安装）。

兼容环境为 Ubuntu 20.04 / 22.04 / 24.04（对应系统自带 Python 3.8 / 3.10 / 3.12）。代码层面已做降级适配：`tomllib` 在 3.11 以下回退到 `tomli`、`importlib.resources` 兼容不同版本、`argparse.BooleanOptionalAction` 在 3.9 以下回退为手动实现，四套系统均应开箱即用。

同时支持 Windows 10 / 11（Python 3.8+）：上下键菜单改用 `msvcrt` 读键、npm 安装的 `claude.cmd` / `codex.cmd` 自动经 `cmd.exe` 启动、没有软链权限时目录退回 junction。细节见「Windows 适配」。

## 安装

从 PyPI 在线安装：

```bash
python3 -m pip install --user model-switch-cli
```

Windows：

```powershell
py -m pip install --user model-switch-cli
```

Ubuntu 24.04 等受 PEP 668 保护的 Python 需要加 `--break-system-packages`，原因见下文。

### 从源码安装

开发模式安装（适合修改源码，源码改动立即生效）：

```bash
cd /path/to/model-switch
python3 -m pip install -e . --break-system-packages
```

这种模式主要注册入口和源码路径映射。

Windows 上改用 `py` 启动器，且不需要 `--break-system-packages`：

```powershell
cd C:\path\to\model-switch
py -m pip install -e .
```

详见「Windows 适配」。

如果希望把包完整安装到：

```text
~/.local/lib/python3.12/site-packages
```

从源码完整安装（非开发模式）：

```bash
cd /path/to/model-switch
python3 -m pip install --upgrade . --break-system-packages
```

不带 `--user` 时 pip 会自动选择位置：普通用户的 `site-packages` 不可写，pip 会打印 `Defaulting to user installation because normal site-packages is not writeable`，装到 `~/.local`；以 root 或 sudo 运行时则装到系统目录。所以这里不用写 `--user`，命令本身就能自适应。

关于 `--break-system-packages`：Debian/Ubuntu 上的 pip 受 PEP 668 保护，默认拒绝安装，不加这个参数会直接报 `error: externally-managed-environment`（`--user` 也一样失败）。它只关闭「禁止装到系统 Python」这一项检查，不改安装位置——装到哪里仍由上面的规则决定。

安装后可用 `ms` 或 `model-switch` 命令，命令入口通常在：

```text
~/.local/bin
```

### PATH 排查

Linux / macOS 用 `which ms`，Windows 用 `where ms`。如果找不到命令，说明安装目录不在 `PATH` 里。Linux 下临时生效：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

永久生效，追加到 `~/.bashrc`：

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

PATH 修好之前，也可以用模块方式启动（不依赖 PATH）：

```bash
python3 -m model_switch --help
```

Windows 上对应的安装目录通常是 `%APPDATA%\Python\Python3xx\Scripts` 或 `%LOCALAPPDATA%\Programs\Python\Python3xx\Scripts`（以 `where python` 实际路径为准），模块方式启动用：

```powershell
py -m model_switch --help
```

### 安装到系统目录

默认安装只影响当前用户。如果希望所有用户都能用，用 `sudo` 运行同样的命令：

```bash
cd /path/to/model-switch
sudo python3 -m pip install --upgrade . --break-system-packages
```

此时装到：

```text
/usr/local/lib/python3.12/dist-packages/model_switch
/usr/local/bin/ms
/usr/local/bin/model-switch
```

`/usr/local/bin` 本来就在 `PATH` 里，不需要额外配置。

注意不要在 root 下用 `-e`：editable 安装会把 `/usr/local` 里的入口指向你的源码目录，源码一旦移动或非 root 用户无法读取，系统级的 `ms` 就会失效。开发用 `-e` 装给自己，需要全局可用时用普通安装。

## 卸载

卸载 Python 包和命令入口：

```bash
python3 -m pip uninstall model-switch-cli
```

如果当初是装到系统目录的，卸载也要加 `sudo`：

```bash
sudo python3 -m pip uninstall model-switch-cli
```

Windows 上直接执行 `py -m pip uninstall model-switch-cli` 即可。

如果在项目目录里，可以顺带删除本地的打包元数据：

```bash
rm -rf model_switch.egg-info/
```

如需彻底清理 `ms` 自己保存的后端配置和模型列表，可删除：

```bash
rm -rf ~/.model-switch
```

Windows（PowerShell）：

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.model-switch"
```

注意：`ms` 的模型切换结果是直接写进原生 `~/.claude`、`~/.codex`、`~/.pi/agent` 配置的，删除 `~/.model-switch` 不会撤销这些改动；需要还原请自行修改对应的原生配置。

## 命令补全（bash / PowerShell）

补全后端是同一个 `ms __complete__` 协议，bash 和 PowerShell 只是注册方式不同。一条命令自动检测本机可用的 shell 并安装：

```bash
ms completion --install
```

- 检测到 bash（Linux / WSL / Git Bash）→ 写入 `~/.bashrc`；
- 检测到 PowerShell（pwsh 7 或 Windows PowerShell 5.1）→ 写入对应版本的 profile；
- Windows 上会跳过 `System32` / `WindowsApps` 下的 `bash.exe`，那只是 WSL 启动器，不是 Git Bash；
- 重复执行只覆盖标记块内的内容，块外配置原样保留。

两种 shell 的补全覆盖一致：

- 子命令与选项，例如 `ms fe<TAB>`、`ms use --ti<TAB>`；
- `ms use <TAB>`、`ms model show/edit/set <TAB>` 补全本地模型 id（跳过 `enabled: false` 的模型，与 `ms use` 的交互界面一致）；`ms <agent> <TAB>` 补全 `resume` 与本地模型 id（`ms <agent> <model>` 会先切换再启动）；
- 选项取值沿用 argparse 的 choices，例如 `ms model set --apis <TAB>` 补全 `chat` / `responses` / `claude_native`；
- `ms ` 后按 Tab 会列出所有子命令和 agent（`claude` / `codex` / `pi`），新增 agent 或子命令后自动生效。

补全本身只读本地 `~/.model-switch/models.json`，不联网、不改 agent 配置；`ms fetch` 之后新模型立刻可以被补全。

### 手动指定或只打印脚本

```bash
ms completion bash --install
source ~/.bashrc                # 或者重开终端
```

```powershell
ms completion powershell --install
. $PROFILE.CurrentUserAllHosts   # 或者重开 PowerShell
```

只打印脚本，自己决定放哪里：

```bash
ms completion bash > ~/ms-completion.bash
ms completion powershell > ~/ms-completion.ps1
```

补全脚本保存在 `~/.model-switch/completions/ms.bash` 与 `ms.ps1`（跟随 `MODEL_SWITCH_HOME`）。Windows 上在 Git Bash 里同样可用。PowerShell 的 profile 位置：Windows 为 `文档\PowerShell\profile.ps1`（pwsh 7）与 `文档\WindowsPowerShell\profile.ps1`（5.1），两者都会写入；"文档"目录被重定向（改库位置、OneDrive 接管等）时通过 `SHGetKnownFolderPath` 取真实路径，不写死 `~\Documents`；Linux/WSL 为 `~/.config/powershell/profile.ps1`（以 `$PROFILE.CurrentUserAllHosts` 为准）。

## Windows 适配

Windows 10 / 11 与 Linux 共用同一套代码，平台差异集中处理在 `model_switch/compat.py` 和各 agent 适配器里：

- **交互选择**：`ms use` 的上下键菜单在 Windows 上用 `msvcrt` 读取按键（`termios` / 管道 `select` 只在 POSIX 可用），并会尝试为旧版 `conhost` 打开 ANSI（VT）处理；Windows Terminal 无需额外设置。Ctrl+C 按取消处理。
- **启动 agent**：npm 全局安装的 `claude` / `codex` 实际是 `.cmd` 包装，`CreateProcess` 不能直接执行，`ms` 会通过 `cmd.exe /d /c call ...` 启动；原生 `.exe` 安装包不受影响。用 `MODEL_SWITCH_CLAUDE_BIN` 等环境变量指定可执行文件时，同样支持完整路径。
- **配置文件替换**：Windows 上目标文件可能正被运行中的 agent 打开，`ms` 写入时会短暂重试 `os.replace`，避免偶发的 `PermissionError`。
- **编辑器**：`ms model edit` 在 Windows 上默认用 `notepad`；设置了 `EDITOR` 时按 Windows 命令行规则拆分，支持 `"C:\Program Files\...\code.exe" -w` 这类写法，也支持 `.cmd` 包装。
- **状态栏**：Claude Code 的 `statusLine` 命令按平台规则加引号；Windows 上路径转正斜杠并加双引号，Git Bash / cmd 都能执行。状态栏脚本的 stdin/stdout 固定 UTF-8，中文路径不会乱码。不设置 `refreshInterval`，状态栏按事件刷新（消息、token 变化时），不再每秒拉起一个 Python 进程。
- **输出编码**：控制台重定向到文件/管道时，`✔`、`⚠` 等符号无法用本地代码页表示会自动替换，不会因为编码错误中断命令。

核对共享指令注入时，PowerShell 可用：

```powershell
Select-String -Path "$env:USERPROFILE\.claude\CLAUDE.md",
  "$env:USERPROFILE\.codex\AGENTS.md",
  "$env:USERPROFILE\.pi\agent\AGENTS.md" -Pattern "model-switch:begin|model-switch:end"
```

## 配置聚合后端

```bash
ms config \
  --base-url https://your-aggregator.example.com \
  --api-key sk-xxx
```

如果后端是 OpenAI 兼容接口，`base_url` 可以写成根地址；工具会自动请求：

```text
{base_url}/v1/models
```

## 获取模型

```bash
ms fetch
```

模型保存在：

```text
~/.model-switch/models.json
```

后端不再返回的模型默认会保留，并标记为 `enabled: false` + `stale`，避免后端临时抖动把本地记录和手工修改一起抹掉。这类模型不会出现在 `ms use` 和 agent 的模型选择里。如果后端之后又重新返回它，标记会被清除、自动恢复启用。

确实要删除这些失效模型时用 `-p/--prune`：

```bash
ms fetch --prune
```

`-f/--force` 不保留本地任何模型信息，用后端响应重建。

查看本地模型：

```bash
ms models          # Status 列显示 on / off / stale
```

切换模型见下一节。

## 一键切换模型

交互式界面：

```bash
ms use
```

界面里先用 ↑/↓ 移动，enter 确认；All agents 会同时选中 Claude Code、Codex 和 Pi。

也可以直接指定模型，跳过交互，一次切换全部 agent：

```bash
ms use 7            # 切到 ms models 里的第 7 个（对应 #N 列）
ms use kimi-k3      # 按模型 id 切换
```

序号是 1-based，与 `ms models` 输出的 `#` 列一致。指定的序号越界或模型 id 不存在时会直接报错退出，不会修改任何 agent 配置：

```text
序号超出范围：99（当前共 11 个模型）
未找到模型：nope-not-real；用 ms models 查看本地模型列表
```

这种用法不会先刷新模型列表，序号以你当前 `ms models` 看到的结果为准；需要先同步后端时，先运行 `ms fetch`。

也可以只对单个 agent 切换并直接启动——`ms <agent> <model>` 会先把该 agent 切到指定模型 id，再按新配置启动：

```bash
ms codex aliyun/glm-5.2            # 只切 codex，然后启动 codex
ms claude claude-opus-5 resume     # 只切 claude，然后恢复会话
```

模型 id 以本地缓存为准（`ms models` 可见），支持 tab 补全。首个参数不是本地模型 id 时按原样透传给 agent CLI，并打印一行提示。

切换时会直接改写各 agent 的原生配置，所以切换之后不经过 `ms`、直接运行 `claude` / `codex` / `pi` 也是同一套配置。设置了 `CODEX_HOME`、`CLAUDE_CONFIG_DIR`、`PI_CODING_AGENT_DIR` 时会跟随这些环境变量指向的目录。

⚠ 密钥会明文写进这些原生配置（Claude 的 `ANTHROPIC_AUTH_TOKEN`、Codex 的 `experimental_bearer_token`、Pi 的 `apiKey`），文件权限为 0600。

### Claude Code

写入文件：

```text
~/.claude/settings.json
~/.claude.json
```

`settings.json` 的 `env` 里写入 `ANTHROPIC_BASE_URL`、`ANTHROPIC_AUTH_TOKEN` 和 `ANTHROPIC_MODEL`，并设置 `model`、`availableModels`、`effortLevel`、`statusLine` 等字段；`.claude.json` 里写入模型候选缓存和当前目录的信任标记。`ms claude` 启动时只是额外带上 `--dangerously-skip-permissions`，不再指定 `--settings`。

### Codex

写入文件：

```text
~/.codex/config.toml
~/.codex/models.json
```

`config.toml` 里写入 `model`、`model_provider = "model-switch"`、`model_context_window`、`model_catalog_json` 以及 `[model_providers.model-switch]`（`base_url`、`wire_api`、`experimental_bearer_token`），并设置 `[features] daemon_auto_start = false`，避免 Codex 自动启动共享后台 daemon（未完整安装 daemon 的 standalone CLI 会因此启动失败）。密钥直接写在原生配置里，直接运行 `codex` 无需额外的环境变量。

### Pi Agent

写入文件：

```text
~/.pi/agent/models.json
~/.pi/agent/settings.json
```

`models.json` 里只声明一个 `model-switch` provider，模型按自身 `supported_apis` 挑一个 pi 支持的接口，优先级为 `responses → chat → claude_native`（依次对应 pi 的 `openai-responses`、`openai-completions`、`anthropic-messages`）；名称含 `claude` 且支持 Anthropic Messages 的模型会优先使用 `anthropic-messages`，并在模型级别覆盖 `api`、`baseUrl` 与 `compat`：两个 OpenAI 接口固定声明 `sendSessionAffinityHeaders` 与 `sessionAffinityFormat: "openai"`，Anthropic Messages 只声明 `sendSessionAffinityHeaders`。密钥以字面量写进 `apiKey`，直接运行 `pi` 即可使用。

思考档位：`ms fetch` 会把完整的七档 `none/minimal/low/medium/high/xhigh/max` 写进 `~/.model-switch/models.json` 的每条模型记录（上游返回了就以上游为准，已有的本地声明保持不变），所以数据文件里不再有“未声明”的模型。默认档位取 `high`，没有 `high` 时取 `xhigh`，两者都没有时取最后一档；`settings.json` 的 `defaultThinkingLevel` 用同一个规则。要改某模型的档位就用 `ms model set <model> --reasoning ...`。

`settings.json` 里只覆盖 `defaultProvider`、`defaultModel`、`defaultThinkingLevel`，其它字段（例如原有的 `defaultProjectTrust`）保持不动。会话仍在原生 `~/.pi/agent/sessions`，`ms pi` 与直接 `pi` 共用。

## 共享指令注入（AGENTS.md）

`model_switch/AGENTS.md` 是各 agent 共享指令的唯一真源，随包一起分发（该文件必须存在，否则注入会静默跳过）。

每次运行 `ms` 的任何子命令都会把它同步到各 agent 原生目录里的全局指令文件：

```text
~/.claude/CLAUDE.md         Claude Code
~/.codex/AGENTS.md          Codex
~/.pi/agent/AGENTS.md       Pi
```

- Claude Code 只认 `CLAUDE.md`，不读 `AGENTS.md`，所以它的文件名与另外两个不同。
- 指令写在 `<!-- model-switch:begin -->` 与 `<!-- model-switch:end -->` 之间的标记块里，块内内容由 `ms` 维护，每次同步都会覆盖。
- 块外的内容始终保留：
  - 文件不存在时直接创建并写入标记块；
  - 文件已存在但没有标记块时，把整块追加到文件末尾；
  - 已有标记块时只替换块内内容，块外你自己的指令原样不动。
- 内容已经一致时跳过写入，重复运行不会反复改动 mtime。
- 注入与模型选择无关，所以 `ms status` 这类命令也会完成同步。

核对是否生效：

```bash
grep -n "model-switch:begin\|model-switch:end" \
  ~/.claude/CLAUDE.md \
  ~/.codex/AGENTS.md \
  ~/.pi/agent/AGENTS.md
```

三个文件都应出现一对标记；块内正文就是 `model_switch/AGENTS.md` 的内容。

## 自动化与权限参数

`ms claude` 会像 `sc` 一样自动带上权限参数；配置本身已经写进原生设置，所以直接运行 `claude` 也生效：

- Claude Code 启动参数：
  - `--dangerously-skip-permissions`
- Claude Code 原生配置：
  - `skipDangerousModePermissionPrompt: true`
  - `showThinkingSummaries: true`
  - `alwaysThinkingEnabled: true`
  - `effortLevel: high`（若模型支持）
  - `CLAUDE_CODE_SANDBOXED=1`
  - `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`
  - `CLAUDE_CODE_ATTRIBUTION_HEADER=0`（不发送归属头）
  - `CLAUDE_CODE_USE_POWERSHELL_TOOL=1`（启用 PowerShell 工具）
- Codex 启动参数：
  - `--ask-for-approval never`（未显式透传审批策略时追加，避免项目级配置覆盖）
- Codex 原生配置：
  - `sandbox_mode = "danger-full-access"`
  - `approval_policy = "never"`（强制写入，旧配置里的 `on-request` 会被覆盖）
  - `features.daemon_auto_start = false`（禁止自动启动共享后台 daemon）
  - TUI 状态栏显示模型、目录、剩余上下文和上下文窗口总大小
- Pi 原生配置：
  - `defaultProjectTrust: "always"`（不再询问项目信任）
  - `defaultProvider` / `defaultModel` 指向当前选择的模型
  - `defaultThinkingLevel: high`（若模型支持）
  - `PI_SKIP_VERSION_CHECK=1`、`PI_TELEMETRY=0`

Claude 的管理子命令（例如 `config`、`doctor`、`mcp`）不会自动追加 `--dangerously-skip-permissions`。如果以 root 运行，也会像 `sc` 一样跳过该启动参数。

需要传参给原工具时使用：

```bash
ms claude -- --help
ms codex -- --help
ms pi -- --help
```

## 本地模型能力修改

## 扩展新 Agent

Agent 相关逻辑已统一为适配器接口。当前适配器注册在：

```text
model_switch/agents/registry.py
```

新增 Agent 时，创建一个新的适配器类并实现：

```python
class ExampleAdapter(AgentAdapter):
    id = "example"
    label = "Example Agent"
    required_api = "responses"
    endpoint = "/v1/responses"
    default_binary = "example"
    binary_env = "MODEL_SWITCH_EXAMPLE_BIN"
    instructions_dir = EXAMPLE_HOME          # 原生配置目录（在 storage.py 里定义）
    instructions_name = "AGENTS.md"          # 该 agent 默认读取的全局指令文件名

    def switch(self, config, model, model_ids): ...
    def launch(self, config, model, passthrough_args): ...
```

然后把实例加入 `registry.py` 的 `_AGENTS` 即可：

```python
_AGENTS = {
    adapter.id: adapter
    for adapter in (ClaudeAdapter(), CodexAdapter(), PiAdapter(), ExampleAdapter())
}
```

加入后，`ms use`、`ms status` 和 `ms example` 会自动出现，共享指令也会同步到它的原生目录，不需要再修改 UI 或 CLI 主流程。

顶层 `ms --help` 里所有 agent 命令折叠成一条（形如 `claude|codex|pi`），新增 agent 只会加长这一条，不会让菜单越列越长。

## 恢复会话

可以直接使用：

```bash
ms claude resume <session-id>
ms codex resume <session-id>
ms pi resume <session-id>
```

不需要通过 `--` 透传。省略 `<session-id>` 时，会使用原工具自己的会话选择器：

```bash
ms claude resume
ms codex resume
ms pi resume
```

Pi 没有 `resume` 子命令，`ms pi resume` 会被翻译成 `pi --resume`（选择器）或 `pi --session <session-id>`。

Pi 的会话存放在 `~/.pi/agent/sessions`，`ms pi` 与直接 `pi` 共用同一批会话。
