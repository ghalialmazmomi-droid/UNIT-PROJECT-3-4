(() => {
    const panel = document.getElementById("booking-clock");
    if (!panel) return;
    const element = id => panel.querySelector("#" + id);
    const pad = n => String(n).padStart(2, "0");
    function format(seconds) {
        return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
            .map(pad).join(":");
    }

    const state = JSON.parse(document.getElementById("clock-data").textContent);
    const start = Date.parse(state.start);
    const end = Date.parse(state.end);
    let offset = Date.parse(state.now) - Date.now();
    let entered = Date.parse(state.entered);
    let lastSync = Date.now();
    let syncing = false;

    async function sync() {
        if (syncing || document.hidden) return;
        syncing = true;
        lastSync = Date.now();
        try {
            const response = await fetch(panel.dataset.url, {cache: "no-store"});
            if (!response.ok || response.redirected) return;
            const data = await response.json();
            if (data.active !== state.active || data.start !== state.start || data.end !== state.end) {
                location.reload();
                return;
            }
            offset = Date.parse(data.now) - Date.now();
            entered = Date.parse(data.entered);
            render();
        } catch {
            // Continue from the last server time while offline.
        } finally {
            syncing = false;
        }
    }

    function render() {
        const now = Date.now() + offset;
        const before = now < start;
        const ended = now >= end;
        const checkedIn = Number.isFinite(entered);
        element("waiting").hidden = checkedIn;
        element("arrived").hidden = !checkedIn;
        if (checkedIn) {
            element("arrived").querySelector("bdi").textContent =
                new Date(entered).toLocaleTimeString("en-GB", {timeZone: "Asia/Riyadh", hour12: false});
            const elapsed = Math.max(0, Math.min(now, end) - entered);
            element("elapsed").querySelector("bdi").textContent = format(Math.floor(elapsed / 1000));
        }
        element("elapsed").hidden = !checkedIn;
        element("since").hidden = ended;
        element("duration").hidden = !ended;
        element("until").hidden = !before;
        element("left").hidden = before;
        element("ongoing").hidden = before || ended;
        element("ended").hidden = !ended;
        element("remaining").textContent = format(Math.max(0, Math.ceil(((before ? start : end) - now) / 1000)));
        element("time-panel").hidden = false;
        if (!before && !checkedIn && lastSync + offset < end &&
            (ended || lastSync + 10000 <= Date.now())) sync();
    }
    render();
    const timer = setInterval(() => {
        render();
        if (Date.now() + offset >= end && !syncing) clearInterval(timer);
    }, 1000);
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) sync();
    });
})();
