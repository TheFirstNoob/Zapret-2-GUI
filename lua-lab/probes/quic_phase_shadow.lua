-- Lua Lab / passive QUIC phase shadow (draft from SOL wave2 2026-11-30).
-- NOT production, NOT wired into launcher. VERDICT_PASS only; no packet modification.
-- Hook: UDP both directions, payload=all; one instance; replay_first.

function quic_phase_shadow(_, d)
    local dis, tr = d.dis, d.track
    if not dis or not dis.udp or not tr or not tr.lua_state then
        return VERDICT_PASS
    end
    if dis.frag or dis.frag_off or not replay_first(d) then
        return VERDICT_PASS
    end
    local initial = d.outgoing and d.l7payload == "quic_initial"
    local s = tr.lua_state.w2_quic
    if not s and not initial then return VERDICT_PASS end
    if not s then s = {}; tr.lua_state.w2_quic = s end
    if initial and not s.initial then
        s.initial = true
        DLOG("quic_phase_shadow initial_classified")
    elseif not d.outgoing and not s.rx and #(dis.payload or "") > 0 then
        s.rx = true
        DLOG("quic_phase_shadow in_udp_nonempty")
    end
    return VERDICT_PASS
end
