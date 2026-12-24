"""A JSON marked ``"key_interpolation": "linear"`` had its keys thinned against
straight in-betweens on the plate, so it has to import with exactly those."""

from __future__ import annotations

import json

import pytest

from rotobot_nuke import load_json
from rotobot_nuke.importer import build_roto

KEPT = 6


@pytest.fixture
def thinned(fixtures_dir, tmp_path):
    """The real v3 cut (camera, pelvis and bones) with every sixth key kept."""
    data = json.loads((fixtures_dir / "v3_real_cut.json").read_text())
    for obj in data["objects"].values():
        frames = sorted(obj["frames"], key=int)
        keep = set(frames[::KEPT]) | {frames[-1]}
        obj["frames"] = {f: v for f, v in obj["frames"].items() if f in keep}
        obj["key_interpolation"] = "linear"
    path = tmp_path / "thinned.json"
    path.write_text(json.dumps(data))
    return path


@pytest.fixture
def said(fake_nuke, monkeypatch):
    out = []
    monkeypatch.setattr(fake_nuke, "tprint", lambda *a, **k: out.append(" ".join(map(str, a))))
    return out


def _shapes(layer):
    for item in layer:
        if hasattr(item, "points"):
            yield item
        else:
            yield from _shapes(item)


def _types(roto, *tracks):
    return {k.interpolationType for s in _shapes(roto["curves"].rootLayer) for cp in s
            for t in tracks for c in getattr(cp, t).curves for k in c.keys_}


def test_keys_are_linear(thinned, said):
    roto = build_roto(load_json(thinned), mode="auto")
    # Measured in Nuke 16.0v8: 1, the enum value named linear, holds the key.
    assert _types(roto, "center") == {258}


def test_bezier_tangents_are_linear_too(thinned, said):
    roto = build_roto(load_json(thinned), mode="auto", curve_type="bezier")
    assert _types(roto, "center", "leftTangent", "rightTangent") == {258}


@pytest.mark.parametrize("mode", ["auto", "hierarchical"])
def test_imports_flat_and_says_so(thinned, said, mode):
    roto = build_roto(load_json(thinned), mode=mode)
    assert "camera_track" not in [c.name for c in roto["curves"].rootLayer]
    assert any("importing flat" in line for line in said)


def test_stays_linear_when_thinned_again(thinned, said):
    roto = build_roto(load_json(thinned), mode="auto", undersample_tolerance=5.0)
    assert _types(roto, "center") == {258}


def test_an_ordinary_json_is_left_alone(fixtures_dir, said):
    roto = build_roto(load_json(fixtures_dir / "v3_real_cut.json"), mode="auto")
    assert _types(roto, "center") == {256}
    assert "camera_track" in [c.name for c in roto["curves"].rootLayer]


def _build_cached(path):
    return build_roto(load_json(path), mode="legacy", cache_path=str(path))


def test_smooth_curves_cached_by_an_earlier_version_are_not_reused(thinned, said, tmp_path, monkeypatch):
    from rotobot_nuke import cache

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    cache.put(cache.make_key(str(thinned), mode="legacy", curve_type="bspline@cp2v3"), "smooth")
    assert _build_cached(thinned)["curves"]._script_text is None
    assert _build_cached(thinned)["curves"]._script_text is not None  # its own cache is


def test_a_nuke_that_cannot_set_them_still_imports_and_says_so(thinned, said, tmp_path, monkeypatch):
    import conftest

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    monkeypatch.delattr(conftest._KnobAnim, "getPositionAnimCurve")
    roto = _build_cached(thinned)
    assert list(_shapes(roto["curves"].rootLayer))
    assert any("Outlines will drift" in line for line in said)
    assert _build_cached(thinned)["curves"]._script_text is None  # not cached
