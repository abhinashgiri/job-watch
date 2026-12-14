"""Board adapters. Each exposes fetch(company) -> list[Job].

Every adapter reads a public, unauthenticated job feed. None of them log in,
apply, or submit anything.
"""
from . import (amazon, ashby, atlassian, eightfold, greenhouse, lever, oracle,
               recruitee, smartrecruiters, uber, workable, workday)

ADAPTERS = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workable": workable.fetch,
    "recruitee": recruitee.fetch,
    "workday": workday.fetch,
    "eightfold": eightfold.fetch,
    "oracle": oracle.fetch,
    "amazon": amazon.fetch,
    "uber": uber.fetch,
    "atlassian": atlassian.fetch,
}

# Adapters that can be tried blindly with a guessed slug during discovery.
SLUG_ADAPTERS = ["greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee"]
