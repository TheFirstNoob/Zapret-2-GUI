"""GTA/Rockstar/RP defaults are present but opt-in only."""
from core import games

GTA_IDS = ("gta5-rockstar", "gta5rp", "majestic-rp", "rage-mp", "radmir-rp", "amigo-rp")


def test_gta_defaults_are_disabled_and_valid():
    data = games.default_games()
    ok, err = games.validate_games(data)
    assert (ok, err) == (True, "")
    by_id = {game["id"]: game for game in data["games"]}
    for gid in GTA_IDS:
        assert gid in by_id
        assert by_id[gid]["enabled"] is False


def test_gta_domains_are_not_injected_by_default():
    data = games.default_games()
    domains = set(games.enabled_domains(data))
    for gid in GTA_IDS:
        game = next(g for g in data["games"] if g["id"] == gid)
        for item in game["domains"]:
            assert item["domain"] not in domains


def test_gta_game_can_be_opted_in():
    data = games.default_games()
    gta = next(g for g in data["games"] if g["id"] == "gta5-rockstar")
    gta["enabled"] = True
    domains = games.enabled_domains(data)
    assert "socialclub.rockstargames.com" in domains
    assert "rgl.rockstargames.com" in domains
