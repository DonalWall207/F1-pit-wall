from pitwall.debrief import build


def test_build_race_writes_site(fake_session, tmp_path, monkeypatch):
    res = fake_session.results.copy()
    res["FullName"], res["TeamName"] = "Test Driver", "Test Team"
    fake_session.results = res

    def fake_load(year, rnd, kind, telemetry=False):
        if kind == "Q":
            raise RuntimeError("no quali in test")
        return fake_session

    monkeypatch.setattr(build.data, "load_session", fake_load)
    monkeypatch.setattr(build, "SITE", tmp_path)
    monkeypatch.setattr(build, "MANIFEST", tmp_path / "races.json")

    entry = build.build_race(2026, 3)
    build.update_index(entry)

    race_dir = tmp_path / "races" / "2026-03"
    assert (race_dir / "index.html").exists()
    assert {p.name for p in race_dir.glob("*.png")} == {"positions.png", "tyres.png", "pace.png", "gaps.png"}
    assert "Test GP" in (tmp_path / "index.html").read_text()


def test_rounds_to_build_skips_built_and_caps(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "SITE", tmp_path)
    for rnd in (1, 3):
        d = tmp_path / "races" / f"2026-{rnd:02d}"
        d.mkdir(parents=True)
        (d / "index.html").write_text("built")
    assert build.rounds_to_build(2026, [1, 2, 3, 4, 5]) == [5, 4, 2]
    assert build.rounds_to_build(2026, [1, 2, 3, 4, 5], limit=2) == [5, 4]
    assert build.rounds_to_build(2026, [1, 3]) == []
