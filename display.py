try:
    from machine import I2C, Pin
except ImportError:
    I2C = None
    Pin = None

try:
    import config as _config
except ImportError:
    _config = None

_INF = float("inf")
_FILAS_PANTALLA = 4

_ETIQUETAS_RIESGO = ("NORMAL", "PRECAUCION", "CRITICO")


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
    except (TypeError, ValueError, OverflowError):
        return defecto


def _entero_positivo(valor, defecto):
    numero = _entero(valor, defecto)
    return numero if numero > 0 else defecto


def _numero(valor):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    # Rechaza NaN (toda comparación es falsa) e infinitos.
    if not (-_INF < numero < _INF):
        return None
    return numero


def _formatear_numero(valor):
    numero = _numero(valor)
    if numero is None:
        return "--"
    return "%.1f" % numero


def _estado_normalizado(estado):
    if not isinstance(estado, dict):
        return 2, 1, 1, 1

    nivel = _entero(estado.get("nivel_riesgo", 2), 2)
    if nivel not in (0, 1, 2):
        nivel = 2

    emergencia_defecto = 1 if nivel == 2 else 0
    ventilacion = _entero(estado.get("ventilacion", 0), 0)
    alarma = _entero(estado.get("alarma", 0), 0)
    emergencia = _entero(
        estado.get("emergencia", emergencia_defecto), emergencia_defecto
    )

    if nivel > 0:
        ventilacion = 1
    if nivel == 2:
        alarma = 1

    return (nivel, 1 if ventilacion else 0,
            1 if alarma else 0, 1 if emergencia else 0)


def formatear_filas(lecturas, estado, columnas=20):
    columnas = _entero_positivo(columnas, 20)

    if isinstance(lecturas, dict):
        temperatura = _formatear_numero(lecturas.get("temperatura"))
        humedad = _formatear_numero(lecturas.get("humedad"))
        gas = _formatear_numero(lecturas.get("gas"))
        luminosidad = _formatear_numero(lecturas.get("luminosidad"))
    else:
        temperatura = humedad = gas = luminosidad = "--"

    nivel, ventilacion, alarma, emergencia = _estado_normalizado(estado)
    etiqueta = _ETIQUETAS_RIESGO[nivel]

    filas = [
        "T:%sC H:%s%%" % (temperatura, humedad),
        "G:%s L:%s" % (gas, luminosidad),
        "R:%s E:%d" % (etiqueta, emergencia),
        "Vent:%s Alarma:%s" % (
            "ON" if ventilacion else "OFF",
            "ON" if alarma else "OFF",
        ),
    ]

    return [(fila + " " * columnas)[:columnas] for fila in filas]


class Pantalla:

    def __init__(self, driver=None, i2c=None, config=None):
        self._config = config
        self._columnas = _entero_positivo(_cfg("LCD_COLUMNAS", 20, config), 20)
        self._filas_lcd = _entero_positivo(
            _cfg("LCD_FILAS", _FILAS_PANTALLA, config), _FILAS_PANTALLA
        )

        self._driver_inyectado = driver
        self._driver = driver
        self._i2c = i2c
        self._filas = [None] * _FILAS_PANTALLA

        if self._driver is None:
            self._driver = self._crear_driver()

    @property
    def disponible(self):
        return self._driver is not None

    def _crear_driver(self):
        try:
            import lcd
        except Exception:
            return None

        i2c = self._i2c
        if i2c is None and I2C is not None and Pin is not None:
            try:
                sda = _entero(_cfg("PIN_LCD_SDA", 0, self._config), 0)
                scl = _entero(_cfg("PIN_LCD_SCL", 1, self._config), 1)
                frecuencia = _entero(
                    _cfg("I2C_FRECUENCIA", 100000, self._config), 100000
                )
                i2c = I2C(0, sda=Pin(sda), scl=Pin(scl), freq=frecuencia)
                self._i2c = i2c
            except Exception:
                return None

        if i2c is None:
            return None

        direccion = _entero(_cfg("LCD_ADDR", 0x27, self._config), 0x27)
        filas = self._filas_lcd
        columnas = self._columnas

        clase = getattr(lcd, "I2cLcd", None) or getattr(lcd, "LCD", None)
        if clase is None:
            return None

        intentos = (
            (i2c, direccion, filas, columnas),
            (i2c, direccion, filas),
            (i2c, direccion),
            (direccion, filas, columnas),
            (i2c,),
        )
        for argumentos in intentos:
            try:
                return clase(*argumentos)
            except Exception:
                continue
        return None

    def _escribir_fila(self, fila, texto):
        driver = self._driver
        if driver is None:
            return False

        try:
            if hasattr(driver, "move_to") and hasattr(driver, "putstr"):
                driver.move_to(0, fila)
                driver.putstr(texto)
            elif hasattr(driver, "set_cursor") and hasattr(driver, "print"):
                driver.set_cursor(0, fila)
                driver.print(texto)
            elif hasattr(driver, "texto"):
                driver.texto(fila, texto)
            elif hasattr(driver, "print"):
                try:
                    driver.print(texto, 0, fila)
                except TypeError:
                    driver.print(texto, fila)
            else:
                return False
            return True
        except Exception:
            return False

    def actualizar(self, lecturas, estado):
        filas = formatear_filas(lecturas, estado, self._columnas)
        escritas = 0

        for indice, texto in enumerate(filas[:self._filas_lcd]):
            if texto == self._filas[indice]:
                continue
            if self._escribir_fila(indice, texto):
                self._filas[indice] = texto
                escritas += 1

        return escritas

    def limpiar(self):
        if self._driver is not None:
            try:
                self._driver.clear()
            except Exception:
                pass
        self._filas = [None] * _FILAS_PANTALLA

    def reiniciar(self):
        self._filas = [None] * _FILAS_PANTALLA
        if self._driver_inyectado is not None:
            self._driver = self._driver_inyectado
            return True
        self._driver = self._crear_driver()
        return self._driver is not None


pantalla = Pantalla()
