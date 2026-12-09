"""The inference code lives in packages/hr_core/hr_core/encoder.py (the search service uses it too).
This module re-exports it so the training scripts keep working."""
from hr_core.encoder import Encoder, encode, load, token_ids, trigram_ids, words  # noqa: F401
