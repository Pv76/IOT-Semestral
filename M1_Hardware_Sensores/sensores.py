
# ==================================================
# Mining Safety IoT - DS8
# Modulo M1: Hardware y sensores
# Responsable: Tiara Rodriguez
# Archivo: sensores.py
# Raspberry Pi Pico W - MicroPython
# ==================================================

from machine import Pin, ADC
import dht
from config import SENSOR_MS



class Sensores:

    def __init__(self):
        """
        Inicializa los tres sensores de M1.
        """

        # Intervalo de lectura establecido en la guia
        self.sensor_ms = SENSOR_MS

        # DHT22 - GPIO15
        self.sensor_dht = dht.DHT22(Pin(15))

        # MQ-2 - GPIO26 / ADC0
        self.sensor_gas = ADC(Pin(26))

        # LDR - GPIO27 / ADC1
        self.sensor_ldr = ADC(Pin(27))

    def leer(self):
        """
        Lee los tres sensores y devuelve un diccionario.
        Si un sensor falla, su valor sera None, no 0.
        """

        #  los Valores iniciales de los sensores
        temperatura = None
        humedad = None
        gas = None
        luminosidad = None

        # ------------------------------------------
        # 1. Lectura del DHT22
        # ------------------------------------------
        try:
            self.sensor_dht.measure()

            temperatura = round(
                self.sensor_dht.temperature(), 1
            )

            humedad = round(
                self.sensor_dht.humidity(), 1
            )

        except Exception as error:
            print("Error DHT22:", error)

        # ------------------------------------------
        # 2. Lectura del MQ-2
        # ------------------------------------------
        try:
            valor_adc_gas = self.sensor_gas.read_u16()

            gas = round(
                100 * valor_adc_gas / 65535, 1
            )

        except Exception as error:
            print("Error MQ-2:", error)

        # ------------------------------------------
        # 3. Lectura del LDR
        # ------------------------------------------
        try:
            valor_adc_ldr = self.sensor_ldr.read_u16()

            luminosidad = round(
                100 * (1 - valor_adc_ldr / 65535), 1
            )

        except Exception as error:
            print("Error LDR:", error)

        # ------------------------------------------
        # 4. Devolver las cuatro lecturas
        # ------------------------------------------
        return {
            "temperatura": temperatura,
            "humedad": humedad,
            "gas": gas,
            "luminosidad": luminosidad
        }
