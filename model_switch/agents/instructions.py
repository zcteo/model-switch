from __future__ import annotations

from pathlib import Path

# importlib.resources.files（以及 pathlib 风格 API）是 Python 3.9+ 才有的；
# 3.8 退回到等价的 read_text，保证包内 AGENTS.md 在旧版本也能读取。
try:  # Python >= 3.9
    from importlib.resources import files as _resources_files

    def _read_bundled() -> str:
        return (
            _resources_files(PACKAGE)
            .joinpath(INSTRUCTIONS_RESOURCE)
            .read_text(encoding="utf-8")
        )

except ImportError:  # Python 3.8
    from importlib import resources as _resources

    def _read_bundled() -> str:
        return _resources.read_text(PACKAGE, INSTRUCTIONS_RESOURCE)

from ..storage import atomic_write
from .registry import list_agents

# 共享指令的唯一真源：仓库根的 AGENTS.md，随包分发（根目录保留一个指向它的软链）。
INSTRUCTIONS_RESOURCE = "AGENTS.md"
PACKAGE = "model_switch"

# 追加到目标文件里的标记块；块内内容由 ms 维护，块外是用户自己的内容。
BLOCK_BEGIN = "<!-- model-switch:begin -->"
BLOCK_END = "<!-- model-switch:end -->"
BLOCK_NOTE = "<!-- 本块由 ms 自动维护，块内内容会在下次运行 ms 时被覆盖 -->"


def source_text() -> str | None:
    """读取包内共享指令；包被裁剪掉该文件时返回 None。"""
    try:
        return _read_bundled()
    except (FileNotFoundError, IsADirectoryError, ModuleNotFoundError, OSError, TypeError):
        return None


def _block(text: str) -> str:
    body = text.strip("\n")
    return f"{BLOCK_BEGIN}\n{BLOCK_NOTE}\n\n{body}\n{BLOCK_END}\n"


def _merge(existing: str, block: str) -> str:
    """把标记块替换进已有内容；没有标记块时追加到末尾。"""
    begin = existing.find(BLOCK_BEGIN)
    if begin != -1:
        end = existing.find(BLOCK_END, begin)
        end = len(existing) if end == -1 else end + len(BLOCK_END)
        head, tail = existing[:begin], existing[end:]
        # 统一块前后的空行分隔，保证重复同步得到逐字节一致的结果。
        head = head.rstrip("\n") + "\n\n" if head.strip() else ""
        tail = "\n\n" + tail.lstrip("\n") if tail.strip() else ""
        return head + block + tail

    if not existing.strip():
        return block
    return existing.rstrip("\n") + "\n\n" + block


def sync_agent_instructions() -> list[Path]:
    """把共享指令同步进各 agent 原生目录的全局指令文件，返回本次写入的文件。

    已有内容不会被丢弃：指令放在 `<!-- model-switch:begin/end -->` 标记块里，
    已有标记块时只替换块内容，没有标记块时追加到文件末尾。
    """
    text = source_text()
    if text is None:
        return []

    block = _block(text)
    written: list[Path] = []
    for adapter in list_agents():
        target = adapter.instructions_path()
        if target is None:
            continue
        if target.is_symlink():
            # 保留软链本身，写入它指向的真实文件。
            target = target.resolve()
        try:
            existing = target.read_text(encoding="utf-8")
        except FileNotFoundError:
            existing = ""
        except (OSError, UnicodeDecodeError):
            continue
        merged = _merge(existing, block)
        if merged == existing:
            continue
        atomic_write(target, merged)
        written.append(target)
    return written
