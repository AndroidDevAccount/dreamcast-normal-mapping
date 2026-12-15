-- Flycast supplies a port A controller. The Python runner prepends ELF addresses.
local A, B, START, DOWN = 4, 2, 8, 32
local CLOSED, WAIT_RELEASE, READY = 0, 1, 2
local read = flycast.memory.read32
local read8 = flycast.memory.read8
local write32 = flycast.memory.write32
local function read_cstr(addr, maxlen)
    local chars = {}
    for i = 0, (maxlen or 64) - 1 do
        local b = read8(addr + i)
        if b == 0 then break end
        chars[#chars + 1] = string.char(b)
    end
    return table.concat(chars)
end
local function frame() return read(lab_stats + 4) end
local function menu() return read(lab_stats + 8) == 1 end
local function test() return read(lab_stats + 12) end
local function rendered() return read(lab_stats + 23 * 4) end
local function prompt() return read(lab_exit_prompt) end

local function record(line)
    local file = assert(io.open('controller-results.txt', 'a'))
    file:write(line, '\n')
    file:close()
end

local function until_true(description, check)
    for tick = 1, 3600 do
        if check() then return end
        coroutine.yield()
    end
    error('Timed out waiting for ' .. description)
end

local function buttons(mask)
    flycast.input.releaseButtons(1, A | B | START | DOWN)
    flycast.input.pressButtons(1, mask)
    until_true('Maple poll of buttons ' .. mask, function()
        return (read(lab_buttons) & (A | B | START | DOWN)) == mask
    end)
end

local function check_scene(n)
    assert(not menu() and test() == n, 'Unexpected exit from test ' .. n)
end

local function hold(frames, check)
    local target = frame() + frames
    until_true('application frames', function()
        check()
        return frame() >= target
    end)
end

local function suite()
    until_true('release menu', function()
        return read(lab_stats) == 0x53394c42 and menu() and frame() > 4
    end)
    buttons(A)
    until_true('disc check', function() return read(lab_checking) ~= 0 end)
    buttons(0)
    buttons(START)
    until_true('disc check cancellation', function() return read(lab_checking) == 0 end)
    assert(menu() and prompt() == CLOSED)
    buttons(0)
    record('00 disc check launches and Start cancels')

    for n = 1, 17 do
        buttons(DOWN)
        until_true('selection ' .. n, function() return read(lab_choice) == n end)
        buttons(0)
        buttons(A)
        until_true('test ' .. n, function() return not menu() and test() == n end)
        if n == 1 then
            -- Keep the launch button down and add Start after the scene is live.
            hold(8, function() check_scene(n); assert(prompt() == CLOSED) end)
            buttons(A | START)
            until_true('exit prompt', function() return prompt() == WAIT_RELEASE end)
            hold(8, function() check_scene(n); assert(prompt() == WAIT_RELEASE) end)
            buttons(A)
            hold(8, function() check_scene(n); assert(prompt() == WAIT_RELEASE) end)
            buttons(0)
            until_true('released exit buttons', function() return prompt() == READY end)
            buttons(B)
            until_true('cancelled exit', function() return prompt() == CLOSED end)
            check_scene(n)
            record('01 held launch A plus Start opens the prompt, releasing only Start cannot confirm, B resumes')
        end
        buttons(0)
        local target = rendered() + 30
        until_true('30 rendered frames of test ' .. n, function()
            check_scene(n)
            assert(prompt() == CLOSED)
            return rendered() >= target
        end)
        buttons(START)
        until_true('prompt while holding Start', function() return prompt() == WAIT_RELEASE end)
        hold(5, function() check_scene(n); assert(prompt() == WAIT_RELEASE) end)
        buttons(0)
        until_true('ready to confirm', function() return prompt() == READY end)
        buttons(A)
        until_true('return to selected test', menu)
        assert(read(lab_menu_alert) == 0, 'Confirmed exit unexpectedly raised alert banner')
        hold(4, function() assert(menu() and read(lab_choice) == n, 'Held A relaunched a test') end)
        buttons(0)
        record(('%02d stayed active for 30 rendered frames and returned only after confirmation'):format(n))
    end
    if write32 then
        -- Inject a simulated TA INPUT ERROR fault while Test 17 is active and verify obvious menu alert.
        buttons(A)
        until_true('test 17 for fault check', function() return not menu() and test() == 17 end)
        buttons(0)
        local target = rendered() + 5
        until_true('5 rendered frames before fault injection', function() return rendered() >= target end)
        write32(lab_fault, 3)
        until_true('fault return to menu', menu)
        assert(read(lab_menu_alert) == 1, 'Fault abort did not raise menu alert banner')
        local status = read_cstr(lab_menu_status, 72)
        assert(status:find('ABORT TEST 17') and status:find('TA INPUT ERROR'), 'Unexpected fault status: ' .. status)
        record('Simulated TA INPUT ERROR aborted test 17 and displayed alert: ' .. status)
        -- Verify launching a test clears the fault alert cleanly.
        buttons(A)
        until_true('relaunch test 17 after fault', function() return not menu() and test() == 17 end)
        assert(read(lab_menu_alert) == 0, 'Relaunch did not clear previous alert')
        buttons(0)
        buttons(START)
        until_true('exit prompt after relaunch', function() return prompt() == WAIT_RELEASE end)
        buttons(0)
        until_true('exit prompt ready after relaunch', function() return prompt() == READY end)
        buttons(A)
        until_true('clean exit after fault recovery', menu)
        assert(read(lab_menu_alert) == 0, 'Clean exit left alert raised')
        buttons(0)
        record('Relaunch cleared alert and returned cleanly after confirmation')
    end
    record('PASS')
end

local task = coroutine.create(suite)
flycast_callbacks = {vblank = function()
    if coroutine.status(task) == 'dead' then return end
    local ok, message = coroutine.resume(task)
    if not ok then record('FAIL ' .. tostring(message)) end
end}
