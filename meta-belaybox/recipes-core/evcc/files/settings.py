# SPDX-License-Identifier: MIT
"""Fixed CBC settings for the single-worker BelayBox service."""


class OptimizerSettings:
    solver = "cbc"
    cbc_path = "cbc"
    num_threads = 1
    time_limit = 25.0
    gap_abs = 0.02
    gap_share = 0.0025
    preference_budget = 0.0
    probe_seconds = None
