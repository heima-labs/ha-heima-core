"""Code-economy baseline blocks growth without treating old debt as new debt."""

import json
import sys

from scripts import v3_code_economy as economy


def test_check_accepts_equal_or_lower_counts(tmp_path, monkeypatch, capsys):
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"guard_count": 10, "no_production_importer_count": 4}))
    monkeypatch.setattr(economy, "BASELINE", baseline)
    monkeypatch.setattr(
        economy, "report", lambda: {"guard_count": 9, "no_production_importer_count": 4}
    )
    monkeypatch.setattr(sys, "argv", ["v3_code_economy.py", "--check"])
    assert economy.main() == 0
    capsys.readouterr()


def test_check_blocks_each_ratcheted_growth(tmp_path, monkeypatch, capsys):
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"guard_count": 10, "no_production_importer_count": 4}))
    monkeypatch.setattr(economy, "BASELINE", baseline)
    monkeypatch.setattr(sys, "argv", ["v3_code_economy.py", "--check"])
    for counts in (
        {"guard_count": 11, "no_production_importer_count": 4},
        {"guard_count": 10, "no_production_importer_count": 5},
    ):
        monkeypatch.setattr(economy, "report", lambda counts=counts: counts)
        assert economy.main() == 1
        capsys.readouterr()
