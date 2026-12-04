"""bash tab 补全。

补全脚本本身很薄：每次按 Tab 时把已经敲好的词交给 `ms __complete__`，
由 Python 端直接遍历 argparse 的解析器结构生成候选。这样新增子命令、
选项或 agent 时无需同步维护第二份命令清单。

`__complete__` 是隐藏命令：它不在 argparse 里注册，main() 会在解析参数
之前拦截，因此不会出现在 `ms --help` 中，也不会触发 ensure_home、
共享指令同步等有副作用的初始化。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .compat import IS_WINDOWS
from .storage import HOME, atomic_write, load_models

COMPLETION_FILE = HOME / "completions" / "ms.bash"

# bashrc 里的标记块：与 AGENTS.md 注入一样只维护块内内容，块外用户配置不动。
BEGIN_MARKER = "# >>> model-switch completion >>>"
END_MARKER = "# <<< model-switch completion <<<"

# 补全脚本。`COMP_WORDS[0]` 用命令名本身调用，`ms` 和 `model-switch`
# 两个入口都能用；`--` 之后的词不会被 __complete__ 的参数解析误吞。
BASH_SCRIPT = r"""# bash completion for ms / model-switch
# 由 `ms completion bash` 生成；重新生成即可覆盖，无需手工修改。
_ms_completion() {
    local cur=${COMP_WORDS[COMP_CWORD]}
    local prev=("${COMP_WORDS[@]:1:COMP_CWORD-1}")
    local line

    COMPREPLY=()
    while IFS= read -r line; do
        [ -n "$line" ] && COMPREPLY+=("$line")
    done < <("${COMP_WORDS[0]}" __complete__ -- "${prev[@]}" "$cur" 2>/dev/null)

    # 唯一候选时补一个空格。compopt -o nospace 阻止 readline 再追加一次，
    # 否则会变成两个空格。
    if [ ${#COMPREPLY[@]} -eq 1 ]; then
        compopt -o nospace 2>/dev/null
        COMPREPLY[0]+=" "
    fi
}
complete -F _ms_completion ms
complete -F _ms_completion model-switch
"""


def bash_script() -> str:
    return BASH_SCRIPT


def _subparsers(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def _option_strings(parser: argparse.ArgumentParser) -> list[str]:
    options: list[str] = []
    for action in parser._actions:
        if action.help is argparse.SUPPRESS:
            continue
        options.extend(action.option_strings)
    return options


def _find_option(parser: argparse.ArgumentParser, flag: str) -> argparse.Action | None:
    for action in parser._actions:
        if flag in action.option_strings:
            return action
    return None


def _positional_choices(parser: argparse.ArgumentParser) -> list[str]:
    """位置参数声明的 choices，例如 `ms completion bash`。"""
    choices: list[str] = []
    for action in parser._actions:
        if not action.option_strings and action.choices:
            choices.extend(str(choice) for choice in action.choices)
    return choices


def model_id_candidates(cur: str) -> list[str]:
    """补全 `ms use` / `ms model ...` 的模型参数。

    只列出启用的模型：`ms use` 与 `ms models` 的交互界面同样会跳过
    `enabled: false` 的条目。补全阶段不联网、不刷新，只读本地缓存。
    """
    return [
        model_id
        for model_id in (
            str(model.get("id", "")) for model in load_models() if model.get("enabled", True)
        )
        if model_id and model_id.startswith(cur)
    ]


def _complete_tokens(parser: argparse.ArgumentParser, words: list[str], cur: str) -> list[str]:
    subs = _subparsers(parser)
    if subs:
        for index, word in enumerate(words):
            if word in subs:
                return _complete_tokens(subs[word], words[index + 1 :], cur)
        if cur.startswith("-"):
            return [option for option in _option_strings(parser) if option.startswith(cur)]
        return [name for name in subs if name.startswith(cur)]

    if cur.startswith("-"):
        return [option for option in _option_strings(parser) if option.startswith(cur)]

    # 上一个词是选项时，决定当前词是不是它的取值。
    if words:
        action = _find_option(parser, words[-1])
        if action is not None:
            choices = [str(choice) for choice in (action.choices or [])]
            if choices:
                return [choice for choice in choices if choice.startswith(cur)]
            # 需要自由取值的选项（--base-url、--timeout 等）不猜测；
            # 布尔开关 nargs=0，后面跟的是新的位置参数，继续往下补全。
            if action.nargs != 0:
                return []

    completer = getattr(parser, "_ms_completer", None)
    if completer is not None:
        return completer(words, cur)
    return [choice for choice in _positional_choices(parser) if choice.startswith(cur)]


def complete(parser: argparse.ArgumentParser, words: list[str], cur: str) -> list[str]:
    """返回当前输入位置的所有候选（words 不含命令名和正在输入的词）。"""
    try:
        candidates = _complete_tokens(parser, words, cur)
    except Exception:
        # 补全失败不应该影响命令行本身，静默返回空候选即可。
        return []
    # 去重并保持顺序，避免别名/重复定义造成的重复项。
    seen: set[str] = set()
    unique = []
    for candidate in candidates:
        if candidate not in seen:
            seen.add(candidate)
            unique.append(candidate)
    return unique


def complete_main(parser: argparse.ArgumentParser, argv: list[str]) -> None:
    """`ms __complete__ -- <已完成的词...> <当前词>` 的实现。"""
    args = argv[1:] if argv and argv[0] == "--" else argv
    cur = args[-1] if args else ""
    words = args[:-1]
    for candidate in complete(parser, words, cur):
        print(candidate)


def install_bash_completion() -> Path:
    """写入补全脚本，并在 ~/.bashrc 里挂上 source 行（幂等）。"""
    atomic_write(COMPLETION_FILE, bash_script(), mode=0o644)

    bashrc = Path.home() / ".bashrc"
    text = ""
    if bashrc.exists():
        text = bashrc.read_text(encoding="utf-8", errors="replace")

    # 路径用正斜杠 + 单引号，Git Bash 与 WSL 都能直接 source。
    quoted = "'" + COMPLETION_FILE.as_posix().replace("'", "'\\''") + "'"
    block = f"{BEGIN_MARKER}\n[ -f {quoted} ] && . {quoted}\n{END_MARKER}\n"

    if BEGIN_MARKER in text and END_MARKER in text:
        head, _, rest = text.partition(BEGIN_MARKER)
        _, _, tail = rest.partition(END_MARKER)
        new_text = head + block.rstrip("\n") + (tail or "\n")
    else:
        separator = "" if not text or text.endswith("\n") else "\n"
        new_text = text + separator + ("\n" if text else "") + block

    if new_text != text:
        bashrc.parent.mkdir(parents=True, exist_ok=True)
        # 保留用户原有的 .bashrc 权限，避免把 0600 的私密配置改成 0644。
        mode = (bashrc.stat().st_mode & 0o777) if bashrc.exists() else 0o644
        atomic_write(bashrc, new_text, mode=mode)

    print(f"✔ 已写入补全脚本：{COMPLETION_FILE}")
    if IS_WINDOWS:
        print("在 Git Bash 中执行 `source ~/.bashrc`（或重开终端）后生效。")
    else:
        print("已更新 ~/.bashrc；执行 `source ~/.bashrc` 或重开终端后生效。")
    return COMPLETION_FILE


def cmd_completion(args: argparse.Namespace) -> None:
    if getattr(args, "install", False):
        install_bash_completion()
        return
    sys.stdout.write(bash_script())
