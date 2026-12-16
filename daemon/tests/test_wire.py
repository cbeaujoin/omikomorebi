"""The first-load wiring: symlinks, the user unit, and the off switch.

Every test runs against the sandbox's XDG homes. `wire.run` is the only
subprocess seam, so a fake systemctl records the calls without touching the
machine.
"""

import json
import os
import socket
import subprocess
import threading
from pathlib import Path

import pytest

from omikomorebi.setup import wire


@pytest.fixture(autouse=True)
def sandbox_bin(sandbox, monkeypatch):
    bin_home = sandbox / "bin-home"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_home))
    # Never send a real desktop notification from a test.
    monkeypatch.setattr(wire.shutil, "which", lambda name: None)
    return bin_home


class FakeSystemctl:
    def __init__(self):
        self.calls = []
        self.link_works = True

    def __call__(self, argv, timeout=20):
        self.calls.append(list(argv))

        class Result:
            returncode = 0
            stdout = ""
            stderr = ""

        result = Result()
        if "link" in argv:
            if not self.link_works:
                result.returncode = 1
                result.stderr = "unit is masked"
                return result
            unit = wire.user_unit()
            unit.parent.mkdir(parents=True, exist_ok=True)
            target = Path(argv[argv.index("link") + 1])
            if unit.is_symlink() or unit.exists():
                unit.unlink()
            unit.symlink_to(target)
        if "disable" in argv:
            # `systemctl disable` undoes a unit linked with `systemctl link`:
            # it removes the symlink as well as the wants entry. The fake
            # models that, so `off` cannot silently uninstall the service.
            unit = wire.user_unit()
            if unit.is_symlink():
                unit.unlink()
        if "is-enabled" in argv:
            result.stdout = "enabled"
        if "is-active" in argv:
            result.stdout = "active"
        return result

    def verbs(self):
        return [call[2] for call in self.calls if call[:2] == ["systemctl", "--user"]]


@pytest.fixture
def systemctl(monkeypatch):
    fake = FakeSystemctl()
    monkeypatch.setattr(wire, "run", fake)
    return fake


def test_auto_links_the_cli_and_the_unit_once(systemctl):
    assert wire.auto() == 0
    assert wire.ctl_link().is_symlink()
    assert wire.ctl_link().resolve() == wire.CTL.resolve()
    assert wire.wire_link().is_symlink()
    assert wire.wire_link().resolve() == wire.WIRE.resolve()
    assert wire.user_unit().is_symlink()
    assert wire.user_unit().resolve() == wire.UNIT.resolve()
    assert systemctl.verbs().count("link") == 1
    assert "daemon-reload" in systemctl.verbs()
    assert "enable" in systemctl.verbs()

    # A second shell start is a no-op for the unit; the link is already ours.
    before = len(systemctl.calls)
    assert wire.auto() == 0
    assert "link" not in systemctl.verbs()[before:]
    assert "enable" in systemctl.verbs()[before:]


def test_auto_respects_the_off_marker(systemctl, sandbox_bin):
    wire.off_marker().parent.mkdir(parents=True, exist_ok=True)
    wire.off_marker().write_text("off\n")
    assert wire.auto() == 0
    # The CLI is still linked; the service is left alone.
    assert wire.ctl_link().is_symlink()
    assert not wire.user_unit().exists()
    assert systemctl.calls == []


def test_off_records_the_marker_and_stops_the_unit(systemctl):
    assert wire.auto() == 0
    assert wire.off() == 0
    assert wire.off_marker().exists()
    assert "disable" in systemctl.verbs()
    assert wire.status()["service"] == "off"


def test_off_keeps_the_unit_definition(systemctl):
    # `disable` unlinks a unit that `link` created; off must stop and
    # disable the service without uninstalling it, or `on` cannot start it.
    assert wire.auto() == 0
    assert wire.off() == 0
    assert wire.user_unit().is_symlink()
    assert wire.user_unit().resolve() == wire.UNIT.resolve()


def test_on_clears_the_marker_and_starts_again(systemctl):
    assert wire.auto() == 0
    assert wire.off() == 0
    assert wire.on() == 0
    assert not wire.off_marker().exists()
    assert wire.status()["service"] == "on"


def test_start_starts_the_service_for_a_summon(systemctl):
    assert wire.main(["start"]) == 0
    assert systemctl.calls == [["systemctl", "--user", "start", "omikomorebi"]]


def test_start_respects_the_off_marker(systemctl):
    """A summon, a bar click or the boot fallback must not undo `off`."""
    assert wire.auto() == 0
    assert wire.off() == 0
    before = len(systemctl.calls)
    assert wire.main(["start"]) == 0
    assert systemctl.calls[before:] == []
    assert wire.on() == 0
    assert wire.main(["start"]) == 0
    assert systemctl.calls[-1] == ["systemctl", "--user", "start", "omikomorebi"]


def test_ctl_link_never_replaces_a_real_file(sandbox_bin):
    link = wire.ctl_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.write_text("#!/bin/sh\necho mine\n")
    problem = wire.ensure_ctl_link()
    assert problem is not None and "real file" in problem
    assert link.read_text() == "#!/bin/sh\necho mine\n"


def test_ctl_link_leaves_someone_elses_link_alone(sandbox_bin, sandbox):
    link = wire.ctl_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    elsewhere = sandbox / "elsewhere-ctl"
    elsewhere.write_text("mine\n")
    link.symlink_to(elsewhere)
    problem = wire.ensure_ctl_link()
    assert problem is not None and "leaving it alone" in problem
    assert link.resolve() == elsewhere.resolve()


def test_ctl_link_repairs_its_own_dangling_link(sandbox_bin):
    link = wire.ctl_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(wire.PLUGIN / "bin" / "gone")
    assert wire.ensure_ctl_link() is None
    assert link.resolve() == wire.CTL.resolve()


def test_ctl_link_repairs_a_link_left_by_an_old_plugin_folder(sandbox_bin, sandbox):
    # Reinstalled elsewhere (or moved between a dev checkout and the
    # marketplace path): the old folder is gone, the link still names it.
    link = wire.ctl_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(sandbox / "old-plugin" / "bin" / "omikomorebi-ctl")
    assert wire.ensure_ctl_link() is None
    assert link.resolve() == wire.CTL.resolve()


def test_ctl_link_leaves_a_dead_foreign_link_alone(sandbox_bin, sandbox):
    # Dead, but not a plugin CLI (and a sibling folder whose name merely
    # starts with the plugin path is not the plugin).
    link = wire.ctl_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    foreign = Path(str(wire.PLUGIN) + "-old") / "my-ctl"
    link.symlink_to(foreign)
    problem = wire.ensure_ctl_link()
    assert problem is not None and "leaving it alone" in problem
    assert Path(os.readlink(link)) == foreign


def test_the_wire_helper_is_linked_even_with_the_service_off(systemctl):
    # `omikomorebi-wire on` is how the user undoes `off`: it must be on PATH.
    wire.off_marker().parent.mkdir(parents=True, exist_ok=True)
    wire.off_marker().write_text("off\n")
    assert wire.auto() == 0
    assert wire.wire_link().resolve() == wire.WIRE.resolve()
    assert wire.WIRE.is_file()
    assert wire.status()["wireTarget"].endswith("bin/omikomorebi-wire")


def test_wire_link_never_replaces_a_real_file(sandbox_bin):
    link = wire.wire_link()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.write_text("#!/bin/sh\necho mine\n")
    problems = wire.ensure_bin_links()
    assert len(problems) == 1 and "real file" in problems[0]
    assert link.read_text() == "#!/bin/sh\necho mine\n"
    # The CLI link is still made; one bad link does not block the other.
    assert wire.ctl_link().resolve() == wire.CTL.resolve()


def test_a_dead_unit_symlink_is_cleaned(systemctl):
    unit = wire.user_unit()
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.symlink_to(wire.PLUGIN / "systemd" / "gone.service")
    assert wire.auto() == 0
    assert unit.is_symlink()
    assert unit.resolve() == wire.UNIT.resolve()


def test_a_manual_unit_copy_is_enabled_not_relinked(systemctl):
    unit = wire.user_unit()
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.write_text("[Unit]\nDescription=mine\n")
    assert wire.auto() == 0
    assert "link" not in systemctl.verbs()
    assert "enable" in systemctl.verbs()
    assert unit.is_symlink() is False
    assert "mine" in unit.read_text()


def test_a_failing_link_is_reported(systemctl):
    systemctl.link_works = False
    assert wire.auto() == 1


@pytest.fixture
def notifications(monkeypatch):
    sent = []
    monkeypatch.setattr(wire.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(
        wire.subprocess, "run", lambda argv, **kwargs: sent.append(list(argv))
    )
    return sent


def test_a_voice_failure_never_raises_the_service_notification(
    systemctl, notifications, capsys
):
    # Typed in a terminal: the problem goes to stderr, nothing else.
    assert wire.voice_verify() == 1
    assert "no voice install recorded" in capsys.readouterr().err
    assert notifications == []
    # So a real wiring failure later in the same login is still shown.
    systemctl.link_works = False
    assert wire.auto() == 1
    assert len(notifications) == 1
    assert "Omikomorebi could not start its service" in notifications[0]


def test_a_wiring_failure_is_notified_once_per_login(systemctl, notifications):
    systemctl.link_works = False
    assert wire.auto() == 1
    assert wire.auto() == 1
    assert len(notifications) == 1


def _wire_everything(systemctl):
    """auto, plus what `enable` and skills-on add, as on a real install."""
    from omikomorebi.agent import skills

    assert wire.auto() == 0
    wire.wants_link().parent.mkdir(parents=True, exist_ok=True)
    wire.wants_link().symlink_to(wire.UNIT)
    skill = skills.link_for(skills.OWN)
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.symlink_to(skills.OURS)
    return [
        wire.ctl_link(),
        wire.wire_link(),
        wire.user_unit(),
        wire.wants_link(),
        skill,
    ]


def test_uninstall_stops_the_service_and_removes_every_link(systemctl):
    links = _wire_everything(systemctl)
    before = len(systemctl.calls)
    assert wire.uninstall() == 0
    assert ["systemctl", "--user", "disable", "--now", "omikomorebi"] in (
        systemctl.calls[before:]
    )
    assert "daemon-reload" in systemctl.verbs()[before:]
    for link in links:
        assert not link.is_symlink() and not link.exists(), link


def test_uninstall_leaves_foreign_links_and_real_files(systemctl, sandbox):
    from omikomorebi.agent import skills

    mine = sandbox / "my-ctl"
    mine.write_text("mine\n")
    wire.ctl_link().parent.mkdir(parents=True, exist_ok=True)
    wire.ctl_link().symlink_to(mine)
    unit = wire.user_unit()
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.write_text("[Unit]\nDescription=mine\n")
    skill = skills.link_for(skills.OWN)
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.symlink_to(sandbox)
    wire.uninstall()
    assert wire.ctl_link().is_symlink() and mine.exists()
    assert "mine" in unit.read_text()
    assert skill.is_symlink()


def test_unwire_only_dead_keeps_live_links(systemctl, monkeypatch, sandbox):
    links = _wire_everything(systemctl)
    # The plugin folder as it is: every link is live, so nothing goes.
    assert wire.unwire(only_dead=True) == []
    assert all(link.is_symlink() for link in links)
    # The folder deleted under a running daemon: every link now dangles.
    gone = sandbox / "removed-plugin"
    for link in links:
        target = Path(os.readlink(link))
        link.unlink()
        link.symlink_to(gone / target.relative_to(wire.PLUGIN))
    monkeypatch.setattr(wire, "PLUGIN", gone)
    assert sorted(wire.unwire(only_dead=True)) == sorted(str(link) for link in links)
    assert not any(link.is_symlink() for link in links)


def test_plugin_removed_reads_the_manifest(monkeypatch, sandbox):
    assert wire.plugin_removed() is False
    monkeypatch.setattr(wire, "PLUGIN", sandbox / "removed-plugin")
    assert wire.plugin_removed() is True


class FakeDaemon:
    """A daemon socket that answers `status` with the given code."""

    def __init__(self, code):
        self.code = code
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(os.path.join(os.environ["XDG_RUNTIME_DIR"], "omikomorebi.sock"))
        self.server.listen(4)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn:
                conn.makefile("r").readline()
                reply = {"ok": True, "state": "idle"}
                if self.code is not None:
                    reply["code"] = self.code
                conn.sendall((json.dumps(reply) + "\n").encode())

    def close(self):
        self.server.close()


@pytest.mark.parametrize(
    "running, restarts",
    [
        ("current", False),  # the daemon runs the files on disk
        ("old-code", True),  # `omarchy plugin update` changed them under it
        (None, True),  # a daemon from before the fingerprint: stale too
    ],
)
def test_auto_restarts_a_daemon_running_old_code(systemctl, running, restarts):
    code = wire.config.code_fingerprint() if running == "current" else running
    fake = FakeDaemon(code)
    try:
        assert wire.auto() == 0
    finally:
        fake.close()
    assert ("try-restart" in systemctl.verbs()) is restarts


def test_auto_never_restarts_when_nothing_answers(systemctl):
    assert wire.auto() == 0
    assert "try-restart" not in systemctl.verbs()


def test_auto_never_restarts_a_service_switched_off(systemctl):
    wire.off_marker().parent.mkdir(parents=True, exist_ok=True)
    wire.off_marker().write_text("off\n")
    fake = FakeDaemon("old-code")
    try:
        assert wire.auto() == 0
    finally:
        fake.close()
    assert "try-restart" not in systemctl.verbs()


def test_the_fingerprint_follows_the_code(sandbox):
    root = sandbox / "plugin"
    (root / "daemon" / "omikomorebi").mkdir(parents=True)
    (root / "tools" / "voice" / "tts").mkdir(parents=True)
    module = root / "daemon" / "omikomorebi" / "loops.py"
    module.write_text("A = 1\n")
    worker = root / "tools" / "voice" / "tts" / "kokoro_worker.py"
    worker.write_text("W = 1\n")
    first = wire.config.code_fingerprint(root)
    assert wire.config.code_fingerprint(root) == first
    module.write_text("A = 2\n")
    second = wire.config.code_fingerprint(root)
    assert second != first
    worker.write_text("W = 2\n")
    assert wire.config.code_fingerprint(root) != second


def test_auto_refreshes_a_stale_provisioned_worker(systemctl, sandbox):
    root = wire.voice_root()
    root.mkdir(parents=True)
    (root / "kokoro_worker.py").write_text("# the 1.0.0 worker\n")
    assert wire.auto() == 0
    source = wire.WORKER_SOURCES["kokoro_worker.py"]
    assert (root / "kokoro_worker.py").read_bytes() == source.read_bytes()
    # A worker that was never provisioned is not created.
    assert not (root / "pocket_worker.py").exists()


def test_status_json_has_the_shape_the_settings_card_reads(systemctl):
    assert wire.auto() == 0
    info = wire.status()
    assert info["ok"] is True
    assert info["service"] == "on"
    assert info["enabled"] is True
    assert info["active"] is True
    assert info["unitLinked"] is True
    assert info["ctlTarget"].endswith("bin/omikomorebi-ctl")
    # The --json flag prints the same object, one line.
    json.dumps(info)


def test_status_handles_a_missing_systemd(monkeypatch, sandbox_bin):
    def boom(*args, **kwargs):
        raise OSError("no systemd here")

    monkeypatch.setattr(wire, "run", boom)
    info = wire.status()
    assert info["enabled"] is False
    assert info["active"] is False
    assert info["ok"] is True


# ------------------------------------------------------------- the voice stack


def test_voice_status_on_a_fresh_machine(sandbox):
    info = wire.voice_status()
    assert info["ok"] is False
    assert info["venv"] is False
    assert info["worker"] is False
    assert info["modelSize"] == 0
    assert info["voiceNames"] == []


def test_voice_setup_refuses_without_uv(sandbox, capsys):
    assert wire.voice_setup("fp32") == 1
    assert "uv is not installed" in capsys.readouterr().err


def test_voice_verify_reports_a_missing_install(sandbox, capsys):
    assert wire.voice_verify() == 1
    assert "run voice setup" in capsys.readouterr().err


def test_voice_verify_checks_every_recorded_asset(sandbox, capsys):
    root = wire.voice_root()
    model = root / "models" / "kokoro-v1.0.onnx"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"model")
    digest = wire._sha256(model)
    wire.voice_manifest_path().write_text(
        json.dumps(
            {
                "assets": {
                    "model": {"path": str(model), "size": 5, "sha256": digest}
                }
            }
        )
    )
    # The model is fine; the venv and the worker are still missing.
    assert wire.voice_verify() == 1
    err = capsys.readouterr().err
    assert "model:" not in err
    assert "venv missing" in err
    # A tampered file is caught by the checksum.
    model.write_bytes(b"modem")
    assert wire.voice_verify() == 1
    assert "sha256 mismatch" in capsys.readouterr().err


def test_voice_remove_only_touches_its_own_files(sandbox):
    root = wire.voice_root()
    models = root / "models"
    models.mkdir(parents=True)
    model = models / "kokoro-v1.0.onnx"
    model.write_bytes(b"model")
    stranger = models / "my-voice.onnx"
    stranger.write_bytes(b"mine")
    (root / "kokoro_worker.py").write_text("")
    (root / "venv" / "bin").mkdir(parents=True)
    (root / "venv" / "bin" / "python").write_text("")
    wire.voice_manifest_path().write_text(
        json.dumps(
            {
                "assets": {
                    "model": {"path": str(model), "size": 5, "sha256": "x"}
                }
            }
        )
    )
    assert wire.voice_remove() == 0
    assert not model.exists()
    assert not (root / "kokoro_worker.py").exists()
    assert not wire.voice_manifest_path().exists()
    assert not (root / "venv").exists()
    # The user's own voice is not ours to delete.
    assert stranger.is_file()


def test_pocket_catalog_covers_every_upstream_voice():
    names = set(wire.POCKET_VOICES)
    assert len(wire.POCKET_VOICES) == 27
    assert {
        "alba",
        "cosette",
        "daan",
        "estelle",
        "giovanni",
        "jean",
        "juergen",
        "lola",
        "rafael",
    } <= names
    # Each catalog id has a pinned asset hash and destination.
    assert set(wire.POCKET_ASSETS) == {"model", "tokenizer"} | names


def test_pocket_voice_labels_carry_the_upstream_language():
    assert wire.pocket_voice_label("marius") == "marius (English)"
    assert wire.pocket_voice_label("giovanni") == "giovanni (Italian)"
    assert wire.pocket_voice_label("estelle") == "estelle (French)"
    assert wire.pocket_voice_label("daan") == "daan (Dutch)"
    assert wire.pocket_voice_label("rafael") == "rafael (Portuguese)"
    assert wire.pocket_voice_label("cosette") == "cosette (English)"


def _tiny_pocket_assets(sandbox, monkeypatch):
    """Replace the real ~225 MB pins with three tiny, hash-checked files."""
    source = sandbox / "pocket-download"
    records = {}
    for label, relative in (
        ("model", "model.safetensors"),
        ("tokenizer", "tokenizer.json"),
        ("marius", "voices/marius.safetensors"),
    ):
        hf_path = "languages/english/" + relative
        content = label.encode()
        path = source / hf_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        records[label] = (hf_path, len(content), wire._sha256(path), relative)
    monkeypatch.setattr(wire, "POCKET_ASSETS", records)
    monkeypatch.setattr(wire, "POCKET_VOICES", ("marius",))
    return source


def _pocket_run_spy(monkeypatch):
    """Record subprocesses; the CPU-index check and the smoke both succeed."""

    class Result:
        returncode = 0
        stdout = '{"ok": true, "duration": 0.2}'
        stderr = ""

    calls = []

    def fake_run(argv, timeout=20):
        calls.append(list(argv))
        result = Result()
        # The venv probe lists NVIDIA distributions; a clean venv prints none.
        if any("distributions" in str(arg) for arg in argv):
            result.stdout = ""
        return result

    monkeypatch.setattr(wire, "run", fake_run)
    return calls


def test_pocket_status_on_a_fresh_machine(sandbox):
    info = wire.pocket_status()
    assert info["ok"] is False
    assert info["modelSize"] == 0
    assert info["worker"] is False
    assert info["voices"] == []


def test_pocket_space_preflight_counts_only_missing_files(sandbox, monkeypatch):
    _tiny_pocket_assets(sandbox, monkeypatch)
    root = wire.voice_root()
    (root / "venv" / "bin").mkdir(parents=True)
    python = root / "venv" / "bin" / "python"
    python.write_text("")
    # An existing venv needs only the copy headroom and absent tiny pins.
    assert wire._pocket_space_needed(python) < 1 << 30
    pocket = wire._pocket_dir()
    for _label, (_name, size, _digest, relative) in wire.POCKET_ASSETS.items():
        dest = pocket / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"x" * size)
    assert wire._pocket_space_needed(python) == 256 * (1 << 20)
    # A machine without the venv also budgets for CPU torch.
    python.unlink()
    assert wire._pocket_space_needed(python) >= 2 * (1 << 30)


def test_pocket_setup_refuses_without_uv(sandbox, capsys):
    assert wire.pocket_setup() == 1
    assert "uv is not installed" in capsys.readouterr().err


def test_pocket_setup_uses_the_cpu_index_and_pinned_offline_assets(
    sandbox, monkeypatch, capsys
):
    source = _tiny_pocket_assets(sandbox, monkeypatch)
    calls = _pocket_run_spy(monkeypatch)
    monkeypatch.setattr(wire.shutil, "which", lambda name: "/bin/uv" if name == "uv" else None)
    root = wire.voice_root()
    (root / "venv" / "bin").mkdir(parents=True)
    (root / "venv" / "bin" / "python").write_text("")

    assert wire.pocket_setup(from_dir=str(source)) == 0
    assert "pocket ready (1 voices)" in capsys.readouterr().err
    install = next(call for call in calls if "pip" in call)
    assert install[install.index("--index") + 1] == wire.POCKET_CPU_INDEX
    assert "--index-url" not in install
    assert str(wire.POCKET_REQUIREMENTS) in install
    assert any("distributions" in str(arg) for call in calls for arg in call)
    assert any("--smoke" in call for call in calls)

    info = wire.pocket_status()
    assert info["ok"] is True
    assert info["voices"] == ["marius"]
    assert info["source"] == "local"
    manifest = wire.voice_manifest()
    assert set(manifest["pocket_assets"]) == {"model", "tokenizer", "marius"}
    config_text = (wire._pocket_dir() / "english.yaml").read_text()
    assert "__POCKET_" not in config_text
    assert str(wire._pocket_dir() / "model.safetensors") in config_text
    assert (root / "pocket_worker.py").is_file()


def test_pocket_verify_checks_assets_config_and_worker(sandbox, monkeypatch, capsys):
    source = _tiny_pocket_assets(sandbox, monkeypatch)
    _pocket_run_spy(monkeypatch)
    monkeypatch.setattr(wire.shutil, "which", lambda name: "/bin/uv" if name == "uv" else None)
    root = wire.voice_root()
    (root / "venv" / "bin").mkdir(parents=True)
    (root / "venv" / "bin" / "python").write_text("")
    assert wire.pocket_setup(from_dir=str(source)) == 0
    capsys.readouterr()

    assert wire.pocket_verify() == 0
    assert "assets.json" in capsys.readouterr().out

    model = wire._pocket_dir() / "model.safetensors"
    model.write_bytes(b"modem")  # same size, different hash
    assert wire.pocket_verify() == 1
    assert "pocket model: sha256 mismatch" in capsys.readouterr().err

    model.write_bytes(b"model")
    (wire._pocket_dir() / "english.yaml").write_text("weights_path: __POCKET_MODEL__\n")
    assert wire.pocket_verify() == 1
    assert "unresolved placeholder" in capsys.readouterr().err


def test_pocket_remove_only_touches_its_own_files(sandbox, monkeypatch, capsys):
    source = _tiny_pocket_assets(sandbox, monkeypatch)
    _pocket_run_spy(monkeypatch)
    monkeypatch.setattr(wire.shutil, "which", lambda name: "/bin/uv" if name == "uv" else None)
    root = wire.voice_root()
    (root / "venv" / "bin").mkdir(parents=True)
    (root / "venv" / "bin" / "python").write_text("")
    assert wire.pocket_setup(from_dir=str(source)) == 0
    capsys.readouterr()

    foreign = wire._pocket_dir() / "my-voice.safetensors"
    foreign.write_bytes(b"mine")
    manifest = wire.voice_manifest()
    manifest["voice_names"] = ["af_heart"]
    wire._write_voice_manifest(manifest)

    assert wire.pocket_remove() == 0
    assert not (wire._pocket_dir() / "model.safetensors").exists()
    assert not (root / "pocket_worker.py").exists()
    assert foreign.is_file()
    assert wire.voice_manifest()["voice_names"] == ["af_heart"]
    assert "pocket_assets" not in wire.voice_manifest()
    assert wire.pocket_status()["ok"] is False


def test_wakeword_install_copies_a_trained_model_and_lists_it(sandbox, capsys):
    source = sandbox / "trained"
    source.mkdir()
    (source / "model.onnx").write_bytes(b"onnx-head")
    meta = {
        "id": "ghostmi",
        "label": "Ghostmi",
        "recommended_threshold": 0.85,
        "metrics": {"recall": 0.9558, "fa_per_hour": 0.0},
    }
    (source / "meta.json").write_text(json.dumps(meta))

    assert wire.wakeword_install(str(source)) == 0
    target = wire.voice_root() / "wakewords" / "ghostmi"
    assert (target / "model.onnx").read_bytes() == b"onnx-head"
    assert json.loads((target / "meta.json").read_text())["label"] == "Ghostmi"

    capsys.readouterr()
    assert wire.wakeword_list() == 0
    out = capsys.readouterr().out
    assert "ghostmi" in out
    assert "threshold=0.85" in out
    assert "recall=0.9558" in out


def test_wakeword_install_rejects_a_folder_without_meta(sandbox, capsys):
    source = sandbox / "trained"
    source.mkdir()
    (source / "model.onnx").write_bytes(b"onnx-head")

    assert wire.wakeword_install(str(source)) == 1
    assert "needs model.onnx and meta.json" in capsys.readouterr().err
    assert not (wire.voice_root() / "wakewords" / "ghostmi").exists()


def test_the_entry_points_use_the_system_python():
    """`#!/usr/bin/env python3` resolves a mise shim on PATH, which refuses to
    run inside the plugin folder (its mise.toml is untrusted there)."""
    for script in (wire.CTL, wire.PLUGIN / "bin" / "omikomorebi-wire"):
        assert script.read_text().splitlines()[0] == "#!/usr/bin/python3", script.name



def test_auto_warns_about_a_stale_action(monkeypatch, tmp_path):
    monkeypatch.setattr(wire, "ensure_bin_links", lambda: [])
    monkeypatch.setattr(wire, "refresh_workers", lambda: None)
    monkeypatch.setattr(wire, "restart_if_stale", lambda: None)
    monkeypatch.setattr(wire, "ensure_unit", lambda: None)
    monkeypatch.setattr(wire, "_report_wiring", lambda problems: 0)
    monkeypatch.setattr(wire.polkit, "installed", lambda: True)
    monkeypatch.setattr(wire.polkit, "current", lambda: False)
    assert wire.main(["auto"]) == 0


def test_polkit_status_and_verbs(monkeypatch, tmp_path, capsys):
    actions = tmp_path / "actions"
    source = tmp_path / "src" / wire.polkit.POLICY
    source.parent.mkdir(parents=True)
    source.write_text("<policyconfig/>")
    monkeypatch.setattr(wire.polkit, "POLICY_DIR", actions)
    monkeypatch.setattr(wire.polkit, "SOURCE", source)
    assert wire.main(["polkit", "status"]) == 0
    assert "not installed" in capsys.readouterr().out

    run = []

    def fake(argv):
        run.append(argv)
        actions.mkdir(parents=True, exist_ok=True)
        (actions / wire.polkit.POLICY).write_text("<policyconfig/>")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(wire, "run", fake)
    assert wire.main(["polkit", "install"]) == 0
    assert run and run[0][:2] == ["sudo", "install"]
    assert wire.polkit.installed() is True
