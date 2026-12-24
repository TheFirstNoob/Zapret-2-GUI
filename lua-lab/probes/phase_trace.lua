-- Lua Lab / passive TCP phase observer (draft from SOL wave2 2026-11-30).
-- NOT production, NOT wired into launcher. VERDICT_PASS only; no packet modification.
-- Hook: both directions, payload=all; one instance; replay_first.

function phase_trace(_, d)
    local dis, tr = d.dis, d.track
    local tcp = dis and dis.tcp
    if not tcp or not tr or not tr.lua_state or dis.frag or dis.frag_off then
        return VERDICT_PASS
    end
    if not replay_first(d) then return VERDICT_PASS end
    local s = tr.lua_state.w2_tcp
    if not s then s = {}; tr.lua_state.w2_tcp = s end
    local f = bitand(tcp.th_flags, TH_SYN + TH_ACK + TH_FIN + TH_RST)
    local event
    if d.outgoing and f == TH_SYN then
        if s.syn == nil then s.syn, event = tcp.th_seq, "syn_seen" end
    elseif not d.outgoing and f == TH_SYN + TH_ACK then
        if s.syn ~= nil and not s.synack and tcp.th_ack == u32add(s.syn, 1) then
            s.synack, event = true, "synack_matched"
        end
    elseif d.outgoing and d.l7payload == "tls_client_hello" and not s.ch then
        s.ch, event = true, "ch_classified"
    elseif not d.outgoing and bitand(f, TH_RST) ~= 0 and not s.rst then
        s.rst, event = true, "rst_seen"
    elseif not d.outgoing and s.ch and not s.rx and #(dis.payload or "") > 0 then
        s.rx, event = true, "in_tcp_data_after_ch"
    end
    if event then DLOG("phase_trace " .. event) end
    return VERDICT_PASS
end
