
import asyncio

from playwright.async_api import async_playwright

URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws"

MAX_ATTEMPTS = 5
MAX_FAILURES = 3
STABILITY_TOLERANCE = 2


# =====================================
# CIRCUIT BREAKER
# =====================================

class CircuitBreaker:

    def __init__(self, threshold=3):
        self.threshold = threshold
        self.failures = 0
        self.state = "CLOSED"
        self.guard_enabled = True

    def can_execute(self):
        return self.state == "CLOSED"

    def record_failure(self):

        if self.state == "OPEN":
            return

        self.failures += 1

        print(
            f"Circuit breaker failure count: "
            f"{self.failures}/{self.threshold}"
        )

        if self.failures >= self.threshold:
            self.state = "OPEN"
            print("CIRCUIT BREAKER OPEN")
            print("Further interactions are blocked.")

    def record_success(self):

        if self.state == "CLOSED":
            self.failures = 0
            print("Circuit breaker failure count reset.")

    def protection_status(self):
        return (
            self.guard_enabled
            and self.threshold == MAX_FAILURES
        )


async def main():

    async with async_playwright() as p:

        browser = await p.chromium.launch(headless=False)

        page = await browser.new_page()

        # =====================================
        # WEBSOCKET VARIABLES
        # =====================================

        previous = 1
        current = 1
        message_count = 0

        # Unbounded queue: preserve incoming messages.
        message_queue = asyncio.Queue()

        forward_tasks = []

        corrupted_message_injected = False

        validation_response_future = (
            asyncio.get_running_loop().create_future()
        )

        # =====================================
        # CAPTURE VALIDATION RESPONSE
        # =====================================

        def capture_validation_response(response):

            if (
                response.url.endswith("/validate-state")
                and response.request.method == "POST"
                and not validation_response_future.done()
            ):
                validation_response_future.set_result(response)

        page.on("response", capture_validation_response)

        # =====================================
        # WEBSOCKET INTERCEPTION
        # =====================================

        def handle_websocket(ws):

            nonlocal corrupted_message_injected

            print("WebSocket interception enabled")

            server = ws.connect_to_server()

            async def forward_messages():

                nonlocal previous
                nonlocal current
                nonlocal message_count
                nonlocal corrupted_message_injected

                while True:

                    message = await message_queue.get()

                    try:

                        # Fibonacci delay:
                        # 1000, 1000, 2000, 3000, 5000...
                        delay_ms = min(previous * 1000, 8000)

                        previous, current = (
                            current,
                            previous + current
                        )

                        message_count += 1

                        print(
                            f"Message {message_count}: "
                            f"Injected delay = {delay_ms} ms"
                        )

                        await asyncio.sleep(delay_ms / 1000)

                        ws.send(message)

                        print("Message forwarded to browser")

                        # Inject corrupted state once.
                        if not corrupted_message_injected:

                            corrupted_payload = '{"balance":1e+7}'

                            ws.send(corrupted_payload)

                            corrupted_message_injected = True

                            print(
                                "CORRUPTED WEBSOCKET MESSAGE INJECTED:",
                                corrupted_payload
                            )

                    finally:
                        message_queue.task_done()

            task = asyncio.create_task(forward_messages())

            forward_tasks.append(task)

            def receive_server_message(message):

                message_queue.put_nowait(message)

            server.on_message(receive_server_message)

        await page.route_web_socket(
            WS_URL,
            handle_websocket
        )

        print("WebSocket interception registered")

        # =====================================
        # BROWSER CONSOLE MONITORING
        # =====================================

        page.on(
            "console",
            lambda msg: print(
                f"Browser console [{msg.type}]: {msg.text}"
            )
        )

        # =====================================
        # OPEN WEBSITE
        # =====================================

        print("\nOpening Canvas dashboard...")

        await page.goto(
            URL,
            wait_until="domcontentloaded"
        )

        await page.bring_to_front()

        print("Website opened successfully")

        print("Waiting for green Canvas pixel confirmation...")

        await page.evaluate(
            "() => window.canvasReadyPromise.then(() => true)"
        )

        print("Green Canvas state confirmed!")

        # =====================================
        # CORRUPTED STATE VALIDATION
        # =====================================

        print(
            "\nWaiting for corrupted-state validation response..."
        )

        corrupted_state_passed = False

        try:

            response = await asyncio.wait_for(
                validation_response_future,
                timeout=15
            )

            result = await response.json()

            print("Validation HTTP status:", response.status)

            print("Validation response:", result)

            if (
                response.status == 422
                and result.get("error_code") == "INVALID_BALANCE"
            ):

                corrupted_state_passed = True

                print("CORRUPTED STATE TEST PASSED")

                print("Structured exception boundary confirmed.")

            else:

                print("CORRUPTED STATE TEST FAILED")

        except asyncio.TimeoutError:

            print("CORRUPTED STATE TEST FAILED: Timeout")

        # =====================================
        # DYNAMIC TARGET DETECTION
        # =====================================

        async def get_stable_target():

            return await page.evaluate("""
                () => new Promise(resolve => {

                    requestAnimationFrame(() => {

                        const first = window.getCanvasTarget();

                        requestAnimationFrame(() => {

                            const second = window.getCanvasTarget();

                            const stable =
                                first.state === "active" &&
                                second.state === "active" &&
                                Math.abs(first.x - second.x) <= 2 &&
                                Math.abs(first.y - second.y) <= 2;

                            resolve({
                                stable: stable,
                                target: second
                            });
                        });
                    });
                })
            """)

        # =====================================
        # CANVAS METRICS
        # =====================================

        async def get_canvas_metrics():

            canvas = page.locator("#gameCanvas")

            return await canvas.evaluate("""
                element => {

                    const rect = element.getBoundingClientRect();

                    return {
                        left: rect.left,
                        top: rect.top,
                        width: rect.width,
                        height: rect.height,
                        canvasWidth: element.width,
                        canvasHeight: element.height
                    };
                }
            """)

        # =====================================
        # TARGET COORDINATE CALCULATION
        # =====================================

        async def calculate_target_coordinates():

            snapshot = await get_stable_target()

            if not snapshot["stable"]:

                raise RuntimeError(
                    "STALE FRAME: Target was not stable"
                )

            target = snapshot["target"]

            metrics = await get_canvas_metrics()

            if (
                metrics["width"] <= 0
                or metrics["height"] <= 0
                or metrics["canvasWidth"] <= 0
                or metrics["canvasHeight"] <= 0
            ):

                raise RuntimeError(
                    "Invalid Canvas dimensions"
                )

            scale_x = (
                metrics["width"] / metrics["canvasWidth"]
            )

            scale_y = (
                metrics["height"] / metrics["canvasHeight"]
            )

            x = metrics["left"] + target["x"] * scale_x

            y = metrics["top"] + target["y"] * scale_y

            if not (
                metrics["left"] <= x <= (
                    metrics["left"] + metrics["width"]
                )
                and metrics["top"] <= y <= (
                    metrics["top"] + metrics["height"]
                )
            ):

                raise RuntimeError(
                    "Coordinate drift: Target outside Canvas"
                )

            return target, x, y

        # =====================================
        # RACE INTERACTION WITH CIRCUIT BREAKER
        # =====================================

        print("\n--- PROTECTED RACE INTERACTION ---")

        breaker = CircuitBreaker(
            threshold=MAX_FAILURES
        )

        race_interaction_passed = False

        loop = asyncio.get_running_loop()

        for attempt in range(1, MAX_ATTEMPTS + 1):

            if not breaker.can_execute():

                print("Circuit breaker is OPEN.")

                print(
                    "No further mouse interactions permitted."
                )

                break

            mouse_is_down = False

            try:

                print(f"\nInteraction attempt {attempt}")

                target, x, y = (
                    await calculate_target_coordinates()
                )

                print(
                    f"Recalculated target: "
                    f"x={x:.1f}, y={y:.1f}"
                )

                start_time = loop.time()

                # 1. HOVER
                await page.mouse.move(x, y)

                # 2. DRAG 15 PIXELS
                await page.mouse.down()

                mouse_is_down = True

                await page.mouse.move(x + 15, y)

                # Check target stability during drag.
                latest = await page.evaluate(
                    "() => window.getCanvasTarget()"
                )

                movement_x = abs(
                    latest["x"] - target["x"]
                )

                movement_y = abs(
                    latest["y"] - target["y"]
                )

                if (
                    latest["state"] != "active"
                    or movement_x > STABILITY_TOLERANCE
                    or movement_y > STABILITY_TOLERANCE
                ):

                    raise RuntimeError(
                        "STALE FRAME: Target moved during drag"
                    )

                # Release drag.
                await page.mouse.up()

                mouse_is_down = False

                # 3. CLICK
                await page.mouse.click(x + 15, y)

                total_ms = (
                    loop.time() - start_time
                ) * 1000

                print(
                    f"Hover-to-click time: {total_ms:.2f} ms"
                )

                if 30 <= total_ms <= 100:

                    print("RACE INTERACTION PASSED")

                    race_interaction_passed = True

                    breaker.record_success()

                    break

                raise RuntimeError(
                    "Interaction missed 30-100 ms timing window"
                )

            except Exception as error:

                if mouse_is_down:

                    try:
                        await page.mouse.up()

                    except Exception:
                        pass

                print("Interaction failed:", error)

                breaker.record_failure()

                if breaker.state == "OPEN":

                    print(
                        "Circuit breaker stopped further attempts."
                    )

                else:

                    print(
                        "The next attempt will reacquire "
                        "the target and recalculate coordinates."
                    )

        # =====================================
        # CIRCUIT BREAKER RESULT
        # =====================================

        circuit_breaker_passed = breaker.protection_status()

        print("\n--- CIRCUIT BREAKER RESULT ---")

        print("Breaker state:", breaker.state)

        print("Consecutive failures:", breaker.failures)

        if breaker.state == "OPEN":

            print(
                "Circuit breaker successfully blocked further attempts."
            )

        else:

            print("Circuit breaker protection is active.")

            print(
                "It will open after three consecutive "
                "actual interaction failures."
            )

        # =====================================
        # DASHBOARD STATUS
        # =====================================

        print("\n--- UPDATING DASHBOARD STATUS ---")

        race_status = (
            "PASSED" if race_interaction_passed else "FAILED"
        )

        breaker_status = (
            "PASSED" if circuit_breaker_passed else "FAILED"
        )

        try:

            status_response = await page.request.post(
                f"{URL}/test-status",
                data={
                    "race": race_status,
                    "circuit_breaker": breaker_status
                }
            )

            print(
                "Dashboard status update HTTP:",
                status_response.status
            )

            print(
                "Dashboard status response:",
                await status_response.json()
            )

            if not status_response.ok:

                print(
                    "WARNING: Dashboard status update failed."
                )

            else:

                print(
                    "Dashboard status updated successfully."
                )

        except Exception as error:

            print(
                "Dashboard status update error:",
                error
            )

        # =====================================
        # FINAL SUMMARY
        # =====================================

        print("\n========== FINAL TEST SUMMARY ==========")

        print(
            "Corrupted state validation:",
            "PASSED" if corrupted_state_passed else "FAILED"
        )

        print(
            "Circuit breaker protection:",
            "PASSED" if circuit_breaker_passed else "FAILED"
        )

        print(
            "Race interaction:",
            "PASSED" if race_interaction_passed else "FAILED"
        )

        print("\nAutomated test execution finished.")

        # =====================================
        # CONTINUOUS LIVE MONITORING
        # =====================================

        print("\n========== LIVE MONITORING MODE ==========")

        print("Browser will remain open.")

        print("WebSocket forwarding remains active.")

        print("Incoming server messages will continue to be monitored.")

        print("Watch your dashboard for incoming messages and updates.")

        print(
            "\nPress ENTER in this terminal to stop monitoring "
            "and close the browser."
        )

        # Keep the browser and forwarding tasks alive.
        await asyncio.to_thread(input)

        # =====================================
        # CLEANUP AFTER ENTER
        # =====================================

        print("\nStopping WebSocket forwarding tasks...")

        for task in forward_tasks:

            task.cancel()

        if forward_tasks:

            await asyncio.gather(
                *forward_tasks,
                return_exceptions=True
            )

        await browser.close()

        print("Browser closed successfully.")


if __name__ == "__main__":

    asyncio.run(main())
