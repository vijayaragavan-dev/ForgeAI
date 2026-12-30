"""Local, synthetic CyberForge measurements. Run in a fresh process."""

import asyncio
import json
import os
import time
from time import perf_counter


def working_set():
    """Current Windows process working set in MiB (no external tools)."""
    if os.name != "nt":
        return None
    import ctypes as c

    class Counters(c.Structure):
        _fields_ = [
            ("size", c.c_ulong),
            ("faults", c.c_ulong),
            ("peak", c.c_size_t),
            ("current", c.c_size_t),
            ("remaining", c.c_size_t * 8),
        ]

    counters = Counters()
    size = counters.size = c.sizeof(counters)
    if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(counters), size):
        raise c.WinError()
    return round(counters.current / 2**20, 2)


async def measure():
    started = perf_counter()
    from forgeai.tui.app import CyberForgeApp
    from forgeai.tui.dialogs import DiffViewer
    from forgeai.tui.widgets import StreamingMessage
    from forgeai.ui import StatusInfo

    values = {}

    def elapsed(start):
        return round(1000 * (perf_counter() - start), 2)

    def controller(ui, *, app_version, **kwargs):
        ui.welcome(StatusInfo(app_version, "No project", "ask", "demo", "ready"))
        ui.read("ask> ", multiline=True)
        ui.begin_task()
        ui.user("Measure UI delivery", "ask")
        ui.state("EXECUTING")
        start = perf_counter()
        for _ in range(1000):
            ui.stream("word ")
        values["enqueue_1000_ms"] = elapsed(start)
        while not ui.cancelled():
            time.sleep(0.001)
        values["cancel_observed_ms"] = elapsed(cancel_start)
        ui.end_stream(cancelled=True)
        ui.state("CANCELLED")
        ui.reset_cancel()
        ui.read("ask> ", multiline=True)
        for index in range(200):
            ui.info(f"History event {index}: " + "example text " * 8)
        ui.read("ask> ", multiline=True)
        patch = "--- a/example.py\n+++ b/example.py\n@@ -0,0 +1,1000 @@\n" + "".join(
            f"+value_{i} = {i}\n" for i in range(1000)
        )
        ui.diff("ok", patch)
        ui.read("ask> ", multiline=True)

    app = CyberForgeApp(demo=controller)
    async with app.run_test(size=(130, 34)) as pilot:

        async def wait(predicate):
            async with asyncio.timeout(90):
                while not predicate():
                    await asyncio.sleep(0.002)
                await pilot.pause()

        await wait(lambda: app.state.reading)
        values["startup_ms"] = elapsed(started)
        values["idle_mib"] = working_set()
        start = perf_counter()
        cpu = time.process_time()
        await asyncio.sleep(5)
        values["idle_pct_one_core"] = round(
            100 * (time.process_time() - cpu) / (perf_counter() - start), 2
        )
        start = perf_counter()
        app.submit_composer("stream")
        await wait(lambda: app.state.stream_active)
        values["submit_to_stream_ms"] = elapsed(start)
        cancel_start = perf_counter()
        app.action_cancel()
        await wait(lambda: app.state.reading)
        values["cancel_to_idle_ms"] = elapsed(cancel_start)
        assert app.query_one(StreamingMessage).text_value == "word " * 1000
        start = perf_counter()
        app.submit_composer("history")
        await wait(lambda: app.state.reading)
        values["history_200_ms"] = elapsed(start)
        assert len(app.query(".notice-card")) == 200
        values["history_mib"] = working_set()
        latencies = []
        for width in (100, 76, 48, 130):
            start = perf_counter()
            await pilot.resize_terminal(width, 28)
            await pilot.pause()
            latencies.append(elapsed(start))
        values["resizes_ms"] = latencies
        start = perf_counter()
        app.submit_composer("diff")
        await wait(lambda: isinstance(app.screen, DiffViewer) and app.screen.is_mounted)
        values["diff_1000_ms"] = elapsed(start)
        values["diff_mib"] = working_set()
        assert "value_999" in app.screen.render_body(app.palette).plain
        app.screen.action_cancel()
        await wait(lambda: app.state.reading)
        app.action_quit()
    app.controller_thread.join(2)
    assert not app.controller_thread.is_alive()
    return values


if __name__ == "__main__":
    print(json.dumps(asyncio.run(measure()), indent=2))
