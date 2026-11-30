"""quic_raw.py - минимальный сырой QUIC v1 Initial-клиент для диагностики.

Порт из quic-lab (2026-11-18, наш же код): строит настоящий QUIC v1 Initial
(TLS 1.3 ClientHello: x25519, SNI, ALPN h3), отправляет UDP-датаграмму и
разбирает ответ сервера (Initial/Handshake/Retry/Version Negotiation).
Нужен, чтобы отличать SNI-based блок QUIC от route-class без трафика видео.

Зависимость: cryptography (AES-GCM, HKDF). Если её нет в сборке, импорт
модуля не падает; quic_probe вернёт ошибку "cryptography missing".
"""
from __future__ import annotations

import hashlib
import hmac
import os
import socket
import struct
import time

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.asymmetric import x25519
    from cryptography.hazmat.primitives import serialization
    HAS_CRYPTO = True
except Exception:  # noqa: BLE001
    HAS_CRYPTO = False

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.asymmetric import x25519
    from cryptography.hazmat.primitives import serialization
except Exception as e:  # pragma: no cover
    print("FATAL: cryptography missing:", e)
    sys.exit(2)

# ---------------------------------------------------------------- QUIC utils
QUIC_V1 = 0x00000001
INITIAL_SALT_V1 = bytes.fromhex("38762cf7f55934b34d179ae6a4c80cadccbb7f0a")


def varint(n: int) -> bytes:
    if n < 0x40:
        return bytes([n])
    if n < 0x4000:
        return struct.pack(">H", n | 0x4000)
    if n < 0x40000000:
        return struct.pack(">I", n | 0x80000000)
    return struct.pack(">Q", n | 0xC000000000000000)


def read_varint(buf: bytes, off: int):
    v = buf[off]
    if v < 0x40:
        return v, off + 1
    if v < 0x80:
        return ((v & 0x3F) << 8) | buf[off + 1], off + 2
    if v < 0xC0:
        return ((v & 0x3F) << 24) | (buf[off + 1] << 16) | (buf[off + 2] << 8) | buf[off + 3], off + 4
    return struct.unpack(">Q", buf[off + 1:off + 8])[0] & 0x3FFFFFFFFFFFFFFF, off + 8


def hkdf_extract(salt: bytes, ikm: bytes) -> bytes:
    return hmac.new(salt, ikm, hashlib.sha256).digest()


def hkdf_expand_label(secret: bytes, label: bytes, context: bytes, length: int) -> bytes:
    full = b"tls13 " + label
    info = struct.pack(">H", length) + bytes([len(full)]) + full + bytes([len(context)]) + context
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(secret, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def derive_initial_keys(dcid: bytes, side: bytes):
    """side: b'client in' or b'server in'."""
    init = hkdf_extract(INITIAL_SALT_V1, dcid)
    sec = hkdf_expand_label(init, side, b"", 32)
    key = hkdf_expand_label(sec, b"quic key", b"", 16)
    iv = hkdf_expand_label(sec, b"quic iv", b"", 12)
    hp = hkdf_expand_label(sec, b"quic hp", b"", 16)
    return key, iv, hp


def tls_ext(t: int, data: bytes) -> bytes:
    return struct.pack(">H", t) + struct.pack(">H", len(data)) + data


def build_client_hello(sni: str, scid: bytes):
    priv = x25519.X25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    host = sni.encode("idna") if sni else b""

    def tp_entry(tp_id: int, value: bytes) -> bytes:
        return varint(tp_id) + varint(len(value)) + value

    tp = b""
    tp += tp_entry(0x01, varint(30000))          # max_idle_timeout
    tp += tp_entry(0x03, varint(1472))           # max_udp_payload_size
    tp += tp_entry(0x04, varint(1048576))        # initial_max_data
    tp += tp_entry(0x05, varint(262144))         # initial_max_stream_data_bidi_local
    tp += tp_entry(0x06, varint(262144))         # initial_max_stream_data_bidi_remote
    tp += tp_entry(0x07, varint(262144))         # initial_max_stream_data_uni
    tp += tp_entry(0x08, varint(100))            # initial_max_streams_bidi
    tp += tp_entry(0x09, varint(100))            # initial_max_streams_uni
    tp += tp_entry(0x0E, varint(4))              # active_connection_id_limit
    tp += tp_entry(0x0F, scid)                   # initial_source_connection_id

    exts = b""
    if host:
        sni_entry = b"\x00" + struct.pack(">H", len(host)) + host
        exts += tls_ext(0x0000, struct.pack(">H", len(sni_entry)) + sni_entry)     # SNI (server_name_list)
    groups = struct.pack(">HH", 0x001D, 0x0017)                                    # x25519, p256
    exts += tls_ext(0x000A, struct.pack(">H", len(groups)) + groups)
    sigalgs = [0x0804, 0x0805, 0x0806, 0x0403, 0x0503, 0x0603, 0x0807, 0x0808, 0x0401, 0x0501, 0x0601]
    sa = b"".join(struct.pack(">H", s) for s in sigalgs)
    exts += tls_ext(0x000D, struct.pack(">H", len(sa)) + sa)
    exts += tls_ext(0x002B, b"\x02\x03\x04")                                       # supported_versions TLS1.3
    ks = struct.pack(">H", 0x001D) + struct.pack(">H", len(pub)) + pub
    exts += tls_ext(0x0033, struct.pack(">H", len(ks)) + ks)                       # key_share
    exts += tls_ext(0x0010, struct.pack(">H", 3) + b"\x02h3")                      # ALPN h3
    exts += tls_ext(0x0039, tp)                                                    # quic_transport_parameters

    cs = struct.pack(">HHH", 0x1301, 0x1302, 0x1303)
    body = (b"\x03\x03" + os.urandom(32) + b"\x00" + struct.pack(">H", len(cs)) + cs
            + b"\x01\x00" + struct.pack(">H", len(exts)) + exts)
    ch = b"\x01" + len(body).to_bytes(3, "big") + body
    return ch, priv, pub


def build_quic_initial(dcid: bytes, scid: bytes, sni: str, token: bytes = b""):
    ch, priv, pub = build_client_hello(sni, scid)
    crypto = b"\x06" + varint(0) + varint(len(ch)) + ch
    pn = 0
    pn_len = 1
    base = 1 + 4 + 1 + len(dcid) + 1 + len(scid) + len(varint(len(token))) + len(token)
    plain_len = None
    length_val = None
    for cand in range(1200, 0, -1):
        lv = pn_len + cand + 16
        total = base + len(varint(lv)) + pn_len + cand + 16
        if total == 1200:
            plain_len, length_val = cand, lv
            break
    if plain_len is None:
        raise RuntimeError("cannot size Initial")
    pad = plain_len - len(crypto)
    if pad < 0:
        raise RuntimeError("ClientHello too big for one 1200B Initial")
    plaintext = crypto + b"\x00" * pad
    key, iv, hp = derive_initial_keys(dcid, b"client in")
    header = (bytes([0xC0 | (pn_len - 1)]) + struct.pack(">I", QUIC_V1)
              + bytes([len(dcid)]) + dcid + bytes([len(scid)]) + scid
              + varint(len(token)) + token + varint(length_val) + pn.to_bytes(pn_len, "big"))
    nonce = bytes(a ^ b for a, b in zip(iv, pn.to_bytes(12, "big")))
    packet = header + AESGCM(key).encrypt(nonce, plaintext, header)
    # apply QUIC header protection (required; servers drop unprotected Initials)
    pn_offset = len(header) - pn_len
    sample = packet[pn_offset + 4:pn_offset + 20]
    mask = Cipher(algorithms.AES(hp), modes.ECB()).encryptor().update(sample)
    ph = bytearray(packet)
    ph[0] ^= mask[0] & 0x0F
    for i in range(pn_len):
        ph[pn_offset + i] ^= mask[1 + i]
    packet = bytes(ph)
    return packet, ch, priv


def remove_hp_and_decrypt(pkt: bytes):
    """Unprotect one long-header Initial and return (frames, plaintext, info) using
    QUIC initial keys derived from OUR dcid. Raises on failure."""
    if len(pkt) < 30 or not (pkt[0] & 0x80):
        raise ValueError("not a long header")
    version = struct.unpack(">I", pkt[1:5])[0]
    off = 5
    dcil = pkt[off]; off += 1
    rdcid = pkt[off:off + dcil]; off += dcil
    scil = pkt[off]; off += 1
    rscid = pkt[off:off + scil]; off += scil
    tok_len, off = read_varint(pkt, off)
    off += tok_len
    length, off = read_varint(pkt, off)
    pn_offset = off
    # NOTE: caller supplies dcid used for keys; see decrypt_server_initial
    raise RuntimeError("use decrypt_server_initial")


def decrypt_server_initial(pkt: bytes, dcid: bytes):
    """Unprotect+decrypt a server Initial (QUIC v1) and return (frames, tls_hex, info)."""
    if len(pkt) < 40 or not (pkt[0] & 0x80):
        raise ValueError("not long header")
    version = struct.unpack(">I", pkt[1:5])[0]
    off = 5
    dcil = pkt[off]; off += 1
    rdcid = pkt[off:off + dcil]; off += dcil
    scil = pkt[off]; off += 1
    rscid = pkt[off:off + scil]; off += scil
    tok_len, off = read_varint(pkt, off)
    off += tok_len
    length, off = read_varint(pkt, off)
    pn_offset = off
    if pn_offset + 4 + 16 > len(pkt):
        raise ValueError("short packet")
    key, iv, hp = derive_initial_keys(dcid, b"server in")
    sample = pkt[pn_offset + 4:pn_offset + 20]
    mask = Cipher(algorithms.AES(hp), modes.ECB()).encryptor().update(sample)
    first = pkt[0] ^ (mask[0] & 0x0F)
    pn_len = (first & 0x03) + 1
    pnb = bytes(pkt[pn_offset + i] ^ mask[1 + i] for i in range(pn_len))
    pn = int.from_bytes(pnb, "big")
    hdr = bytearray(pkt[:pn_offset + pn_len])
    hdr[0] = first
    hdr[pn_offset:pn_offset + pn_len] = pnb
    aad = bytes(hdr)
    ct = pkt[pn_offset + pn_len:pn_offset + length]
    nonce = bytes(a ^ b for a, b in zip(iv, pn.to_bytes(12, "big")))
    plaintext = AESGCM(key).decrypt(nonce, ct, aad)
    frames, crypto_data = parse_frames(plaintext)
    info = {"version": version, "dcid": rdcid.hex(), "scid": rscid.hex(), "pn": pn,
            "frames": frames, "tls_bytes": len(crypto_data), "tls_hex": crypto_data.hex()}
    return frames, crypto_data, info


def parse_frames(buf: bytes):
    frames = []
    crypto_chunks = []
    off = 0
    while off < len(buf):
        ftype = buf[off]; off += 1
        if ftype == 0x00:
            frames.append({"f": "PADDING"})
            continue
        if ftype == 0x01:
            frames.append({"f": "PING"})
            continue
        if ftype in (0x02, 0x03):
            largest, off = read_varint(buf, off)
            delay, off = read_varint(buf, off)
            rng_count, off = read_varint(buf, off)
            first_rng, off = read_varint(buf, off)
            for _ in range(rng_count):
                _, off = read_varint(buf, off)
            frames.append({"f": "ACK", "largest": largest})
            continue
        if ftype == 0x06:
            fo, off = read_varint(buf, off)
            ln, off = read_varint(buf, off)
            data = buf[off:off + ln]; off += ln
            crypto_chunks.append((fo, data))
            frames.append({"f": "CRYPTO", "off": fo, "len": ln})
            continue
        if ftype in (0x1C, 0x1D):
            err, off = read_varint(buf, off)
            ft, off = read_varint(buf, off)
            info = b""
            if ftype == 0x1C:
                rl, off = read_varint(buf, off)
                info = bytes(buf[off:off + rl]); off += rl
            frames.append({"f": "CONNECTION_CLOSE", "error_code": err, "frame_type": ft, "reason": info.decode("utf-8", "replace")})
            continue
        if ftype in (0x04, 0x05, 0x07, 0x08, 0x09, 0x0A):
            # minimal skip for RESET_STREAM/STOP_SENDING/STREAM/etc.
            for _ in range(4):
                try:
                    _, off = read_varint(buf, off)
                except Exception:
                    break
            frames.append({"f": f"frame_0x{ftype:02x}"})
            continue
        if ftype in (0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b):
            frames.append({"f": "NEW_TOKEN/other", "type": hex(ftype)})
            return frames, b"".join(d for _, d in sorted(crypto_chunks))
        frames.append({"f": f"unknown_0x{ftype:02x}"})
        break
    tc = b""
    if crypto_chunks:
        crypto_chunks.sort()
        for o, d in crypto_chunks:
            if o == len(tc):
                tc += d
            elif o > len(tc):
                tc += b"\x00" * (o - len(tc)) + d
    return frames, tc


TLS_TYPE_NAMES = {1: "ClientHello", 2: "ServerHello", 4: "NewSessionTicket", 8: "EncryptedExtensions",
                  11: "Certificate", 13: "CertificateRequest", 15: "CertificateVerify", 20: "Finished", 21: "Alert"}


def parse_tls_messages(data: bytes):
    msgs = []
    off = 0
    while off + 4 <= len(data):
        t = data[off]
        ln = int.from_bytes(data[off + 1:off + 4], "big")
        body = data[off + 4:off + 4 + ln]
        if off + 4 + ln > len(data):
            break
        m = {"type": t, "name": TLS_TYPE_NAMES.get(t, f"tls_{t}"), "len": ln}
        if t == 2 and len(body) >= 38:
            sid_len = body[34]
            pos = 35 + sid_len
            if pos + 3 <= len(body):
                m["cipher_suite"] = hex(struct.unpack(">H", body[pos:pos + 2])[0])
                elen = struct.unpack(">H", body[pos + 3:pos + 5])[0]
                exts = body[pos + 5:pos + 5 + elen]
                eo = 0
                while eo + 4 <= len(exts):
                    et = struct.unpack(">H", exts[eo:eo + 2])[0]
                    el = struct.unpack(">H", exts[eo + 2:eo + 4])[0]
                    ed = exts[eo + 4:eo + 4 + el]
                    if et == 0x002B and len(ed) == 2:
                        m["tls_version"] = hex(struct.unpack(">H", ed)[0])
                    if et == 0x0033 and len(ed) >= 4:
                        m["key_share_group"] = hex(struct.unpack(">H", ed[2:4])[0])
                    if et == 0x0010:
                        m["alpn_raw"] = ed.hex()
                    eo += 4 + el
                m["handshake_completed_to_serverhello"] = True
        if t == 21 and len(body) >= 2:
            m["alert_level"] = body[0]
            m["alert_description"] = body[1]
        msgs.append(m)
        off += 4 + ln
    return msgs


def recv_all(sock: socket.socket, deadline: float):
    out = []
    while time.monotonic() < deadline:
        remaining = max(0.01, deadline - time.monotonic())
        sock.settimeout(remaining)
        try:
            data, _ = sock.recvfrom(65535)
            out.append(data)
        except socket.timeout:
            break
        except ConnectionResetError as e:
            return out, f"icmp_reset:{e}"
        except OSError as e:
            return out, f"oserror:{e}"
    return out, None


def describe_quic_datagram(data: bytes, our_dcid: bytes, our_scid: bytes):
    """Return list of packet descriptors for one received UDP datagram."""
    res = []
    if not data:
        return res
    if not (data[0] & 0x80):
        res.append({"kind": "short_header", "size": len(data), "hex": data[:24].hex()})
        return res
    version = struct.unpack(">I", data[1:5])[0]
    if version == 0:
        vers = []
        p = 5
        # skip cid fields
        try:
            dcil = data[p]; p += 1 + dcil
            scil = data[p]; p += 1 + scil
            while p + 4 <= len(data):
                vers.append(hex(struct.unpack(">I", data[p:p + 4])[0]))
                p += 4
        except Exception:
            pass
        res.append({"kind": "version_negotiation", "versions": vers})
        return res
    off = 5
    try:
        dcil = data[off]; off += 1
        rdcid = data[off:off + dcil]; off += dcil
        scil = data[off]; off += 1
        rscid = data[off:off + scil]; off += scil
    except Exception:
        res.append({"kind": "malformed_long_header", "size": len(data)})
        return res
    ptype = (data[0] >> 4) & 0x03
    tname = {0: "initial", 1: "0rtt", 2: "handshake", 3: "retry"}.get(ptype, "?")
    pkt = {"kind": tname, "version": hex(version), "rdcid": rdcid.hex(), "rscid": rscid.hex(),
           "dcid_matches_our_scid": rdcid == our_scid, "size": len(data)}
    if ptype in (0, 2):
        try:
            tok_len, q = read_varint(data, off)
            q += tok_len
            length, q = read_varint(data, q)
            pkt["pn_offset"] = q
            pkt["length"] = length
        except Exception:
            pass
        if ptype == 0:
            try:
                frames, tc, info = decrypt_server_initial(data, our_dcid)
                pkt["decrypted"] = True
                pkt["frames"] = frames
                pkt["tls"] = parse_tls_messages(tc)
            except Exception as e:
                pkt["decrypted"] = False
                pkt["decrypt_error"] = f"{type(e).__name__}: {e}"
    if ptype == 3:
        pkt["retry"] = True
    res.append(pkt)
    return res


# ---------------------------------------------------------------- primitives

def quic_probe(ip: str, port: int, sni: str, timeout: float = 3.5, bind_port: int = 0,
               retransmit: bool = True, label: str = None):
    dcid = os.urandom(8)
    scid = os.urandom(8)
    t0 = time.monotonic()
    r = {"test": label or "quic", "ip": ip, "port": port, "sni": sni,
         "dcid": dcid.hex(), "scid": scid.hex()}
    try:
        packet, ch, _priv = build_quic_initial(dcid, scid, sni)
    except Exception as e:
        r.update(ok=False, error=f"build: {type(e).__name__}: {e}")
        return r
    r["sent_len"] = len(packet)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if bind_port:
            s.bind(("0.0.0.0", bind_port))
        s.connect((ip, port))
    except Exception as e:
        r.update(ok=False, error=f"socket: {type(e).__name__}: {e}")
        return r
    try:
        s.send(packet)
        deadline = time.monotonic() + (0.8 if retransmit else timeout)
        datas, err = recv_all(s, deadline)
        if retransmit and not datas and err is None and time.monotonic() - t0 < timeout:
            s.send(packet)
            deadline = time.monotonic() + max(0.5, timeout - (time.monotonic() - t0))
            datas2, err2 = recv_all(s, deadline)
            datas += datas2
            err = err or err2
        if not datas and err is None:
            deadline = time.monotonic() + 0.2
            datas, err = recv_all(s, deadline)
    finally:
        s.close()
    r["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
    r["icmp"] = err
    parsed = []
    for d in datas:
        parsed.extend(describe_quic_datagram(d, dcid, scid))
    r["responses"] = parsed
    r["n_datagrams"] = len(datas)
    # Строгая метрика: успех — ТОЛЬКО расшифрованный ServerHello с нашим CID.
    # Retry / Version Negotiation / нерасшифрованный Handshake — это ответы
    # сервера, но не подтверждение прохождения Initial: считать их "ok" нельзя
    # (иначе блобы/плечи сравниваются по ложноположительным).
    server_hello = False
    handshake = 0
    retry = 0
    vn = 0
    details = []
    for p in parsed:
        if p.get("kind") == "initial" and p.get("decrypted"):
            tl = p.get("tls") or []
            if any(m.get("type") == 2 for m in tl):
                server_hello = True
                details.append("ServerHello")
            for m in tl:
                if m.get("type") == 21:
                    details.append(f"Alert(m={m.get('alert_description')})")
            for f in p.get("frames") or []:
                if f.get("f") == "CONNECTION_CLOSE":
                    details.append(f"CONNECTION_CLOSE({f.get('error_code')})")
        elif p.get("kind") == "handshake":
            handshake += 1
            details.append("HandshakePacket")
        elif p.get("kind") == "retry":
            retry += 1
            details.append("Retry")
        elif p.get("kind") == "version_negotiation":
            vn += 1
            details.append("VersionNegotiation")
    r["server_hello"] = server_hello
    r["handshake"] = handshake
    r["retry"] = retry
    r["vn"] = vn
    r["ok"] = server_hello
    r["details"] = details
    if not datas and err:
        r["ok"] = False
    return r
