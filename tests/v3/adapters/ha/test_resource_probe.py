"""A4 portable and Linux cgroup v2 resource measurement boundaries."""

import pytest

from custom_components.heima.v3.adapters.ha.resource_probe import (
    probe_runtime_resources,
    refresh_resource_health,
)
from custom_components.heima.v3.runtime.resource_health import RuntimeResourceHealthOwner


def test_linux_cgroup_v2_uses_lower_enforceable_cpu_limit_and_current_rss(tmp_path):
    cgroup = tmp_path / "cgroup"
    process = tmp_path / "proc"
    cgroup.mkdir()
    process.mkdir()
    files = {
        "cgroup.controllers": "cpu memory cpuset\n",
        "cpu.max": "150000 100000\n",
        "cpuset.cpus.effective": "0-3,6\n",
        "memory.max": "4096\n",
        "memory.current": "512\n",
        "memory.events": "oom 2\nlow 3\n",
        "cpu.pressure": "some avg10=1.25 avg60=0.00 total=1\n",
        "memory.pressure": "some avg10=0.50 avg60=0.00 total=1\n",
    }
    for name, content in files.items():
        (cgroup / name).write_text(content)
    (process / "statm").write_text("100 25 0 0 0 0 0\n")
    probe = probe_runtime_resources(
        cgroup_root=cgroup,
        process_root=process,
        monotonic_ns=10,
        process_cpu_ns=20,
        affinity_count=2,
        page_size=4096,
    )
    assert probe.source == "linux_cgroup_v2"
    assert probe.effective_cpu_capacity == 1.5
    assert probe.enforceable_memory_limit_bytes == 4096
    assert probe.cgroup_memory_current_bytes == 512
    assert probe.process_rss_bytes == 102400
    assert probe.cgroup_memory_events == (("low", 3), ("oom", 2))
    assert probe.cpu_pressure_avg10 == 1.25
    assert probe.memory_pressure_avg10 == 0.5
    assert probe.capabilities == frozenset(
        {
            "effective_cpu_capacity",
            "enforceable_memory_limit",
            "cgroup_memory_current",
            "process_rss",
            "process_cpu_time",
            "cgroup_memory_events",
            "cpu_pressure",
            "memory_pressure",
        }
    )


def test_unavailable_or_unbounded_cgroup_fields_are_absent(tmp_path):
    cgroup = tmp_path / "cgroup"
    cgroup.mkdir()
    (cgroup / "cgroup.controllers").write_text("cpu memory")
    (cgroup / "cpu.max").write_text("max 100000")
    (cgroup / "memory.max").write_text("max")
    probe = probe_runtime_resources(
        cgroup_root=cgroup,
        process_root=tmp_path / "missing",
        monotonic_ns=1,
        process_cpu_ns=2,
        affinity_count=3,
        page_size=4096,
    )
    assert probe.effective_cpu_capacity == 3.0
    assert probe.enforceable_memory_limit_bytes is None
    assert "enforceable_memory_limit" not in probe.capabilities
    assert probe.process_rss_bytes is None


def test_nested_cgroup_uses_stricter_ancestor_limits_and_leaf_measurements(tmp_path):
    cgroup = tmp_path / "cgroup"
    leaf = cgroup / "tenant" / "app"
    leaf.mkdir(parents=True)
    process = tmp_path / "proc"
    process.mkdir()
    (process / "cgroup").write_text("0::/tenant/app\n")
    (cgroup / "cgroup.controllers").write_text("cpu memory")
    (cgroup / "cpu.max").write_text("max 100000")
    (cgroup / "memory.max").write_text("16384")
    (leaf.parent / "cpu.max").write_text("75000 100000")
    (leaf.parent / "memory.max").write_text("8192")
    (leaf / "cpu.max").write_text("200000 100000")
    (leaf / "memory.max").write_text("max")
    (leaf / "memory.current").write_text("512")
    (leaf / "memory.events").write_text("oom 4")
    probe = probe_runtime_resources(
        cgroup_root=cgroup,
        process_root=process,
        monotonic_ns=1,
        process_cpu_ns=2,
        affinity_count=4,
        page_size=4096,
    )
    assert probe.effective_cpu_capacity == 0.75
    assert probe.enforceable_memory_limit_bytes == 8192
    assert probe.cgroup_memory_current_bytes == 512
    assert probe.cgroup_memory_events == (("oom", 4),)


@pytest.mark.parametrize("cpuset", ["0-2,2-4", "3-1", "0,a", "0-2-3"])
def test_invalid_cpuset_is_not_used_as_capacity(tmp_path, cpuset):
    cgroup = tmp_path / "cgroup"
    cgroup.mkdir()
    (cgroup / "cgroup.controllers").write_text("cpu")
    (cgroup / "cpuset.cpus.effective").write_text(cpuset)
    probe = probe_runtime_resources(
        cgroup_root=cgroup,
        process_root=tmp_path / "missing",
        monotonic_ns=1,
        process_cpu_ns=2,
        affinity_count=2,
        page_size=4096,
    )
    assert probe.effective_cpu_capacity == 2.0


@pytest.mark.asyncio
async def test_failed_background_refresh_keeps_last_complete_probe(tmp_path, monkeypatch):
    owner = RuntimeResourceHealthOwner()
    first = probe_runtime_resources(
        cgroup_root=tmp_path / "missing",
        process_root=tmp_path / "missing",
        monotonic_ns=1,
        process_cpu_ns=2,
        affinity_count=2,
        page_size=4096,
    )
    owner.accept_probe(first)

    def fail(**_kwargs):
        raise OSError("probe failed")

    monkeypatch.setattr(
        "custom_components.heima.v3.adapters.ha.resource_probe.probe_runtime_resources", fail
    )
    await refresh_resource_health(owner, cgroup_root=tmp_path / "missing")
    snapshot = owner.publish(3)
    assert snapshot.probe is first
    assert snapshot.probe_stale
    assert snapshot.last_probe_failure == "OSError"
