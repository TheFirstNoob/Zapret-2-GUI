"""Release asset naming: .sha256 sits next to the zip without repeating .zip."""
from tools import release_publish


def test_sha_asset_name_drops_zip_suffix():
    assert (release_publish.sha_asset_name(
        "Zapret2GUI-portable-Recommended.zip")
        == "Zapret2GUI-portable-Recommended.sha256")
    assert (release_publish.sha_asset_name("Zapret2GUI.zip")
            == "Zapret2GUI.sha256")
