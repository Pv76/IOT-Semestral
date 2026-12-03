import asyncio
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from seguridad import Seguridad, NORMAL, PRECAUCION, CRITICO, NOMBRES_RIESGO
from actuadores import Actuadores
from display import Pantalla, formatear_filas
from emergencia import BotonEmergencia


CFG = {
    "UMBRAL_GAS_PRECAUCION": 40,
    "UMBRAL_GAS_CRITICO": 70,
    "UMBRAL_TEMP_PRECAUCION": 35,
    "UMBRAL_TEMP_CRITICA": 45,
    "UMBRAL_HUMEDAD_PRECAUCION": 85,
    "UMBRAL_LUZ_PRECAUCION": 25,
}


def lecturas(temperatura=28.5, humedad=65.0, gas=20.0, luminosidad=40.0):
    return {
        "temperatura": temperatura,
        "humedad": humedad,
        "gas": gas,
        "luminosidad": luminosidad,
    }


def estado(nivel=0, ventilacion=0, alarma=0, emergencia=0):
    return {
        "nivel_riesgo": nivel,
        "nombre_riesgo": NOMBRES_RIESGO[nivel],
        "ventilacion": ventilacion,
        "alarma": alarma,
        "emergencia": emergencia,
    }


class PinFalso:
    def __init__(self, valor=0):
        self._valor = valor
        self.escrituras = []
        self.irq_handler = None
        self.irq_trigger = None

    def value(self, valor=None):
        if valor is None:
            return self._valor
        self._valor = valor
        self.escrituras.append(valor)

    def irq(self, trigger=None, handler=None):
        self.irq_trigger = trigger
        self.irq_handler = handler


class PWMFalso:
    def __init__(self):
        self.frecuencia = None
        self.duty = None
        self.llamadas = []

    def freq(self, valor=None):
        if valor is None:
            return self.frecuencia
        self.frecuencia = valor

    def duty_u16(self, valor=None):
        if valor is None:
            return self.duty
        self.duty = valor
        self.llamadas.append(valor)


class LCDFalso:
    def __init__(self):
        self.filas = {}
        self.escrituras = []
        self.limpiado = 0
        self._cursor = (0, 0)

    def clear(self):
        self.filas.clear()
        self.limpiado += 1

    def move_to(self, columna, fila):
        self._cursor = (columna, fila)

    def putstr(self, texto):
        columna, fila = self._cursor
        self.filas[fila] = texto
        self.escrituras.append((fila, texto))


class LCDFalla(LCDFalso):
    def putstr(self, texto):
        raise OSError("fallo I2C simulado")


class FlagFalso:
    def __init__(self):
        self.evento = asyncio.Event()
        self.sets = 0

    def set(self):
        self.sets += 1
        self.evento.set()

    async def wait(self):
        await self.evento.wait()
        self.evento.clear()


class TestSeguridad(unittest.TestCase):
    def crear(self):
        return Seguridad(config=CFG)

    def test_normal(self):
        self.assertEqual(
            self.crear().evaluar(lecturas()),
            estado(0, 0, 0, 0),
        )

    def test_limites_normales(self):
        datos = lecturas(temperatura=34.9, humedad=84.9, gas=39.9, luminosidad=25.0)
        self.assertEqual(self.crear().evaluar(datos)["nivel_riesgo"], NORMAL)

    def test_limites_precaucion(self):
        casos = (
            ("gas", 40.0),
            ("temperatura", 35.0),
            ("humedad", 85.0),
            ("luminosidad", 24.9),
        )
        for clave, valor in casos:
            with self.subTest(clave=clave):
                datos = lecturas()
                datos[clave] = valor
                resultado = self.crear().evaluar(datos)
                self.assertEqual(resultado["nivel_riesgo"], PRECAUCION)
                self.assertEqual(resultado["ventilacion"], 1)
                self.assertEqual(resultado["alarma"], 0)

    def test_limites_criticos(self):
        casos = (
            ("gas", 70.0),
            ("temperatura", 45.0),
        )
        for clave, valor in casos:
            with self.subTest(clave=clave):
                datos = lecturas()
                datos[clave] = valor
                resultado = self.crear().evaluar(datos)
                self.assertEqual(resultado["nivel_riesgo"], CRITICO)
                self.assertEqual(resultado["ventilacion"], 1)
                self.assertEqual(resultado["alarma"], 1)

    def test_none_en_cualquier_sensor(self):
        for clave in ("temperatura", "humedad", "gas", "luminosidad"):
            with self.subTest(clave=clave):
                datos = lecturas()
                datos[clave] = None
                resultado = self.crear().evaluar(datos)
                self.assertEqual(resultado["nivel_riesgo"], CRITICO)
                self.assertEqual(resultado["ventilacion"], 1)
                self.assertEqual(resultado["alarma"], 1)

    def test_valores_no_numericos_nan_e_infinitos(self):
        for valor in ("x", float("nan"), float("inf"), float("-inf")):
            with self.subTest(valor=repr(valor)):
                datos = lecturas()
                datos["gas"] = valor
                self.assertEqual(
                    self.crear().evaluar(datos)["nivel_riesgo"], CRITICO
                )

    def test_evaluar_sin_diccionario(self):
        self.assertEqual(self.crear().evaluar(None)["nivel_riesgo"], CRITICO)
        self.assertEqual(self.crear().evaluar({})["nivel_riesgo"], CRITICO)

    def test_emergencia_enclavada(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        seguridad.activar_emergencia()
        resultado = seguridad.evaluar(lecturas())
        self.assertEqual(resultado["nivel_riesgo"], CRITICO)
        self.assertEqual(resultado["alarma"], 1)
        self.assertEqual(resultado["emergencia"], 1)


        self.assertEqual(seguridad.evaluar(lecturas())["emergencia"], 1)

    def test_formula_ventilacion(self):
        seguridad = self.crear()
        self.assertEqual(seguridad.evaluar(lecturas())["ventilacion"], 0)

        self.assertEqual(seguridad.comando("VENTILACION_ON"), (True, "ok"))
        self.assertEqual(seguridad.evaluar(lecturas())["ventilacion"], 1)

        self.assertEqual(seguridad.comando("AUTO"), (True, "ok"))
        self.assertEqual(seguridad.comando("VENTILACION_OFF"), (True, "ok"))
        self.assertEqual(seguridad.evaluar(lecturas())["ventilacion"], 0)


        self.assertEqual(
            seguridad.evaluar(lecturas(gas=50.0))["ventilacion"], 1
        )

    def test_comando_devuelve_tupla(self):
        seguridad = self.crear()
        self.assertEqual(seguridad.comando("AUTO"), (True, "ok"))
        self.assertEqual(
            seguridad.comando("APAGAR_TODO"), (False, "comando_desconocido")
        )

    def test_riesgo_cancela_manual_off(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        self.assertEqual(seguridad.comando("VENTILACION_OFF"), (True, "ok"))
        self.assertEqual(seguridad.modo, "MANUAL_OFF")

        # Aparece riesgo: se cancela el manual OFF y vuelve AUTO.
        self.assertEqual(
            seguridad.evaluar(lecturas(gas=50.0))["ventilacion"], 1
        )
        self.assertEqual(seguridad.modo, "AUTO")

        # El riesgo desaparece: AUTO apaga la ventilación.
        self.assertEqual(seguridad.evaluar(lecturas())["ventilacion"], 0)

    def test_off_sin_evaluacion_previa(self):
        seguridad = self.crear()
        self.assertEqual(
            seguridad.comando("VENTILACION_OFF"),
            (False, "sin_evaluacion_previa"),
        )
        self.assertEqual(seguridad.ultimo_motivo, "sin_evaluacion_previa")

    def test_off_rechazado_con_riesgo(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas(gas=50.0))
        self.assertEqual(
            seguridad.comando("VENTILACION_OFF"),
            (False, "riesgo_ambiental"),
        )
        self.assertEqual(seguridad.modo, "AUTO")
        self.assertEqual(seguridad.ultimo_motivo, "riesgo_ambiental")

    def test_off_aceptado_sin_riesgo(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        self.assertEqual(seguridad.comando("VENTILACION_OFF"), (True, "ok"))
        self.assertEqual(seguridad.modo, "MANUAL_OFF")

    def test_comando_desconocido(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        self.assertEqual(
            seguridad.comando("APAGAR_TODO"), (False, "comando_desconocido")
        )
        self.assertEqual(seguridad.ultimo_motivo, "comando_desconocido")

    def test_comando_case_insensitive_y_bytes(self):
        seguridad = self.crear()
        self.assertEqual(seguridad.comando("  ventilacion_on "), (True, "ok"))
        self.assertEqual(seguridad.modo, "MANUAL_ON")
        self.assertEqual(seguridad.comando(b"auto"), (True, "ok"))
        self.assertEqual(seguridad.modo, "AUTO")

    def test_reset_valido(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        seguridad.activar_emergencia()
        self.assertEqual(seguridad.comando("RESET_EMERGENCIA"), (True, "ok"))

        resultado = seguridad.evaluar(lecturas())
        self.assertEqual(resultado["nivel_riesgo"], NORMAL)
        self.assertEqual(resultado["emergencia"], 0)

    def test_reset_sin_emergencia(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        self.assertEqual(
            seguridad.comando("RESET_EMERGENCIA"), (False, "sin_emergencia")
        )
        self.assertEqual(seguridad.ultimo_motivo, "sin_emergencia")

    def test_reset_con_lecturas_invalidas(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas(temperatura=None))
        seguridad.activar_emergencia()
        self.assertEqual(
            seguridad.comando("RESET_EMERGENCIA"), (False, "lecturas_invalidas")
        )
        self.assertEqual(seguridad.ultimo_motivo, "lecturas_invalidas")

    def test_reset_con_riesgo_critico(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas(gas=80.0))
        seguridad.activar_emergencia()
        self.assertEqual(
            seguridad.comando("RESET_EMERGENCIA"), (False, "riesgo_critico")
        )
        self.assertEqual(seguridad.ultimo_motivo, "riesgo_critico")

    def test_reset_conserva_modo(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        seguridad.comando("VENTILACION_ON")
        seguridad.activar_emergencia()
        self.assertEqual(seguridad.comando("RESET_EMERGENCIA"), (True, "ok"))
        self.assertEqual(seguridad.modo, "MANUAL_ON")

    def test_reset_refresca_estado(self):
        seguridad = self.crear()
        seguridad.evaluar(lecturas())
        seguridad.activar_emergencia()
        self.assertEqual(seguridad.comando("RESET_EMERGENCIA"), (True, "ok"))
        self.assertEqual(seguridad.ultimo_estado["nivel_riesgo"], NORMAL)


class TestActuadores(unittest.TestCase):
    def crear(self, extra=None):
        config = {
            "RELE_ACTIVO_ALTO": True,
            "BUZZER_FRECUENCIA": 2000,
            "BUZZER_DUTY": 32768,
            "LED_CATODO_COMUN": True,
        }
        if extra:
            config.update(extra)

        rojo = PinFalso()
        verde = PinFalso()
        azul = PinFalso()
        rele = PinFalso()
        pwm = PWMFalso()
        actuador = Actuadores(
            pin_led_r=rojo,
            pin_led_g=verde,
            pin_led_b=azul,
            pin_buzzer=pwm,
            pin_rele=rele,
            config=config,
        )
        return actuador, rojo, verde, azul, pwm, rele

    def test_normal_verde(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        actuador.aplicar(estado(0, 0, 0, 0))
        self.assertEqual((rojo.value(), verde.value(), azul.value()), (0, 1, 0))
        self.assertEqual(pwm.duty, 0)
        self.assertEqual(rele.value(), 0)

    def test_precaucion_amarillo(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        actuador.aplicar(estado(1, 1, 0, 0))
        self.assertEqual((rojo.value(), verde.value(), azul.value()), (1, 1, 0))
        self.assertEqual(pwm.duty, 0)
        self.assertEqual(rele.value(), 1)

    def test_critico_rojo_y_buzzer(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        actuador.aplicar(estado(2, 1, 1, 0))
        self.assertEqual((rojo.value(), verde.value(), azul.value()), (1, 0, 0))
        self.assertEqual(pwm.duty, 32768)
        self.assertEqual(rele.value(), 1)

    def test_fail_safe_estado_invalido(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        actuador.aplicar(None)
        self.assertEqual((rojo.value(), verde.value(), azul.value()), (1, 0, 0))
        self.assertEqual(pwm.duty, 32768)
        self.assertEqual(rele.value(), 1)

    def test_idempotencia(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        critico = estado(2, 1, 1, 0)
        actuador.aplicar(critico)
        escrituras_rojo = len(rojo.escrituras)
        escrituras_verde = len(verde.escrituras)
        escrituras_azul = len(azul.escrituras)
        escrituras_rele = len(rele.escrituras)
        llamadas_pwm = len(pwm.llamadas)

        actuador.aplicar(critico)

        self.assertEqual(len(rojo.escrituras), escrituras_rojo)
        self.assertEqual(len(verde.escrituras), escrituras_verde)
        self.assertEqual(len(azul.escrituras), escrituras_azul)
        self.assertEqual(len(rele.escrituras), escrituras_rele)
        self.assertEqual(len(pwm.llamadas), llamadas_pwm)

    def test_rele_activo_bajo(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear(
            {"RELE_ACTIVO_ALTO": False}
        )
        actuador.aplicar(estado(0, 1, 0, 0))
        self.assertEqual(rele.value(), 0)
        actuador.aplicar(estado(0, 0, 0, 0))
        self.assertEqual(rele.value(), 1)

    def test_defensa_ventilacion_con_riesgo(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()

        actuador.aplicar(estado(1, 0, 0, 0))
        self.assertEqual(rele.value(), 1)

    def test_apagar(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        actuador.aplicar(estado(2, 1, 1, 0))
        actuador.apagar()
        self.assertEqual((rojo.value(), verde.value(), azul.value()), (0, 0, 0))
        self.assertEqual(pwm.duty, 0)
        self.assertEqual(rele.value(), 0)

    def test_frecuencia_buzzer(self):
        actuador, rojo, verde, azul, pwm, rele = self.crear()
        self.assertEqual(pwm.frecuencia, 2000)


class TestDisplay(unittest.TestCase):
    def crear(self, columnas=20):
        lcd = LCDFalso()
        pantalla = Pantalla(
            driver=lcd,
            config={"LCD_COLUMNAS": columnas, "LCD_FILAS": 4},
        )
        return pantalla, lcd

    def test_formato_normal(self):
        filas = formatear_filas(lecturas(), estado(0, 0, 0, 0), 20)
        self.assertEqual(filas[0], "T:28.5C H:65.0%".ljust(20))
        self.assertEqual(filas[1], "G:20.0 L:40.0".ljust(20))
        self.assertEqual(filas[2], "R:NORMAL E:0".ljust(20))
        self.assertEqual(filas[3], "Vent:OFF Alarma:OFF".ljust(20))

    def test_formato_precaucion(self):
        filas = formatear_filas(lecturas(), estado(1, 1, 0, 0), 20)
        self.assertEqual(filas[2], "R:PRECAUCION E:0".ljust(20))
        self.assertEqual(filas[3], "Vent:ON Alarma:OFF".ljust(20))

    def test_formato_none(self):
        datos = lecturas(None, None, None, None)
        filas = formatear_filas(datos, estado(2, 1, 1, 1), 20)
        self.assertEqual(filas[0], "T:--C H:--%".ljust(20))
        self.assertEqual(filas[1], "G:-- L:--".ljust(20))
        self.assertEqual(filas[2], "R:CRITICO E:1".ljust(20))
        self.assertEqual(filas[3], "Vent:ON Alarma:ON".ljust(20))

    def test_cache_solo_reescribe_lo_cambiado(self):
        pantalla, lcd = self.crear()
        normal = estado(0, 0, 0, 0)
        self.assertEqual(pantalla.actualizar(lecturas(), normal), 4)
        self.assertEqual(len(lcd.escrituras), 4)

        self.assertEqual(pantalla.actualizar(lecturas(), normal), 0)
        self.assertEqual(len(lcd.escrituras), 4)

        datos = lecturas(temperatura=30.0)
        self.assertEqual(pantalla.actualizar(datos, normal), 1)
        self.assertEqual(lcd.escrituras[-1][0], 0)

    def test_cambio_de_riesgo(self):
        pantalla, lcd = self.crear()
        pantalla.actualizar(lecturas(), estado(0, 0, 0, 0))
        lcd.escrituras.clear()

        pantalla.actualizar(lecturas(), estado(2, 1, 1, 0))
        self.assertEqual([fila for fila, _ in lcd.escrituras], [2, 3])

    def test_truncado_a_columnas(self):
        filas = formatear_filas(lecturas(), estado(0, 0, 0, 0), 10)
        for fila in filas:
            self.assertEqual(len(fila), 10)

    def test_fallo_i2c_no_lanza(self):
        pantalla = Pantalla(
            driver=LCDFalla(),
            config={"LCD_COLUMNAS": 20, "LCD_FILAS": 4},
        )
        self.assertEqual(pantalla.actualizar(lecturas(), estado(0, 0, 0, 0)), 0)
        self.assertEqual(pantalla._filas, [None, None, None, None])

    def test_limpiar(self):
        pantalla, lcd = self.crear()
        pantalla.actualizar(lecturas(), estado(0, 0, 0, 0))
        pantalla.limpiar()
        self.assertEqual(lcd.limpiado, 1)
        self.assertEqual(pantalla._filas, [None, None, None, None])

    def test_reiniciar_con_driver_inyectado(self):
        pantalla, lcd = self.crear()
        self.assertTrue(pantalla.reiniciar())
        self.assertIs(pantalla._driver, lcd)

    def test_sin_driver_no_lanza(self):
        pantalla = Pantalla(
            driver=None,
            config={"LCD_COLUMNAS": 20, "LCD_FILAS": 4},
        )
        self.assertFalse(pantalla.disponible)
        self.assertEqual(pantalla.actualizar(lecturas(), estado(0, 0, 0, 0)), 0)


class TestEmergencia(unittest.IsolatedAsyncioTestCase):
    def crear(self, valor=1, antirrebote=10):
        pin = PinFalso(valor)
        flag = FlagFalso()
        boton = BotonEmergencia(
            pin=pin,
            flag=flag,
            antirrebote_ms=antirrebote,
        )
        return boton, pin, flag

    def test_isr_solo_setea_flag(self):
        boton, pin, flag = self.crear(1)
        self.assertIsNotNone(pin.irq_handler)
        pin.irq_handler(pin)
        self.assertEqual(flag.sets, 1)
        self.assertEqual(pin.escrituras, [])

    def test_boton_presionado_al_arrancar(self):
        boton, pin, flag = self.crear(0)
        self.assertEqual(flag.sets, 1)
        self.assertTrue(boton.presionado())

    async def test_pulsacion_valida(self):
        boton, pin, flag = self.crear(1, antirrebote=10)
        pin.value(0)
        tarea = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        flag.set()
        resultado = await asyncio.wait_for(tarea, timeout=0.3)
        self.assertTrue(resultado)

    async def test_rebote_no_valida(self):
        boton, pin, flag = self.crear(1, antirrebote=20)
        pin.value(0)
        tarea = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        flag.set()

        await asyncio.sleep(0.005)
        pin.value(1)
        await asyncio.sleep(0.03)
        self.assertFalse(tarea.done())

        pin.value(0)
        flag.set()
        resultado = await asyncio.wait_for(tarea, timeout=0.3)
        self.assertTrue(resultado)

    async def test_ignora_repeticion_inmediata(self):
        boton, pin, flag = self.crear(1, antirrebote=50)
        pin.value(0)

        tarea = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        flag.set()
        self.assertTrue(await asyncio.wait_for(tarea, timeout=0.3))

        # Botón aún pulsado: una pulsación no puede activarse dos veces.
        tarea2 = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        flag.set()
        await asyncio.sleep(0.01)
        self.assertFalse(tarea2.done())

        # Se libera y se vuelve a pulsar dentro de la ventana: se ignora.
        pin.value(1)
        await asyncio.sleep(0.03)
        pin.value(0)
        flag.set()
        await asyncio.sleep(0.01)
        self.assertFalse(tarea2.done())

        # Pasada la ventana, la siguiente pulsación sí se acepta.
        await asyncio.sleep(0.06)
        flag.set()
        self.assertTrue(await asyncio.wait_for(tarea2, timeout=0.3))

    async def test_requiere_liberar_para_reactivar(self):
        boton, pin, flag = self.crear(1, antirrebote=10)
        pin.value(0)

        tarea = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        flag.set()
        self.assertTrue(await asyncio.wait_for(tarea, timeout=0.3))

        # Mantiene pulsado y generan más flancos: no debe reactivar.
        tarea2 = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.005)
        flag.set()
        flag.set()
        await asyncio.sleep(0.04)
        self.assertFalse(tarea2.done())

        # Suelta y vuelve a pulsar pasada la ventana: sí reactiva.
        pin.value(1)
        await asyncio.sleep(0.03)
        pin.value(0)
        flag.set()
        self.assertTrue(await asyncio.wait_for(tarea2, timeout=0.3))

    def test_presionado(self):
        boton, pin, flag = self.crear(1)
        self.assertFalse(boton.presionado())
        pin.value(0)
        self.assertTrue(boton.presionado())

    def test_desactivar(self):
        boton, pin, flag = self.crear(1)
        boton.desactivar()
        self.assertIsNone(pin.irq_handler)

    async def test_desactivar_despierta_esperar(self):
        boton, pin, flag = self.crear(1, antirrebote=10)
        tarea = asyncio.create_task(boton.esperar())
        await asyncio.sleep(0.001)
        self.assertFalse(tarea.done())

        boton.desactivar()
        resultado = await asyncio.wait_for(tarea, timeout=0.3)
        self.assertFalse(resultado)

    async def test_esperar_ya_desactivado_sale_inmediato(self):
        boton, pin, flag = self.crear(1, antirrebote=10)
        boton.desactivar()
        resultado = await asyncio.wait_for(boton.esperar(), timeout=0.3)
        self.assertFalse(resultado)

    def test_disparo_arranque_configurable(self):
        pin = PinFalso(0)
        flag = FlagFalso()
        BotonEmergencia(
            pin=pin,
            flag=flag,
            config={"BOTON_EMERGENCIA_AL_ARRANQUE": False},
        )
        # Botón pulsado al arranque pero con la función deshabilitada:
        # no se encola ningún evento.
        self.assertEqual(flag.sets, 0)

    def test_disparo_arranque_por_defecto_activo(self):
        pin = PinFalso(0)
        flag = FlagFalso()
        BotonEmergencia(pin=pin, flag=flag)
        self.assertEqual(flag.sets, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
