import torch

from protein_design.optim.simplex import project_to_simplex


def test_simplex_sums_to_one():
    v = torch.tensor([[2.0, -1.0, 0.5, 0.7]])
    p = project_to_simplex(v)
    assert torch.allclose(p.sum(dim=-1), torch.tensor([1.0]), atol=1e-6)
    assert (p >= 0).all()


def test_simplex_already_in_simplex_passthrough():
    v = torch.tensor([[0.25, 0.25, 0.25, 0.25]])
    p = project_to_simplex(v)
    assert torch.allclose(p, v, atol=1e-6)


def test_simplex_mask_zeroes_excluded_dim():
    v = torch.randn(3, 5)
    mask = torch.tensor([True, False, True, True, True])
    p = project_to_simplex(v, mask=mask)
    assert (p[:, 1] == 0).all()
    assert torch.allclose(p.sum(dim=-1), torch.ones(3), atol=1e-6)


def test_simplex_batch():
    v = torch.randn(4, 7, 10)
    p = project_to_simplex(v)
    assert torch.allclose(p.sum(dim=-1), torch.ones(4, 7), atol=1e-5)
    assert (p >= 0).all()
