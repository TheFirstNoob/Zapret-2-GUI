-- Lua Lab / stall_watch — passive full-connection observer (DRAFT).
-- Goal: catch a mid-roll YouTube data gap, not only the handshake/first data.
-- No packet modification. Requires --lua-init for this file and --writable=<dir>
-- (log is append-only WRITABLE/stall_watch.log). Intended for an explicit
-- googlevideo test profile, both directions, payload=all, one instance.

local gap_default_s = 2.0
local progress_default_s = 30
local next_flow_id = 0

local function fmt_time(epoch)
    return os.date("%Y-%m-%d %H:%M:%S", epoch)
end

local function write_event(event, rest)
    local line = fmt_time(os.time()) .. " event=" .. event
    if rest and #rest > 0 then line = line .. " " .. rest end
    local wdir = os.getenv("WRITABLE")
    if wdir and wdir ~= "" then
        local f = io.open(wdir .. "/stall_watch.log", "a")
        if f then
            f:write(line, "\n")
            f:close()
            return
        end
    end
    if type(DLOG) == "function" then DLOG("stall_watch " .. line) end
end

local function fmt_peer(dis)
    if not dis then return "-" end
    if dis.ip then return tostring(dis.ip.ip_dst or "-") end
    if dis.ip6 then return tostring(dis.ip6.ip6_dst or "-") end
    return "-"
end

-- State is per conntrack flow (track.lua_state), so it survives the whole video.
function stall_watch(ctx, d)
    local dis = d and d.dis
    if not dis or not (dis.tcp or dis.udp) then return VERDICT_PASS end
    if not d.track or not d.track.lua_state then return VERDICT_PASS end
    if not replay_first(d) then return VERDICT_PASS end

    local dt = (d.track.pos and d.track.pos.dt) or 0
    local plen = #(dis.payload or "")
    local outgoing = d.outgoing and true or false
    local dir = outgoing and "out" or "in"
    local st = d.track.lua_state.stall_watch

    if not st then
        next_flow_id = next_flow_id + 1
        local gap_s = tonumber(d.arg and d.arg.gap_ms) and tonumber(d.arg.gap_ms) / 1000 or gap_default_s
        local progress_s = tonumber(d.arg and d.arg.progress_s) or progress_default_s
        if gap_s <= 0 then gap_s = gap_default_s end
        if progress_s < 1 then progress_s = 1 end
        st = {
            id = next_flow_id, wall0 = os.time() - dt,
            proto = dis.tcp and "tcp" or "udp",
            bytes_in = 0, bytes_out = 0, pkts_in = 0, pkts_out = 0,
            gap_s = gap_s, progress_s = progress_s,
            last_data_dt = nil, last_progress_dt = dt,
            first_data = false, ch = false, sh = false,
            quic_initial = false, rst = false, fin_out = false, fin_in = false,
        }
        d.track.lua_state.stall_watch = st
        write_event("flow_start", string.format("id=%d proto=%s peer=%s dt=%.3f host=%s",
            st.id, st.proto, fmt_peer(dis), dt, tostring(d.track.hostname or "-")))
    end

    if dis.tcp then
        local tcp = dis.tcp
        local flags = tcp.th_flags or 0
        if bitand(flags, TH_RST) ~= 0 and not st.rst then
            st.rst = true
            write_event("rst", string.format("id=%d dir=%s dt=%.3f bytes_in=%d bytes_out=%d", st.id, dir, dt, st.bytes_in, st.bytes_out))
        end
        if bitand(flags, TH_FIN) ~= 0 then
            if outgoing and not st.fin_out then st.fin_out = true; write_event("fin", string.format("id=%d dir=out dt=%.3f in=%d out=%d", st.id, dt, st.bytes_in, st.bytes_out)) end
            if not outgoing and not st.fin_in then st.fin_in = true; write_event("fin", string.format("id=%d dir=in dt=%.3f in=%d out=%d", st.id, dt, st.bytes_in, st.bytes_out)) end
        end
        if bitand(flags, TH_SYN + TH_ACK) == TH_SYN and outgoing and not st.syn then
            st.syn = true
            write_event("syn", string.format("id=%d dt=%.3f", st.id, dt))
        end
    end

    if plen > 0 then
        -- Detect a gap before folding this payload packet in, across directions.
        if st.last_data_dt and (dt - st.last_data_dt) >= st.gap_s then
            local gap = dt - st.last_data_dt
            st.stalls = (st.stalls or 0) + 1
            write_event("data_gap", string.format(
                "id=%d dir=%s gap_s=%.3f dt=%.3f bytes_in=%d bytes_out=%d phase=%s host=%s",
                st.id, dir, gap, dt, st.bytes_in, st.bytes_out,
                st.sh and "post_sh" or (st.ch and "post_ch" or "pre_ch"),
                tostring(d.track.hostname or "-")))
        end
        st.last_data_dt = dt

        if outgoing then st.bytes_out = st.bytes_out + plen; st.pkts_out = st.pkts_out + 1
        else st.bytes_in = st.bytes_in + plen; st.pkts_in = st.pkts_in + 1 end

        if not st.first_data and not outgoing then
            st.first_data = true
            write_event("first_data", string.format("id=%d dir=in len=%d dt=%.3f", st.id, plen, dt))
        end
        if outgoing and d.l7payload == "tls_client_hello" and not st.ch then
            st.ch = true
            write_event("ch", string.format("id=%d len=%d dt=%.3f host=%s", st.id, plen, dt, tostring(d.track.hostname or "-")))
        end
        if not outgoing and d.l7payload == "tls_server_hello" and not st.sh then
            st.sh = true
            write_event("sh", string.format("id=%d len=%d dt=%.3f host=%s", st.id, plen, dt, tostring(d.track.hostname or "-")))
        end
        if outgoing and d.l7payload == "quic_initial" and not st.quic_initial then
            st.quic_initial = true
            write_event("quic_initial", string.format("id=%d len=%d dt=%.3f host=%s", st.id, plen, dt, tostring(d.track.hostname or "-")))
        end
    end

    if dt - st.last_progress_dt >= st.progress_s then
        st.last_progress_dt = dt
        write_event("progress", string.format(
            "id=%d dt=%.3f in=%d out=%d pkts_in=%d pkts_out=%d phase=%s",
            st.id, dt, st.bytes_in, st.bytes_out, st.pkts_in, st.pkts_out,
            st.sh and "post_sh" or (st.ch and "post_ch" or "pre_ch")))
    end

    return VERDICT_PASS
end
