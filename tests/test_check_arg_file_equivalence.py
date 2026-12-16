"""check_arg_file must compare the whole dry-run output, not only summary."""
from tools.check_arg_file import _equivalent, _key


def test_equivalent_requires_full_output_equality():
    base = ("we have 8 user defined desync profile(s) and default low priority profile 0\n"
            "Loaded 121 hosts from /lists/list-exclude.txt\n"
            "command line parameters verified\n")
    assert _equivalent(base, 0, base, 0)
    assert _key(base, 0)[1] is True
    other = base.replace("Loaded 121 hosts", "Loaded 120 hosts")
    assert not _equivalent(base, 0, other, 0)
    assert not _equivalent(base, 0, base, 1)
