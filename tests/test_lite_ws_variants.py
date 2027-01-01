'''Lite YouTube-WS bats must use the same stock wssize_fixer default as GUI.'''
from pathlib import Path

import build_lite

ROOT = Path(__file__).resolve().parents[1]


def test_lite_ws_variants_use_stock_fixer():
    for preset in ("default.txt", "default-alt.txt"):
        args = build_lite._youtube_ws_args(ROOT, ROOT / "presets" / preset)
        joined = " ".join(args)
        assert "wssize_fixer" in joined
        assert "wssize-compensate.lua" not in joined
