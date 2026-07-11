"""Differentiable binder hallucination pipeline.

Pieces:
- adapters/: thin wrappers around Protenix (frozen) and SolubleMPNN (frozen)
- loss/: composite loss (ipTM, pLDDT, PAE, weighted contact, inverse folding)
- optim/: simplex-projected accelerated gradient descent over PSSMs
- reseeding/: oracle-in-the-loop cycling via SolubleMPNN
- classifier/: trajectory-based early-termination
- io/: target spec + run output formats
- orchestrator: top-level loop
"""

__version__ = "0.1.0"
