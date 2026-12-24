
const canvas = document.getElementById("gameCanvas");
const ctx = canvas.getContext("2d", {
    willReadFrequently: true
});

const chart = document.getElementById("delayChart");
const chartCtx = chart.getContext("2d");

let target = {
    x: 300,
    y: 200,
    radius: 25,
    color: "#808080",
    state: "loading"
};

let messageCount = 0;
let previousMessageTime = null;
let delayHistory = [];

const MAX_CHART_POINTS = 60;
let socket = null;
let reconnectTimer = null;
let reconnectDelay = 1000;
let isPageClosing = false;

// =====================================
// DASHBOARD HELPERS
// =====================================

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

function logEvent(message) {
    const logs = document.getElementById("eventLogs");
    const item = document.createElement("div");

    item.className = "log";
    item.textContent =
        new Date().toLocaleTimeString() + " - " + message;

    logs.prepend(item);

    while (logs.children.length > 50) {
        logs.lastChild.remove();
    }
}

function setConnectionStatus(connected) {
    const status = document.getElementById("connectionStatus");
    const wsStatus = document.getElementById("wsStatus");

    status.textContent = connected ? "LIVE ●" : "OFFLINE";
    wsStatus.textContent = connected ? "Connected" : "Disconnected";

    status.className = connected ? "status green" : "status red";
    wsStatus.className = connected ? "value green" : "value red";
}

function updateDashboard() {
    setText("coordinates", `${target.x}, ${target.y}`);

    setText("canvasStatus", target.state.toUpperCase());

    const element = document.getElementById("canvasStatus");
    element.className =
        target.state === "active" ? "value green" : "value yellow";
}

window.getCanvasTarget = function () {
    return {
        x: target.x,
        y: target.y,
        radius: target.radius,
        state: target.state
    };
};

window.updateTestStatus = function (raceStatus, breakerStatus) {
    setText("raceStatus", raceStatus);
    setText("breakerStatus", breakerStatus);
};

window.canvasReadyPromise = new Promise(resolve => {
    window.resolveCanvasReady = resolve;
});

// =====================================
// CANVAS DRAWING
// =====================================

function drawCanvas() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.beginPath();

    ctx.arc(
        target.x,
        target.y,
        target.radius,
        0,
        Math.PI * 2
    );

    ctx.fillStyle = target.color;
    ctx.fill();
    ctx.closePath();

    ctx.fillStyle = "white";
    ctx.font = "18px Arial";

    ctx.fillText("State: " + target.state, 20, 30);
}

// =====================================
// LIVE MESSAGE DELAY CHART
// =====================================

function drawDelayChart() {
    const width = chart.width;
    const height = chart.height;

    chartCtx.clearRect(0, 0, width, height);

    chartCtx.fillStyle = "#0b1220";
    chartCtx.fillRect(0, 0, width, height);

    // Horizontal grid lines
    chartCtx.strokeStyle = "#334155";
    chartCtx.lineWidth = 1;

    for (let i = 1; i <= 4; i++) {
        const y = (height / 5) * i;

        chartCtx.beginPath();
        chartCtx.moveTo(45, y);
        chartCtx.lineTo(width - 15, y);
        chartCtx.stroke();
    }

    chartCtx.fillStyle = "#94a3b8";
    chartCtx.font = "13px Arial";
    chartCtx.fillText("Delay (ms)", 10, 18);

    if (delayHistory.length === 0) {
        chartCtx.fillText(
            "Waiting for WebSocket messages...",
            45,
            height / 2
        );
        return;
    }

    const maxDelay = Math.max(
        1000,
        ...delayHistory
    );

    chartCtx.beginPath();

    delayHistory.forEach((delay, index) => {
        const x = 45 +
            (index / Math.max(1, MAX_CHART_POINTS - 1)) *
            (width - 65);

        const y = height - 25 -
            (delay / maxDelay) * (height - 55);

        if (index === 0) {
            chartCtx.moveTo(x, y);
        } else {
            chartCtx.lineTo(x, y);
        }
    });

    chartCtx.strokeStyle = "#22c55e";
    chartCtx.lineWidth = 3;
    chartCtx.stroke();

    // Latest data point
    const lastIndex = delayHistory.length - 1;
    const lastX = 45 +
        (lastIndex / Math.max(1, MAX_CHART_POINTS - 1)) *
        (width - 65);

    const lastY = height - 25 -
        (delayHistory[lastIndex] / maxDelay) *
        (height - 55);

    chartCtx.beginPath();
    chartCtx.arc(lastX, lastY, 5, 0, Math.PI * 2);
    chartCtx.fillStyle = "#86efac";
    chartCtx.fill();

    chartCtx.fillStyle = "#94a3b8";
    chartCtx.fillText(
        `${delayHistory[lastIndex]} ms`,
        Math.min(lastX + 10, width - 80),
        Math.max(lastY - 10, 30)
    );
}

function recordMessageDelay(delay) {
    const roundedDelay = Math.round(delay);

    delayHistory.push(roundedDelay);

    if (delayHistory.length > MAX_CHART_POINTS) {
        delayHistory.shift();
    }

    setText("messageDelay", roundedDelay + " ms");

    drawDelayChart();
}

// =====================================
// WEBSOCKET CONNECTION
// =====================================

function connectWebSocket() {
    if (isPageClosing) return;

    const protocol =
        location.protocol === "https:" ? "wss:" : "ws:";

    socket = new WebSocket(
        protocol + "//" + location.host + "/ws"
    );

    socket.onopen = function () {
        reconnectDelay = 1000;

        setConnectionStatus(true);
        logEvent("WebSocket connected successfully");
    };

    socket.onmessage = async function (event) {
        try {
            const message = JSON.parse(event.data);

            // Corrupted mathematical state handling
            if (message.balance !== undefined) {
                logEvent("Corrupted mathematical state received");

                const response = await fetch("/validate-state", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: event.data
                });

                const result = await response.json();

                if (!response.ok) {
                    logEvent(
                        "Structured validation rejected invalid state"
                    );

                    console.error(
                        "STRUCTURED STATE VALIDATION ERROR:",
                        result
                    );

                    return;
                }

                logEvent("Mathematical state accepted");
                return;
            }

            if (message.type !== "target") return;

            messageCount++;

            setText("messageCount", messageCount);

            const now = performance.now();

            if (previousMessageTime !== null) {
                recordMessageDelay(now - previousMessageTime);
            }

            previousMessageTime = now;

            target.x = message.x;
            target.y = message.y;
            target.color = message.color || "#00cc66";
            target.state = message.state || "active";

            drawCanvas();
            updateDashboard();

            if (message.sequence !== undefined) {
                logEvent(
                    `Message #${message.sequence}: ` +
                    `X=${target.x}, Y=${target.y}`
                );
            } else {
                logEvent(
                    `Target updated: X=${target.x}, Y=${target.y}`
                );
            }

        } catch (error) {
            console.error("Message processing error:", error);
            logEvent("Message processing error");
        }
    };

    socket.onerror = function (error) {
        console.error("WebSocket error:", error);
        logEvent("WebSocket connection error");
    };

    socket.onclose = function () {
        setConnectionStatus(false);
        logEvent("WebSocket disconnected");

        if (!isPageClosing) {
            logEvent(
                `Reconnecting in ${reconnectDelay / 1000} seconds`
            );

            clearTimeout(reconnectTimer);

            reconnectTimer = setTimeout(
                connectWebSocket,
                reconnectDelay
            );

            reconnectDelay = Math.min(
                reconnectDelay * 2,
                10000
            );
        }
    };
}

// =====================================
// PIXEL-BASED CANVAS STATE DETECTION
// =====================================

let loadingStateDetected = false;
let activeStateDetected = false;

function detectCanvasPixels() {
    const imageData = ctx.getImageData(
        0,
        0,
        canvas.width,
        canvas.height
    );

    const pixels = imageData.data;

    let greyPixelCount = 0;
    let greenPixelCount = 0;

    for (let i = 0; i < pixels.length; i += 16) {
        const red = pixels[i];
        const green = pixels[i + 1];
        const blue = pixels[i + 2];

        if (
            red >= 120 && red <= 135 &&
            green >= 120 && green <= 135 &&
            blue >= 120 && blue <= 135
        ) {
            greyPixelCount++;
        }

        if (
            red === 0 &&
            green === 204 &&
            blue === 102
        ) {
            greenPixelCount++;
        }
    }

    if (greyPixelCount > 20 && !loadingStateDetected) {
        loadingStateDetected = true;
        logEvent("Grey loading pixels detected");
    }

    if (
        loadingStateDetected &&
        greenPixelCount > 20 &&
        !activeStateDetected
    ) {
        activeStateDetected = true;

        logEvent("Green active pixels detected");
        logEvent("Canvas state transition confirmed");

        window.resolveCanvasReady(
            window.getCanvasTarget()
        );
    }

    if (!activeStateDetected) {
        requestAnimationFrame(detectCanvasPixels);
    }
}

// =====================================
// SERVER METRICS MONITORING
// =====================================

async function syncServerMetrics() {
    try {
        const response = await fetch("/metrics", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Metrics endpoint unavailable");
        }

        const data = await response.json();

        setText("serverMessages", data.messages_sent);
        setText("activeConnections", data.active_connections);
        setText(
            "serverUptime",
            Number(data.uptime_seconds).toFixed(1) + " sec"
        );

        if (data.last_message_at) {
            const date = new Date(data.last_message_at);

            setText(
                "lastMessageTime",
                date.toLocaleTimeString()
            );
        }

    } catch (error) {
        console.error("Server metrics error:", error);
        setText("lastMessageTime", "Unavailable");
    }
}

// =====================================
// AUTOMATION STATUS SYNCHRONISATION
// =====================================

async function syncTestStatus() {
    try {
        const response = await fetch("/test-status", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Unable to fetch test status");
        }

        const status = await response.json();

        const raceElement =
            document.getElementById("raceStatus");

        const breakerElement =
            document.getElementById("breakerStatus");

        raceElement.textContent = status.race;
        breakerElement.textContent = status.circuit_breaker;

        raceElement.className = "value";
        breakerElement.className = "value";

        if (status.race === "PASSED") {
            raceElement.classList.add("green");
        } else if (status.race === "FAILED") {
            raceElement.classList.add("red");
        }

        if (status.circuit_breaker === "PASSED" ||
            status.circuit_breaker === "CLOSED") {
            breakerElement.classList.add("green");
        }

        if (status.circuit_breaker === "OPEN") {
            breakerElement.classList.add("red");
        }

    } catch (error) {
        console.error("Test status synchronisation error:", error);
    }
}

// =====================================
// START MONITORING
// =====================================

drawCanvas();
drawDelayChart();
updateDashboard();

requestAnimationFrame(detectCanvasPixels);

connectWebSocket();

syncServerMetrics();
syncTestStatus();

setInterval(syncServerMetrics, 1000);
setInterval(syncTestStatus, 1000);

window.addEventListener("beforeunload", function () {
    isPageClosing = true;
    clearTimeout(reconnectTimer);

    if (socket) {
        socket.close();
    }
});
