"""Demo simulator script for sending GREEN / AMBER / BLUE / RED readings via HTTP."""

import argparse
import time

import httpx

SCENARIOS = {
    "green": {
        "temp_c": 36.6,
        "hr_bpm": 72,
        "resp_rpm": 15,
        "bioz_ohm": 490.0,
        "activity_level": "rest",
        "steps_per_min": 0,
        "fall_detected": False,
        "battery_pct": 92,
    },
    "amber": {
        "temp_c": 37.8,
        "hr_bpm": 110,
        "resp_rpm": 22,
        "bioz_ohm": 540.0,
        "activity_level": "rest",
        "steps_per_min": 0,
        "fall_detected": False,
        "battery_pct": 85,
    },
    "blue": {
        "temp_c": 37.5,
        "hr_bpm": 102,
        "resp_rpm": 20,
        "bioz_ohm": 655.0,
        "activity_level": "light",
        "steps_per_min": 35,
        "fall_detected": False,
        "battery_pct": 78,
    },
    "red": {
        "temp_c": 38.2,
        "hr_bpm": 148,
        "resp_rpm": 30,
        "bioz_ohm": 580.0,
        "activity_level": "rest",
        "steps_per_min": 0,
        "fall_detected": True,
        "battery_pct": 70,
        "parent_reachable": True,
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate wearable readings to FastAPI backend.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Backend base URL")
    parser.add_argument("--user-id", type=int, required=True, help="Target user_id")
    parser.add_argument(
        "--scenario",
        choices=[*SCENARIOS.keys(), "sequence"],
        default="sequence",
        help="Scenario to transmit",
    )
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between sequence readings")
    args = parser.parse_args()

    sequence = ["green", "amber", "blue", "red"] if args.scenario == "sequence" else [args.scenario]
    endpoint = f"{args.base_url.rstrip('/')}/api/v1/telemetry/readings"

    with httpx.Client(timeout=10.0) as client:
        for index, name in enumerate(sequence):
            payload = {"user_id": args.user_id, **SCENARIOS[name]}
            response = client.post(endpoint, json=payload)
            response.raise_for_status()
            print(f"[{name.upper()}] -> {response.json()}")
            if index < len(sequence) - 1:
                time.sleep(args.delay)


if __name__ == "__main__":
    main()
