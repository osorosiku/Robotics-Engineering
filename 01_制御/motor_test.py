"""Pi 5, BCM. IN1/IN2 driver: LOW/LOW stop, HIGH/LOW run."""
import argparse
import signal
import subprocess
import time
import lgpio as gpio

PAIRS = [(20, 21), (19, 26), (6, 13), (17, 27)]
MUX = "/sys/kernel/debug/pinctrl/1f000d0000.gpio-pinctrl-rp1/pinmux-pins"


def sequence(active, write, delay):
    for index, (number, pair) in enumerate(active):
        print(f"M{number} GPIO {pair}", flush=True)
        write(1 << (2 * index))
        delay(0.3)
        write(0)
        delay(1)


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", help="Drive motors after pin checks")
    parser.add_argument("--check", action="store_true", help="Check pin availability without driving")
    args = parser.parse_args()
    active = list(enumerate(PAIRS, 1))
    if not (args.run or args.check):
        print("Preview only")
        sequence(active, lambda bits: None, lambda seconds: None)
        return
    mux = subprocess.check_output(["sudo", "cat", MUX], text=True).splitlines()
    active = []
    for number, pair in enumerate(PAIRS, 1):
        if all(f"pin {p} (gpio{p}): (MUX UNCLAIMED) (GPIO UNCLAIMED)" in mux for p in pair):
            active.append((number, pair))
        else:
            print(f"Skipping M{number} GPIO {pair}: busy or unknown", flush=True)
    if not active:
        raise SystemExit("No available motors")
    if args.check:
        sequence(active, lambda bits: None, lambda seconds: None)
        return
    pins = [p for _, pair in active for p in pair]
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, interrupt)
    h = gpio.gpiochip_open(4)
    try:
        if gpio.gpio_get_chip_info(h)[3] != "pinctrl-rp1":
            raise SystemExit("Unexpected GPIO controller")
        gpio.group_claim_output(h, pins, [0]*len(pins))
        try:
            sequence(active, lambda bits: gpio.group_write(h, pins[0], bits), time.sleep)
        finally:
            gpio.group_write(h, pins[0], 0)
    finally:
        gpio.gpiochip_close(h)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted")
