from machine import Pin, I2C
from time import sleep_ms
from lcd import LCD

# Boton de emergencia
boton = Pin(16, Pin.IN, Pin.PULL_UP)

# Pantalla LCD
i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)
lcd = LCD(i2c, 0x27, 4, 20)

estado_anterior = None

while True:
    estado = boton.value()

    if estado != estado_anterior:
        lcd.clear()

        lcd.move_to(0, 0)
        lcd.putstr("MINING SAFETY IoT")

        lcd.move_to(0, 1)
        lcd.putstr("PRUEBA DE BOTON")

        lcd.move_to(0, 2)

        if estado == 0:
            print("BOTON DE EMERGENCIA PRESIONADO")
            lcd.putstr("BOTON PRESIONADO")

            lcd.move_to(0, 3)
            lcd.putstr("EMERGENCIA")
        else:
            print("BOTON LIBERADO")
            lcd.putstr("BOTON LIBERADO")

            lcd.move_to(0, 3)
            lcd.putstr("ESTADO NORMAL")

        estado_anterior = estado

    sleep_ms(50)