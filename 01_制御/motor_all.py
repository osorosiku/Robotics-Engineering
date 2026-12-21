"""Pi 5 IN1/IN2 motor test. Both inputs low = stop."""
import argparse
from pathlib import Path
import signal
import subprocess
import time
import lgpio as gpio
from motor_test import PAIRS, MUX, interrupt

CONFIG = Path(__file__).resolve().with_name("motor_directions.txt")
MOTORS = (1, 2, 3, 4)


def mask(numbers, flipped, reverse=False):
    return sum(1 << (2*(n-1) + ((n in flipped) ^ reverse)) for n in numbers)


def save(flipped):
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(" ".join(map(str, sorted(flipped))) + "\n")
    tmp.replace(CONFIG)


def calibrate(pulse, flipped):
    for n in MOTORS:
        while True:
            if input(f"M{n} を0.3秒回すには Enter、終了は q > ").strip():
                return
            pulse(mask([n], flipped))
            answer = input("前進方向なら y、逆なら n、再試行は r、終了は q > ").strip().lower()
            if answer == "y":
                save(flipped)
                break
            if answer == "n":
                flipped.symmetric_difference_update({n})
                print("向きを反転しました。再確認して y で保存します。")
            elif answer != "r":
                return
    print("4台の設定を保存しました。")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    for name in ("check", "calibrate", "forward", "reverse"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--continuous", action="store_true", help="Run until Ctrl+C")
    args = parser.parse_args()
    if args.continuous and not (args.forward or args.reverse):
        parser.error("--continuous requires --forward or --reverse")
    flipped = set(map(int, CONFIG.read_text().split())) if CONFIG.exists() else set()
    if flipped.difference(MOTORS):
        raise SystemExit("Invalid motor_directions.txt")
    print("反転設定:", sorted(flipped))
    if not any(vars(args).values()):
        parser.print_help()
        return
    pins = [p for pair in PAIRS for p in pair]
    mux = subprocess.check_output(["sudo", "cat", MUX], text=True).splitlines()
    for p in pins:
        if f"pin {p} (gpio{p}): (MUX UNCLAIMED) (GPIO UNCLAIMED)" not in mux:
            raise SystemExit(f"GPIO{p} busy or unknown")
    print("GPIO OK", PAIRS, flush=True)
    if args.check:
        return
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, interrupt)
    h = gpio.gpiochip_open(4)
    try:
        if gpio.gpio_get_chip_info(h)[3] != "pinctrl-rp1":
            raise SystemExit("Unexpected GPIO controller")
        gpio.group_claim_output(h, pins, [0]*8)

        def pulse(bits):
            try:
                gpio.group_write(h, pins[0], bits)
                if args.continuous:
                    print("連続運転中。Ctrl+C で停止", flush=True)
                    while True:
                        signal.pause()
                else:
                    time.sleep(0.3)
            finally:
                gpio.group_write(h, pins[0], 0)

        if args.calibrate:
            calibrate(pulse, flipped)
        else:
            pulse(mask(MOTORS, flipped, args.reverse))
    finally:
        gpio.gpiochip_close(h)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("停止")
