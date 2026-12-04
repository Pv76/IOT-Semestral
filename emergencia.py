import asyncio

try:
    from machine import Pin
except ImportError:
    Pin = None

try:
    from time import ticks_ms, ticks_diff
except ImportError:
    import time

    def ticks_ms():
        return int(time.monotonic() * 1000)

    def ticks_diff(a, b):
        return a - b

try:
    import config as _config
except ImportError:
    _config = None


try:
    _ThreadSafeFlag = asyncio.ThreadSafeFlag
except AttributeError:
    class _ThreadSafeFlag:

        def __init__(self):
            self._evento = None
            self._pendiente = False

        def set(self):
            self._pendiente = True
            if self._evento is not None:
                self._evento.set()

        async def wait(self):
            if self._evento is None:
                self._evento = asyncio.Event()
            if self._pendiente:
                self._pendiente = False
                return
            await self._evento.wait()
            self._evento.clear()
            self._pendiente = False


try:
    _sleep_ms = asyncio.sleep_ms
except AttributeError:
    async def _sleep_ms(ms):
        await asyncio.sleep(ms / 1000)


def _cfg(nombre, defecto, config=None):
    cfg = _config if config is None else config
    if cfg is None:
        return defecto
    if isinstance(cfg, dict):
        return cfg.get(nombre, defecto)
    return getattr(cfg, nombre, defecto)


def _entero(valor, defecto):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def _booleano(valor, defecto=True):
    if valor is None:
        return defecto
    if isinstance(valor, str):
        return valor.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(valor)


class Emergencia:

    def __init__(self, pin=None, config=None, antirrebote_ms=None, flag=None):
        self._config = config
        self._antirrebote_ms = _entero(
            antirrebote_ms
            if antirrebote_ms is not None
            else _cfg("ANTIRREBOTE_MS", 250, config),
            250,
        )
        if self._antirrebote_ms < 0:
            self._antirrebote_ms = 0

        self._disparo_arranque = _booleano(
            _cfg("BOTON_EMERGENCIA_AL_ARRANQUE", True, config), True
        )

        self._flag = flag if flag is not None else _ThreadSafeFlag()
        self._ultimo = None
        self._habilitado = True
        self._pendiente_liberacion = False
        self._pin = pin
        self._handler = self._isr

        if self._pin is None and Pin is not None:
            numero = _entero(_cfg("PIN_BOTON", 16, config), 16)
            self._pin = Pin(numero, Pin.IN, Pin.PULL_UP)

        if self._pin is not None:
            trigger = getattr(Pin, "IRQ_FALLING", 2)
            self._pin.irq(trigger=trigger, handler=self._handler)

            # Un botón ya pulsado al energizar no generará flanco descendente,
            # así que se encola el evento. Es una decisión de seguridad
            # (fail-safe), pero se puede desactivar si el hardware es ruidoso
            # y provoca disparos fantasma al arrancar.
            if self._disparo_arranque:
                try:
                    if self._pin.value() == 0:
                        self._flag.set()
                except Exception:
                    pass

    def _isr(self, pin):
        # El parámetro `pin` lo exige la firma de IRQ de MicroPython, aunque
        # aquí no se use: la ISR solo despierta a asyncio con set() y nada más.
        self._flag.set()

    async def esperar(self):
        while True:
            if not self._habilitado:
                return False

            # Una pulsación = una activación: tras aceptar una, hay que soltar
            # el botón antes de aceptar otra. La liberación es flanco de
            # subida y no dispara la IRQ, así que se sondea aquí (con sleep_ms,
            # nunca en la ISR). Al sondear antes de esperar la bandera, el
            # flanco de una pulsación nueva queda encolado y no se pierde.
            if self._pendiente_liberacion:
                while self.presionado():
                    if not self._habilitado:
                        return False
                    await _sleep_ms(20)
                self._pendiente_liberacion = False

            await self._flag.wait()

            # Si la bandera llegó de una desactivación, sale en lugar de
            # quedarse esperando para siempre.
            if not self._habilitado:
                return False

            ahora = ticks_ms()
            if (self._ultimo is not None
                    and ticks_diff(ahora, self._ultimo) < self._antirrebote_ms):
                continue

            await _sleep_ms(self._antirrebote_ms)

            if self._pin is not None and self._pin.value() == 0:
                self._ultimo = ticks_ms()
                self._pendiente_liberacion = True
                return True

    def presionado(self):
        return self._pin is not None and self._pin.value() == 0

    def desactivar(self):
        self._habilitado = False
        if self._pin is not None:
            try:
                self._pin.irq(handler=None)
            except Exception:
                pass
        # Despierta a la corrutina que esté esperando para que detecte la
        # desactivación y salga con False.
        self._flag.set()


# Alias retrocompatible: el código existente que importa BotonEmergencia
# sigue funcionando, y `Emergencia().esperar()` cumple la interfaz pública.
BotonEmergencia = Emergencia

boton = Emergencia()
