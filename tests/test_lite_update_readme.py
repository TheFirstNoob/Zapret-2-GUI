"""Lite manual-update README must list user-state paths that must survive."""
from build_lite import README_TXT


def test_lite_readme_names_user_state_to_preserve():
    for needle in ("games.json", "list-games.txt", "list-include-all.txt",
                   "user*.txt", "НОВУЮ"):
        assert needle in README_TXT, needle
