import json
from pathlib import Path

from sshot.config import AppConfig, load_config, save_config


def test_config_roundtrip(tmp_path: Path):
    path = tmp_path / "config.json"
    config = AppConfig(capture_enabled=False, auto_yield=False, yield_processes=["wechat", "QQ.exe"])
    saved = save_config(config, path)
    assert saved == path
    loaded = load_config(path)
    assert loaded.capture_enabled is False
    assert loaded.auto_yield is False
    assert loaded.yield_processes == ["wechat.exe", "QQ.exe"]


def test_broken_config_is_backed_up(tmp_path: Path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    config = load_config(path)
    assert config.capture_enabled is True
    backups = list(tmp_path.glob("config.json.broken-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "{not json"


def test_string_process_list_is_normalised():
    config = AppConfig(yield_processes="wechat, Weixin.exe，qq")
    assert config.yield_processes == ["wechat.exe", "Weixin.exe", "qq.exe"]


def test_unknown_keys_use_defaults(tmp_path: Path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"capture_enabled": "false", "auto_yield": 0}), encoding="utf-8")
    config = load_config(path)
    assert config.capture_enabled is False
    assert config.auto_yield is False
    assert config.save_dir


def test_legacy_notification_fields_are_ignored():
    config = AppConfig.from_dict({"notify_on_yield": True, "first_run": True})
    assert not hasattr(config, "notify_on_yield")
    assert not hasattr(config, "first_run")
