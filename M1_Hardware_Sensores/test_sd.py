from machine import Pin, SPI
from time import sleep_ms

cs = Pin(5, Pin.OUT, value=1)

spi = SPI(
    0,
    baudrate=400000,
    polarity=0,
    phase=0,
    sck=Pin(6),
    mosi=Pin(7),
    miso=Pin(4)
)

# Inicializacion de la tarjeta
sleep_ms(100)
spi.write(b"\xff" * 10)

# Enviar comando CMD0
cs.value(0)
spi.write(b"\x40\x00\x00\x00\x00\x95")

respuesta = 255

for i in range(100):
    respuesta = spi.read(1, 0xff)[0]

    if respuesta != 255:
        break

cs.value(1)
spi.write(b"\xff")

print("Respuesta MicroSD:", hex(respuesta))

if respuesta == 0x01:
    print("MICROSD DETECTADA CORRECTAMENTE")
else:
    print("REVISAR CONEXIONES MICROSD")