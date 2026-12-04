from machine import Pin, PWM
from time import sleep

buzzer = PWM(Pin(13))
buzzer.freq(1000)
buzzer.duty_u16(0)

while True:
    print("BUZZER ENCENDIDO")
    buzzer.duty_u16(32768)
    sleep(1)

    print("BUZZER APAGADO")
    buzzer.duty_u16(0)
    sleep(2)