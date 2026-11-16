from __future__ import annotations

from pathlib import Path

from seqrefactor.model import Config, RunReport
from seqrefactor.orchestrator import Orchestrator


def test_run_matrix_starts_each_cell_from_an_independent_copy(tmp_path: Path) -> None:
    subject = tmp_path / "subject"
    subject.mkdir()
    marker = subject / "state.txt"
    marker.write_text("original", encoding="utf-8")
    orchestrator = Orchestrator()
    observed_states: list[str] = []

    def mutate_run(path, cfg, strategy=None, generator=None):
        observed_states.append((path / "state.txt").read_text(encoding="utf-8"))
        (path / "state.txt").write_text(strategy or "missing", encoding="utf-8")
        return RunReport(subject=path.name, strategy=strategy, generator=generator)

    orchestrator.run_one = mutate_run
    cfg = Config(
        subjects_glob=str(subject),
        strategies=["seqrefactor", "impact_only"],
        generators=["baseline", "llm"],
    )

    reports = orchestrator.run_matrix(cfg, [subject])

    assert len(reports) == 4
    assert observed_states == ["original"] * 4
    assert marker.read_text(encoding="utf-8") == "original"