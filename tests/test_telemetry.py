from flowstate.telemetry import system_snapshot


def test_system_snapshot_returns_expected_fields():
    result = system_snapshot()
    assert "cpu_percent" in result
    assert "memory_percent" in result
    assert "gpu" in result
