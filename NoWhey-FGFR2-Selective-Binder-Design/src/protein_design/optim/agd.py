"""Simplex-projected Nesterov-accelerated gradient descent over a PSSM."""
from __future__ import annotations

import torch

from .pssm import PSSMState
from .simplex import project_to_simplex


class SimplexAGD:
    """Nesterov accelerated gradient descent with projection onto the simplex.

    Update rule (per step, with momentum mu and step size eta):
        y_t = x_t + mu * (x_t - x_{t-1})
        x_{t+1} = Pi_simplex( y_t - eta * grad f(y_t) )

    For simplicity we evaluate the gradient at x_t, not at the lookahead y_t,
    which is the heavy-ball variant. Switch to the lookahead form if you have
    the budget.
    """

    def __init__(self, state: PSSMState, lr: float = 0.1, momentum: float = 0.9) -> None:
        self.state = state
        self.lr = lr
        self.momentum = momentum
        self._prev = state.pssm.detach().clone()

    def step(self) -> None:
        if self.state.pssm.grad is None:
            raise RuntimeError("PSSM has no gradient; did you call backward()?")
        with torch.no_grad():
            grad = self.state.pssm.grad
            cur = self.state.pssm.data
            momentum_term = self.momentum * (cur - self._prev)
            new_unproj = cur + momentum_term - self.lr * grad
            new_proj = project_to_simplex(new_unproj, mask=self.state.mask())
            self._prev = cur.clone()
            self.state.pssm.data.copy_(new_proj)
        self.state.pssm.grad = None
