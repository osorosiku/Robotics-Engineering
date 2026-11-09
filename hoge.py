import cv2
from gpiozero import LED

led_blue = LED(12)
led_yellow = LED(26)

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
center_line = width / 2

qr = cv2.QRCodeDetector()

print("QRコードをカメラに映し、左右に動かしてください。")

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        data, points, _ = qr.detectAndDecode(frame)

        if points is not None and len(points) > 0:
            qr_center_x = sum([pt[0] for pt in points[0]]) / 4

            if qr_center_x < center_line:
                led_blue.on()
                led_yellow.off()
            else:
                led_yellow.on()
                led_blue.off()
        else:
            led_blue.off()
            led_yellow.off()

finally:
    led_blue.off()
    led_yellow.off()
    cap.release()