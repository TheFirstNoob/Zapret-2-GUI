-- Source: https://github.com/Flowseal/zapret-discord-youtube/blob/d6d629e319a1fef72f6c92226b21e85e56d178bc/lua/wssize-compensate.lua
-- Upstream implementation, unchanged; used by the opt-in YouTube WS presets.
--[=[
MIT License

Copyright (c) 2016-2026 bol-van
Copyright (c) 2024-2026 Flowseal

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
]=]

local function window_shift(tcp)
    local index = find_tcp_option(tcp.options, TCP_KIND_SCALE)
    local data = index and tcp.options[index].data
    if type(data) == "string" and #data == 1 then
        local shift = data:byte(1)
        if shift <= 14 then return shift end
    end
end

function wssize_compensate(_, desync)
    local dis, track = desync.dis, desync.track
    local tcp = dis.tcp
    if not tcp or not track or dis.frag or dis.frag_off or
       find_tcp_option(tcp.options, TCP_KIND_MD5) or find_tcp_option(tcp.options, TCP_KIND_AO) then
        return
    end

    local flags = bitand(tcp.th_flags, TH_SYN + TH_ACK + TH_FIN + TH_RST)
    local has_data = #(dis.payload or "") > 0
    local state = track.lua_state.wssize_compensate

    -- todo: custom scale factor

    if desync.outgoing and flags == TH_SYN then
        local shift = window_shift(tcp)
        if has_data or not shift or shift <= 1 then
            track.lua_state.wssize_compensate = nil
        elseif not state or state.syn_seq ~= tcp.th_seq then
            track.lua_state.wssize_compensate = {
                syn_seq = tcp.th_seq,
                multiplier = 2 ^ (shift - 1),
            }
        end
        return
    end

    if not state then return end
    if not desync.outgoing then
        if flags == TH_SYN + TH_ACK and tcp.th_ack == u32add(state.syn_seq, 1) then
            state.scaling = window_shift(tcp) ~= nil
        end
        return
    end

    if not state.past_cutoff then
        state.past_cutoff = has_data
        return
    end

    if not state.scaling or bitand(flags, TH_ACK) == 0 or bitand(flags, TH_SYN + TH_RST) ~= 0 then
        return
    end

    local window = math.min(65535, tcp.th_win * state.multiplier)
    if window ~= tcp.th_win then
        tcp.th_win = window
        return VERDICT_MODIFY
    end
end
