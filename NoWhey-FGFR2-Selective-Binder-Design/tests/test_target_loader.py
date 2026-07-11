import textwrap
from pathlib import Path

import pytest

from protein_design.io.target import load_target


def test_load_2lgv_example(tmp_path: Path):
    cfg = textwrap.dedent(
        """
        name: tiny
        template_path: null
        target_sequence: ABCDEFGHIJ
        binder_length_range: [10, 20]
        contact_weights:
          default: 1.0
          ranges:
            - {start: 1, end: 3, weight: 0.0}
            - {start: 4, end: 7, weight: 2.0}
        """
    )
    p = tmp_path / "t.yaml"
    p.write_text(cfg)
    t = load_target(p)
    assert t.contact_weights == [0.0, 0.0, 0.0, 2.0, 2.0, 2.0, 2.0, 1.0, 1.0, 1.0]


def test_length_mismatch_raises(tmp_path: Path):
    cfg = textwrap.dedent(
        """
        name: bad
        template_path: null
        target_sequence: ABCDE
        binder_length_range: [3, 5]
        contact_weights: [1.0, 1.0]
        """
    )
    p = tmp_path / "t.yaml"
    p.write_text(cfg)
    with pytest.raises(ValueError):
        load_target(p)


def test_contact_weight_range_outside_target_raises(tmp_path: Path):
    cfg = textwrap.dedent(
        """
        name: bad_range
        template_path: null
        target_sequence: ABCDE
        binder_length_range: [3, 5]
        contact_weights:
          default: 1.0
          ranges:
            - {start: 3, end: 8, weight: 2.0}
        """
    )
    p = tmp_path / "t.yaml"
    p.write_text(cfg)
    with pytest.raises(ValueError, match="exceeds target length"):
        load_target(p)


def test_ion_positions_outside_target_raises(tmp_path: Path):
    cfg = textwrap.dedent(
        """
        name: bad_ion
        template_path: null
        target_sequence: ABCDE
        binder_length_range: [3, 5]
        contact_weights:
          default: 1.0
        ions:
          - {element: Zn, count: 1, coordinating: [2, 9]}
        """
    )
    p = tmp_path / "t.yaml"
    p.write_text(cfg)
    with pytest.raises(ValueError, match="coordinating positions outside"):
        load_target(p)
