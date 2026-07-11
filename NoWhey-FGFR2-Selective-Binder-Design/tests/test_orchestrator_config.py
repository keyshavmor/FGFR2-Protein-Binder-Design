import pytest

from protein_design.io.target import TargetSpec
from protein_design.orchestrator import HallucinationConfig, Hallucinator


def test_hallucinator_rejects_binder_length_outside_target_range():
    target = TargetSpec(
        name="tiny",
        template_path=None,
        target_sequence="ABCDE",
        binder_length_range=(20, 50),
        contact_weights=[1.0] * 5,
    )

    with pytest.raises(ValueError, match="outside target"):
        Hallucinator(
            predictor=object(),
            oracle=object(),
            target=target,
            cfg=HallucinationConfig(binder_length=10),
        )
