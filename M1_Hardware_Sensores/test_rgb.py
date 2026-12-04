from machine import Pin
from time import sleep

rojo = Pin(10, Pin.OUT)
verde = Pin(11, Pin.OUT)
azul = Pin(12, Pin.OUT)

while True:
    print("ROJO")
    rojo.value(1)
    verde.value(0)
    azul.value(0)
    sleep(2)

    print("VERDE")
    rojo.value(0)
    verde.value(1)
    azul.value(0)
    sleep(2)

    print("AZUL")
    rojo.value(0)
    verde.value(0)
    azul.value(1)
    sleep(2)

    print("AMARILLO")
    rojo.value(1)
    verde.value(1)
    azul.value(0)
    sleep(2)