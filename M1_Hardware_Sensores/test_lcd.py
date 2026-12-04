from machine import Pin, I2C
from lcd import LCD

i2c = I2C(
    0,
    sda=Pin(0),
    scl=Pin(1),
    freq=100000
)

lcd = LCD(i2c, 0x27, 4, 20)

lcd.clear()

lcd.move_to(0, 0)
lcd.putstr("MINING SAFETY IoT")

lcd.move_to(0, 1)
lcd.putstr("M1 - HARDWARE")

lcd.move_to(0, 2)
lcd.putstr("Tiara Rodriguez")

lcd.move_to(0, 3)
lcd.putstr("LCD FUNCIONANDO")

print("Prueba LCD completada")