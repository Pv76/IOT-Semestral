# ==================================================
# Mining Safety IoT - DS8
# Modulo M1: Hardware y sensores
# Responsable: Tiara Rodriguez
# Archivo: test_general.py
# ==================================================

from machine import Pin, PWM, I2C
from time import sleep_ms
from sensores import Sensores
from lcd import LCD
from config import SENSOR_MS

# Sensores
sensores = Sensores()

# LED RGB
rojo = Pin(10, Pin.OUT, value=0)
verde = Pin(11, Pin.OUT, value=0)
azul = Pin(12, Pin.OUT, value=0)

# Buzzer
buzzer = PWM(Pin(13))
buzzer.freq(1000)
buzzer.duty_u16(0)

# Rele (asumiendo activacion en nivel alto)
rele = Pin(14, Pin.OUT, value=0)

# Boton de emergencia
boton = Pin(16, Pin.IN, Pin.PULL_UP)

# Interruptor offline
offline = Pin(17, Pin.IN, Pin.PULL_UP)

# Pantalla LCD
i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)
lcd = LCD(i2c, 0x27, 4, 20)


def mostrar(fila, texto):
    texto = str(texto)[:20]
    texto = texto + " " * (20 - len(texto))
    lcd.move_to(0, fila)
    lcd.putstr(texto)

# Presentacion inicial
lcd.clear()
mostrar(0, "MINING SAFETY IoT")
mostrar(1, "PRUEBA GENERAL M1")
mostrar(2, "Tiara Rodriguez")
mostrar(3, "INICIANDO...")

sleep_ms(2000)

# Prueba del LED RGB
print("Probando LED RGB")

for led in (rojo, verde, azul):
    led.value(1)
    sleep_ms(1000)
    led.value(0)

# Prueba del buzzer
print("Probando buzzer")
buzzer.duty_u16(32768)
sleep_ms(1000)
buzzer.duty_u16(0)

# Prueba del rele
print("Probando rele")
rele.value(1)
sleep_ms(1000)
rele.value(0)

print("Prueba de actuadores completada")

lcd.clear()

# Lectura continua de sensores
while True:

    datos = sensores.leer()

    temperatura = datos["temperatura"]
    humedad = datos["humedad"]
    gas = datos["gas"]
    luz = datos["luminosidad"]

    estado_boton = boton.value()
    estado_offline = offline.value()

    conexion = "ONLINE" if estado_offline else "OFFLINE"
    emergencia = "LIBRE" if estado_boton else "PULSADO"

    # Mostrar lecturas en LCD
    mostrar(0, "T:{}C H:{}%".format(temperatura, humedad))
    mostrar(1, "GAS:{}".format(gas))
    mostrar(2, "LUZ:{}".format(luz))
    mostrar(3, "{} {}".format(conexion, emergencia))

    # Mostrar lecturas en consola
    print("------------------------")
    print("TEMPERATURA:", temperatura)
    print("HUMEDAD:", humedad)
    print("GAS:", gas)
    print("LUMINOSIDAD:", luz)
    print("BOTON:", emergencia)
    print("CONEXION:", conexion)

    sleep_ms(SENSOR_MS)