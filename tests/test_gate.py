from sshot.gate import CaptureGate, GateReason


def test_active_when_enabled_and_no_foreign():
    gate = CaptureGate(user_enabled=True, auto_yield=True, foreign_running=False)
    assert gate.effective_enabled is True
    assert gate.reason is GateReason.ACTIVE


def test_yielded_when_foreign_and_auto():
    gate = CaptureGate(user_enabled=True, auto_yield=True, foreign_running=True)
    assert gate.effective_enabled is False
    assert gate.reason is GateReason.YIELDED


def test_manual_override_can_ignore_foreign():
    gate = CaptureGate(user_enabled=True, auto_yield=False, foreign_running=True)
    assert gate.effective_enabled is True
    assert gate.reason is GateReason.ACTIVE


def test_user_paused_wins_over_foreign():
    gate = CaptureGate(user_enabled=False, auto_yield=True, foreign_running=True)
    assert gate.effective_enabled is False
    assert gate.reason is GateReason.USER_PAUSED
