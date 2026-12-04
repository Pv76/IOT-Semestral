from machine import Pin
from time import sleep

rele = Pin(14, Pin.OUT)

while True:
    print("RELE - GPIO EN 1")
    rele.value(1)
    sleep(3)

    print("RELE - GPIO EN 0")
    rele.value(0)
    sleep(3)