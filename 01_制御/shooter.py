"""玉入れロボット用。左右のホイールだけを短時間回す試作プログラム。"""
import argparse
import signal
import time

# 実際の配線に合わせて、各DRV8871の (IN1, IN2) をBCM番号で記入する。
# 既存の motor_test.py で使用中の番号は避ける。
LEFT = (None, None)
RIGHT = (None, None)
USED_PINS = {20, 21, 19, 26, 6, 13, 17, 27}

# 試運転用の仮値。出力率は実際の回転数とは異なる。
POWER = 20  # %
RUN_SECONDS = 0.5
PWM_HZ = 1000


def check_settings():
    pins = LEFT + RIGHT
    if len(pins) != 4 or any(type(p) is not int or not 2 <= p <= 27 for p in pins):
        raise SystemExit("LEFT と RIGHT に実際のBCM番号を2つずつ設定してください。")
    if len(set(pins)) != 4 or USED_PINS.intersection(pins):
        raise SystemExit("GPIO番号が重複しているか、既存のモーターと競合しています。")
    if not (0 < POWER <= 100 and 0 < RUN_SECONDS <= 3):
        raise SystemExit("試運転は出力0%超～100%、時間0秒超～3秒で設定してください。")


def run_once(start, stop):
    """左右を逆方向に回す。途中で中断しても停止処理を行う。"""
    try:
        print(f"左はIN1、右はIN2を出力。出力率 {POWER}%、時間 {RUN_SECONDS}秒")
        start(LEFT[0])
        start(RIGHT[1])
        time.sleep(RUN_SECONDS)
    finally:
        stop()
        print("出力を停止しました。ホイールは惰性で回ります。")


def run_hardware():
    check_settings()
    import lgpio as gpio  # 模擬実行では不要

    chip = gpio.gpiochip_open(4)  # 班の motor_all.py と同じ設定
    try:
        if gpio.gpio_get_chip_info(chip)[3] != "pinctrl-rp1":
            raise SystemExit("gpiochip4 が想定したPi 5のGPIOではありません。")
        for pin in LEFT + RIGHT:
            gpio.gpio_claim_output(chip, pin, 0)

        def start(pin):
            gpio.tx_pwm(chip, pin, PWM_HZ, POWER)

        def stop():
            for pin in (LEFT[0], RIGHT[1]):
                gpio.tx_pwm(chip, pin, 0, 0)
                gpio.gpio_write(chip, pin, 0)

        run_once(start, stop)
    finally:
        gpio.gpiochip_close(chip)


def interrupt(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="実機で1回だけ回す")
    args = parser.parse_args()
    if args.run:
        signal.signal(signal.SIGTERM, interrupt)
        if hasattr(signal, 'SIGHUP'):
            signal.signal(signal.SIGHUP, interrupt)
        run_hardware()
    else:
        print("模擬実行です。GPIOは操作しません。")
        run_once(lambda pin: None, lambda: None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("中断しました。")
