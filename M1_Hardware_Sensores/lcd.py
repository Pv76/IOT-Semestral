# ==================================================
# Mining Safety IoT - DS8
# Modulo M1: Hardware y sensores
# Responsable: Tiara Rodriguez
# Archivo: lcd.py
# Raspberry Pi Pico W - MicroPython
# Controlador LCD 20x4 mediante I2C
# ==================================================


from time import sleep_ms, sleep_us


class LCD:
    def __init__(self, i2c, addr=0x27, filas=4, columnas=20):
        self.i2c = i2c
        self.addr = addr
        self.filas = filas
        self.columnas = columnas
        self.backlight = 0x08

        sleep_ms(50)

        # Inicializacion en modo de 4 bits
        self._nibble(0x30)
        sleep_ms(5)
        self._nibble(0x30)
        sleep_ms(5)
        self._nibble(0x30)
        self._nibble(0x20)

        self._comando(0x28)
        self._comando(0x0C)
        self._comando(0x06)
        self.clear()

    # Enviar datos al expansor I2C
    def _escribir(self, dato):
        self.i2c.writeto(
            self.addr,
            bytes([dato | self.backlight])
        )

    def _nibble(self, dato):
        self._escribir(dato)
        self._escribir(dato | 0x04)
        sleep_us(1)
        self._escribir(dato & ~0x04)
        sleep_us(50)

    def _enviar(self, dato, modo=0):
        self._nibble((dato & 0xF0) | modo)
        self._nibble(((dato << 4) & 0xF0) | modo)

    def _comando(self, comando):
        self._enviar(comando)
        sleep_ms(2)

    # Limpiar pantalla
    def clear(self):
        self._comando(0x01)

    # Posicionar cursor
    def move_to(self, columna, fila):
        direcciones = [0x00, 0x40, 0x14, 0x54]

        if 0 <= fila < self.filas:
            if 0 <= columna < self.columnas:
                self._comando(
                    0x80 | (direcciones[fila] + columna)
                )

    # Escribir texto
    def putstr(self, texto):
        for caracter in str(texto):
            self._enviar(ord(caracter), 0x01)