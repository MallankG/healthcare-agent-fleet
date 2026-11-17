"""Screening of text going into and out of the model.

This is defence in depth. It reduces the chance of an injected or unsafe turn;
it is not what protects patient data. Backend authorization does that even if
this layer is bypassed or switched off.
"""
from . import config


def allowed(direction: str, text: str) -> bool:
    """`direction` is "user" (prompt) or "model" (response)."""
    if not config.MODEL_ARMOR_TEMPLATE:
        return True
    from . import model_armor  # needs the `gcp` extra

    return model_armor.allowed(direction, text)
