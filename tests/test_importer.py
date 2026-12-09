"""Tests for ``rotobot_nuke.importer`` — uses the fake Nuke from conftest."""

from __future__ import annotations

import pytest

from rotobot_nuke import load_json
from rotobot_nuke.importer import build_roto


def _layer_names(parent):
    return [c.name for c in parent.children if type(c).__name__ == "_Layer"]


def _collect_shapes(parent):
    """Walk the layer tree recursively, yielding every _Shape found."""
    for c in parent.children:
        if type(c).__name__ == "_Shape":
            yield c
        elif type(c).__name__ == "_Layer":
            yield from _collect_shapes(c)


class TestBuildRotoBasics:
    def test_v2_fixture_creates_roto_node(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        node = build_roto(doc)
        assert fake_nuke.nodes.created == [node]
        assert node.name() == "Tokgan_Roto"

    def test_custom_roto_name(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        node = build_roto(doc, roto_name="MyRoto")
        assert node.name() == "MyRoto"

    def test_bad_curve_type_rejected(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        with pytest.raises(ValueError):
            build_roto(doc, curve_type="catmull")

    def test_set_project_fps_defaults_false(self, fake_nuke, fixtures_dir):
        """Importing a roto must not mutate project FPS unless asked."""
        doc = load_json(fixtures_dir / "v2_small.json")
        root = fake_nuke.root()
        before = root["fps"].value()
        build_roto(doc)
        assert root["fps"].value() == before

    def test_set_project_fps_true_pokes_root(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc, set_project_fps=True)
        assert fake_nuke.root()["fps"].value() == doc.fps


class TestHierarchy:
    def test_v2_single_person_single_segment_hierarchy(
        self, fake_nuke, fixtures_dir
    ):
        """Hierarchy for one ``p0:leg:R:thigh`` object:
        root → p0 → p0_leg → p0_leg_R → p0_thigh → Shape."""
        doc = load_json(fixtures_dir / "v2_small.json")
        node = build_roto(doc)
        root_layer = node["curves"].rootLayer

        assert _layer_names(root_layer) == ["p0"]
        p0 = root_layer.children[0]
        assert _layer_names(p0) == ["p0_leg"]
        p0_leg = p0.children[0]
        assert _layer_names(p0_leg) == ["p0_leg_R"]
        p0_leg_R = p0_leg.children[0]
        assert _layer_names(p0_leg_R) == ["p0_thigh"]
        p0_thigh = p0_leg_R.children[0]

        shapes = [c for c in p0_thigh.children if type(c).__name__ == "_Shape"]
        assert len(shapes) == 1  # historical dup-append bug is fixed
        assert shapes[0].name == "p0:leg:R:thigh:Shape"
        assert shapes[0].curve_type == "bspline"

    def test_multi_person_multi_shape(self, fake_nuke, fixtures_dir):
        """Three objects: p0:leg:R:thigh, p0:hand:R:B_index_tip, p1:leg:L:shin.
        Expect two top-level person layers (p0, p1) and three Shape nodes."""
        doc = load_json(fixtures_dir / "v2_hd_1920_1080.json")
        node = build_roto(doc)
        root_layer = node["curves"].rootLayer

        top = _layer_names(root_layer)
        assert sorted(top) == ["p0", "p1"]

        shapes = list(_collect_shapes(root_layer))
        shape_names = sorted(s.name for s in shapes)
        assert shape_names == [
            "p0:hand:R:B_index_tip:Shape",
            "p0:leg:R:thigh:Shape",
            "p1:leg:L:shin:Shape",
        ]

    def test_hand_segment_builds_finger_subgroup(self, fake_nuke, fixtures_dir):
        """Hand parts matching ``A_thumb/B_index/C_middle/D_ring/E_pinky``
        get an extra ``p0_fingers_R → p0_B_index_R → p0_B_index_tip`` nesting."""
        doc = load_json(fixtures_dir / "v2_hd_1920_1080.json")
        node = build_roto(doc)
        root_layer = node["curves"].rootLayer

        p0 = next(c for c in root_layer.children if c.name == "p0")
        p0_hand = next(c for c in p0.children if c.name == "p0_hand")
        p0_hand_R = next(c for c in p0_hand.children if c.name == "p0_hand_R")

        # Finger subgroup
        fingers = next(c for c in p0_hand_R.children if c.name == "p0_fingers_R")
        b_index = next(c for c in fingers.children if c.name == "p0_B_index_R")
        tip = next(c for c in b_index.children if c.name == "p0_B_index_tip")
        shapes = [c for c in tip.children if type(c).__name__ == "_Shape"]
        assert len(shapes) == 1


class TestControlPointsAndKeyframes:
    def test_control_points_are_y_flipped_against_doc_resolution(
        self, fake_nuke, fixtures_dir
    ):
        """Y should flip against doc.resolution[1] (1080), not Nuke project
        format, after the half pixel from the JSON's pixel centres to Nuke's
        pixel corners. First point in v2_small is (100, 200) → (100.5, 879.5)."""
        # Bezier mode writes the points as given (bspline mode writes control points -- see below).
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc, curve_type="bezier")
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        H = doc.resolution[1]
        assert H == 1080

        first = shape.points[0]
        assert first.initial == (100.0 + 0.5, H - 200.0 - 0.5)
        assert first.initial == (100.5, 879.5)

    def test_y_flip_uses_override_resolution_when_supplied(
        self, fake_nuke, fixtures_dir
    ):
        doc = load_json(fixtures_dir / "v2_small.json", resolution=(1920, 2160))
        build_roto(doc, curve_type="bezier")
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        # First point y=200 → 2160-200-0.5=1959.5 (not 1080-200-0.5=879.5)
        assert shape.points[0].initial == (100.5, 1959.5)

    def test_bspline_mode_curve_passes_through_the_points(self, fake_nuke, fixtures_dir):
        """Nuke's bspline is a closed uniform cubic B-spline: the curve at control point i is
        (C[i-1] + 4 C[i] + C[i+1]) / 6. The importer writes control points so that this equals the
        JSON's (y-flipped, half-pixel-moved) points -- writing the points themselves pulled shapes inside
        the matte."""
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc, curve_type="bspline")
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        H = doc.resolution[1]
        C = [cp.initial for cp in shape.points]
        n = len(C)
        obj = next(iter(doc.objects.values()))
        first = obj.frames[min(obj.frames)]
        for i, p in enumerate(first.points):
            cx = (C[i - 1][0] + 4 * C[i][0] + C[(i + 1) % n][0]) / 6
            cy = (C[i - 1][1] + 4 * C[i][1] + C[(i + 1) % n][1]) / 6
            assert abs(cx - (p.x + 0.5)) < 1e-6 and abs(cy - (H - p.y - 0.5)) < 1e-6

    def test_no_root_offset_is_keyed(self, fake_nuke, fixtures_dir):
        """A (+1, -1) px root translation put every shape ~1.4 px off the matte."""
        import inspect
        from rotobot_nuke import importer
        src = inspect.getsource(importer)
        assert "addKey(0, 1.0)" not in src and "addKey(0, -1.0)" not in src

    def test_bspline_mode_does_not_write_tangent_keyframes(
        self, fake_nuke, fixtures_dir
    ):
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc, curve_type="bspline")
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        assert shape.points[0].leftTangent.keys == []
        assert shape.points[0].rightTangent.keys == []
        # But centers DO get animated
        assert len(shape.points[0].center.keys) == 2  # 2 frames

    def test_bezier_mode_writes_tangent_keyframes(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc, curve_type="bezier")
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        assert len(shape.points[0].leftTangent.keys) == 2
        assert len(shape.points[0].rightTangent.keys) == 2
        # Tangent values are vertex-relative deltas, not absolute positions.
        frame, (dlx, dly) = shape.points[0].leftTangent.keys[0]
        assert frame == 0
        # left_x=95, x=100 → dlx = -5; left_y=200, y=200 → H-ly=H-y → dly=0.
        assert dlx == -5.0
        assert dly == 0.0


class TestVisibility:
    def test_hidden_frame_sets_shape_invisible(self, fake_nuke, fixtures_dir):
        """v2_small has visibility[3]=0 — the fixture doesn't have a frame 3
        in its ``frames`` map though, so visibility is set from the
        ``visibility`` dict only."""
        doc = load_json(fixtures_dir / "v2_small.json")
        build_roto(doc)
        shape = next(_collect_shapes(fake_nuke.nodes.created[0]["curves"].rootLayer))
        vis_at_3 = [v for (f, v) in shape.visibility_keys if f == 3]
        assert vis_at_3 == [False]


class TestPixelConvention:
    """The JSON names pixel CENTRES (pixel i is centred on x = i); Nuke's Roto
    space puts pixel CORNERS on integers, Y up. A JSON point (x, y) is Nuke's
    (x + 0.5, H - y - 0.5) -- measured through Nuke 16.0v8's own alpha renders
    (Rotobot-Next #587): without it every shape drew half a pixel left of and
    above the matte."""

    def _points(self, fake_nuke, doc, curve_type, mode="legacy"):
        build_roto(doc, curve_type=curve_type, mode=mode)
        return next(_collect_shapes(fake_nuke.nodes.created[-1]["curves"].rootLayer))

    def test_bezier_knots_and_handles_move_half_a_pixel(self, fake_nuke, fixtures_dir):
        doc = load_json(fixtures_dir / "v2_small.json")
        shape = self._points(fake_nuke, doc, "bezier")
        H = doc.resolution[1]
        obj = next(iter(doc.objects.values()))
        f0 = min(obj.frames)
        for cp, p in zip(shape.points, obj.frames[f0].points):
            x, y = dict(cp.center.keys)[f0]
            assert (x, y) == (p.x + 0.5, H - p.y - 0.5)
            # handles are relative to the knot: the shift cancels
            assert dict(cp.leftTangent.keys)[f0] == (p.left_x - p.x, p.y - p.left_y)

    def test_the_doc_is_moved_not_mutated(self, fixtures_dir):
        from rotobot_nuke.importer import to_pixel_corners
        doc = load_json(fixtures_dir / "v3_small.json")
        moved = to_pixel_corners(doc)
        key = next(iter(doc.objects))
        f = min(doc.objects[key].frames)
        p, q = doc.objects[key].frames[f].points[0], moved.objects[key].frames[f].points[0]
        assert (q.x - p.x, q.y - p.y, q.left_x - p.left_x, q.right_y - p.right_y) == (0.5, 0.5, 0.5, 0.5)

    def test_a_camera_homography_is_conjugated(self, fixtures_dir):
        """H' = T(0.5) H T(-0.5): a corner point maps where the centre point did, plus 0.5."""
        from rotobot_nuke.hierarchy import apply_h
        from rotobot_nuke.importer import to_pixel_corners
        doc = load_json(fixtures_dir / "v3_small.json")
        frames = [f for f, cf in (doc.camera or {}).items() if cf.H2d is not None]
        assert frames
        moved = to_pixel_corners(doc)
        for f in frames:
            for x, y in ((0.0, 0.0), (812.25, 77.5), (1919.0, 1079.0)):
                ax, ay = apply_h(doc.camera[f].H2d, x, y)
                bx, by = apply_h(moved.camera[f].H2d, x + 0.5, y + 0.5)
                assert abs(bx - (ax + 0.5)) < 1e-9 and abs(by - (ay + 0.5)) < 1e-9

    def test_a_missing_pelvis_stays_missing(self, fixtures_dir):
        import dataclasses
        from rotobot_nuke.importer import to_pixel_corners
        doc = load_json(fixtures_dir / "v3_small.json")
        f = next(iter(doc.persons))
        pid = next(iter(doc.persons[f]))
        persons = {**doc.persons, f: {**doc.persons[f], pid: dataclasses.replace(
            doc.persons[f][pid], pelvis_px=(0.0, 0.0))}}
        moved = to_pixel_corners(dataclasses.replace(doc, persons=persons))
        assert moved.persons[f][pid].pelvis_px == (0.0, 0.0)
