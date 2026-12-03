import asyncio

from seguridad import seguridad
from actuadores import actuadores
from display import pantalla
from emergencia import boton


try:
    _sleep_ms = asyncio.sleep_ms
except AttributeError:
    async def _sleep_ms(ms):
        await asyncio.sleep(ms / 1000)


def lecturas(temperatura=28.5, humedad=65.0, gas=20.0, luminosidad=40.0):
    return {
        "temperatura": temperatura,
        "humedad": humedad,
        "gas": gas,
        "luminosidad": luminosidad,
    }


ESCENARIOS = (
    ("NORMAL", lecturas(), 3000),
    ("PRECAUCION POR GAS", lecturas(gas=45.0), 3000),
    ("CRITICO POR GAS", lecturas(gas=75.0), 3000),
    ("SENSOR INVALIDO", lecturas(temperatura=None), 3000),
    ("NORMAL", lecturas(), 3000),
)


def imprimir(nombre, datos, estado):
    print("---", nombre)
    print("lecturas:", datos)
    print("estado:  ", estado)


async def main():


    async def tarea_boton():
        while True:
            if await boton.esperar():    # False = botón desactivado
                print("BOTON: emergencia activada")
                seguridad.activar_emergencia()

    async def tarea_sensores():
        for nombre, datos, espera in ESCENARIOS:
            estado = seguridad.evaluar(datos)
            actuadores.aplicar(estado)
            pantalla.actualizar(datos, estado)
            imprimir(nombre, datos, estado)
            await _sleep_ms(espera)


        while True:
            datos = lecturas()
            estado = seguridad.evaluar(datos)
            actuadores.aplicar(estado)
            pantalla.actualizar(datos, estado)
            imprimir("NORMAL (continuo)", datos, estado)
            await _sleep_ms(2000)

    async def tarea_comandos():
        await _sleep_ms(4000)
        print("CMD VENTILACION_OFF con precaucion:",
              seguridad.comando("VENTILACION_OFF"),
              seguridad.ultimo_motivo)

        await _sleep_ms(6000)
        print("CMD VENTILACION_OFF con sensor invalido:",
              seguridad.comando("VENTILACION_OFF"),
              seguridad.ultimo_motivo)

        await _sleep_ms(4000)
        print("CMD VENTILACION_OFF con lectura normal:",
              seguridad.comando("VENTILACION_OFF"),
              seguridad.ultimo_motivo)

        await _sleep_ms(2000)
        print("CMD AUTO:", seguridad.comando("AUTO"), seguridad.ultimo_motivo)

    async def tarea_demo_emergencia():
        await _sleep_ms(16000)
        print("SIMULACION: emergencia activada")
        seguridad.activar_emergencia()

        await _sleep_ms(6000)
        print("SIMULACION: RESET_EMERGENCIA",
              seguridad.comando("RESET_EMERGENCIA"),
              seguridad.ultimo_motivo)

    print("M2 - Mining Safety IoT")
    print("Demostracion autonoma sin Internet")
    print("Pulsa GP16 para probar el boton real")

    await asyncio.gather(
        tarea_boton(),
        tarea_sensores(),
        tarea_comandos(),
        tarea_demo_emergencia(),
    )


if __name__ == "__main__":
    asyncio.run(main())
