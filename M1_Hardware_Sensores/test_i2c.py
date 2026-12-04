from machine import Pin, I2C

i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)

dispositivos = i2c.scan()

if dispositivos:
    print("Dispositivos I2C encontrados:")

    for direccion in dispositivos:
        print("Direccion:", hex(direccion))
else:
    print("No se encontraron dispositivos I2C")