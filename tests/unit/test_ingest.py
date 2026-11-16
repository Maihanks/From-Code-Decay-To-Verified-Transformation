from __future__ import annotations

from pathlib import Path

from seqrefactor import ingest


def test_load_adds_standard_resource_roots_to_classpath(tmp_path: Path) -> None:
    main_resources = tmp_path / "src/main/resources"
    test_resources = tmp_path / "src/test/resources"
    main_resources.mkdir(parents=True)
    test_resources.mkdir(parents=True)

    module = ingest.load(tmp_path)

    assert module.classpath == [main_resources, test_resources]


def test_load_adds_maven_copied_dependencies_to_classpath(tmp_path: Path) -> None:
    dependency_dir = tmp_path / "target/dependency"
    dependency_dir.mkdir(parents=True)
    dependency_jar = dependency_dir / "dependency.jar"
    dependency_jar.touch()

    module = ingest.load(tmp_path)

    assert module.classpath == [dependency_jar]