"""Enable the translation overlay only for the dedicated launcher."""
import os
if os.environ.get("FIRSTLIGHT_VISUAL_ORIGINAL") and os.environ.get("FIRSTLIGHT_VISUAL_STAGE"):
    from visual_translation import install
    install()
