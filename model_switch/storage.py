from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .compat import replace_file

# model-switch 自身的后端配置与模型缓存。
HOME = Path(os.environ.get("MODEL_SWITCH_HOME", Path.home() / ".model-switch"))
CONFIG_FILE = HOME / "config.json"
MODELS_FILE = HOME / "models.json"

# 各 agent 的原生配置目录：ms 直接读写它们，不再另外维护一套隔离目录。
# 环境变量优先，与 agent 自身的解析规则保持一致（用户 export 过这些变量时，
# 子进程读到的也是同一份配置）。
CODEX_HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
CODEX_CATALOG = CODEX_HOME / "models.json"
CODEX_CONFIG = CODEX_HOME / "config.toml"

CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
CLAUDE_SETTINGS = CLAUDE_HOME / "settings.json"
CLAUDE_STATUSLINE = CLAUDE_HOME / "statusline.py"
# 未设置 CLAUDE_CONFIG_DIR 时，Claude Code 把 .claude.json 放在家目录。
CLAUDE_JSON = (
    CLAUDE_HOME / ".claude.json"
    if os.environ.get("CLAUDE_CONFIG_DIR")
    else Path.home() / ".claude.json"
)

PI_HOME = Path.home() / ".pi"
PI_AGENT_HOME = Path(os.environ.get("PI_CODING_AGENT_DIR") or PI_HOME / "agent")
PI_MODELS = PI_AGENT_HOME / "models.json"
PI_SETTINGS = PI_AGENT_HOME / "settings.json"


def ensure_home() -> Path:
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    return HOME


def read_json(path: Path, default: Any) -> Any:
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def atomic_write(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        # newline="\n"：Windows 上也不把 \n 转成 \r\n，保证生成物跨平台逐字节一致
        # （README 里的 md5/Get-FileHash 对比依赖这一点）。
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        replace_file(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def write_json(path: Path, data: Any) -> None:
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def load_config() -> dict[str, Any]:
    return read_json(CONFIG_FILE, {}) or {}


def save_config(config: dict[str, Any]) -> None:
    write_json(CONFIG_FILE, config)


def load_models() -> list[dict[str, Any]]:
    data = read_json(MODELS_FILE, {"models": []}) or {}
    return list(data.get("models", []))


def save_models(models: list[dict[str, Any]]) -> None:
    write_json(MODELS_FILE, {"models": models})


def find_model(model_id: str) -> dict[str, Any] | None:
    return next((m for m in load_models() if m.get("id") == model_id), None)
