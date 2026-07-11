import torch

from protein_design.constants import CYS_IDX_IN_AA20
from protein_design.optim.pssm import PSSMState


def test_uniform_excludes_cysteine():
    s = PSSMState.uniform(10)
    assert torch.allclose(s.pssm.sum(dim=-1), torch.ones(10), atol=1e-6)
    assert (s.pssm[:, CYS_IDX_IN_AA20] == 0).all()


def test_from_logprobs_excludes_cysteine():
    lp = torch.zeros(5, 20)  # uniform logits
    s = PSSMState.from_logprobs(lp, temperature=0.1)
    assert (s.pssm[:, CYS_IDX_IN_AA20] == 0).all()
    assert torch.allclose(s.pssm.sum(dim=-1), torch.ones(5), atol=1e-6)


def test_sharpen_log_increases_concentration():
    s = PSSMState.uniform(8)
    # Bias one column up.
    with torch.no_grad():
        s.pssm.data[:, 0] = 0.5
        s.pssm.data /= s.pssm.data.sum(dim=-1, keepdim=True)
    pre = s.pssm.max(dim=-1).values.mean().item()
    s.sharpen_log(beta=4.0)
    post = s.pssm.max(dim=-1).values.mean().item()
    assert post > pre
