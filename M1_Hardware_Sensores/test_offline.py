from machine import Pin
from time import sleep_ms

# Interruptor de conexion en GP17
interruptor = Pin(17, Pin.IN, Pin.PULL_UP)

estado_anterior = None

while True:
    estado = interruptor.value()

    if estado != estado_anterior:

        if estado == 0:
            print("OFFLINE - SIN CONEXION")
        else:
            print("ONLINE - CON CONEXION")

        estado_anterior = estado

    sleep_ms(50)