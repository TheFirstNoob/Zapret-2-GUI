"""Сырой QUIC-клиент: RFC 9001 вектор и валидность Initial (offline)."""
from core import quic_raw


def test_derive_initial_keys_rfc9001_a1():
    key, iv, hp = quic_raw.derive_initial_keys(
        bytes.fromhex("8394c8f03e515708"), b"client in")
    assert key.hex() == "1f369613dd76d5467730efcbe3b1a22d"
    assert iv.hex() == "fa044b2f42a3fd3b46fb255c"
    assert hp.hex() == "9f50449e04a0e810283a1e9933adedd2"


def test_build_initial_looks_like_quic_v1():
    dcid = b"12345678"
    scid = b"abcdefgh"
    pkt, ch, _priv = quic_raw.build_quic_initial(dcid, scid, "rr1---sn-x.googlevideo.com")
    assert len(pkt) >= 1200, "QUIC Initial должен быть не короче 1200 байт"
    assert pkt[1:5] == b"\x00\x00\x00\x01", "версия QUIC v1"
    assert pkt[5] == len(dcid)
    assert pkt[6:6 + len(dcid)] == dcid
    off = 6 + len(dcid)
    assert pkt[off] == len(scid)
    # ClientHello зашифрован header protection: открытого SNI в датаграмме быть не должно
    assert b"rr1---sn-x.googlevideo.com" not in pkt
    assert ch, "ClientHello собран"
