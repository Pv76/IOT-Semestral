import math

try:
    import config as _config
except ImportError:
    _config = None


NORMAL = 0
PRECAUCION = 1
CRITICO = 2

NOMBRES_RIESGO = ("NORMAL", "PRECAUCION", "CRITICO")


def _cfg(nombre, defecto, config=None):
    cfg = _config if config is None else config
    if cfg is None:
        return defecto
    if isinstance(cfg, dict):
        return cfg.get(nombre, defecto)
    return getattr(cfg, nombre, defecto)


def _numero(valor):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numero):
        return None
    return numero


def _umbral(nombre, defecto, config=None):
    valor = _numero(_cfg(nombre, defecto, config))
    # Un umbral negativo haría que la condición nunca se cumpliera.
    return defecto if valor is None or valor < 0 else valor


def _par_umbrales(precaucion, critico, defecto_precaucion, defecto_critico):
    """Valida el orden de un par de umbrales (el signo ya lo filtra _umbral).
    Con precaucion >= critico la comprobación de precaución quedaría
    silenciada: se vuelve a los valores de diseño."""
    if precaucion >= critico:
        return defecto_precaucion, defecto_critico
    return precaucion, critico


class Seguridad:

    def __init__(self, config=None):
        self._modo = "AUTO"
        self._emergencia = 0
        self._ultimas_lecturas = {}
        self._ultimo_estado = None
        self.ultimo_motivo = ""

        self._gas_precaucion = _umbral("UMBRAL_GAS_PRECAUCION", 40, config)
        self._gas_critico = _umbral("UMBRAL_GAS_CRITICO", 70, config)
        self._temp_precaucion = _umbral("UMBRAL_TEMP_PRECAUCION", 35, config)
        self._temp_critica = _umbral("UMBRAL_TEMP_CRITICA", 45, config)
        self._humedad_precaucion = _umbral("UMBRAL_HUMEDAD_PRECAUCION", 85, config)
        self._luz_precaucion = _umbral("UMBRAL_LUZ_PRECAUCION", 25, config)

        self._gas_precaucion, self._gas_critico = _par_umbrales(
            self._gas_precaucion, self._gas_critico, 40, 70)
        self._temp_precaucion, self._temp_critica = _par_umbrales(
            self._temp_precaucion, self._temp_critica, 35, 45)

    @property
    def modo(self):
        return self._modo

    @property
    def emergencia(self):
        return self._emergencia

    @property
    def ultimo_estado(self):
        if self._ultimo_estado is None:
            return None
        return self._ultimo_estado.copy()

    def evaluar(self, lecturas):
        if isinstance(lecturas, dict):
            temperatura = _numero(lecturas.get("temperatura"))
            humedad = _numero(lecturas.get("humedad"))
            gas = _numero(lecturas.get("gas"))
            luminosidad = _numero(lecturas.get("luminosidad"))
        else:
            temperatura = humedad = gas = luminosidad = None

        self._ultimas_lecturas = {
            "temperatura": temperatura,
            "humedad": humedad,
            "gas": gas,
            "luminosidad": luminosidad,
        }

        if (self._emergencia or temperatura is None or humedad is None
                or gas is None or luminosidad is None):
            nivel = CRITICO

        elif gas >= self._gas_critico or temperatura >= self._temp_critica:
            nivel = CRITICO

        elif (gas >= self._gas_precaucion
              or temperatura >= self._temp_precaucion
              or humedad >= self._humedad_precaucion
              or luminosidad < self._luz_precaucion):
            nivel = PRECAUCION
        else:
            nivel = NORMAL

        estado = {
            "nivel_riesgo": nivel,
            "nombre_riesgo": NOMBRES_RIESGO[nivel],
            "ventilacion": int(nivel > 0 or self._modo == "MANUAL_ON"),
            "alarma": int(nivel == CRITICO),
            "emergencia": int(self._emergencia),
        }
        self._ultimo_estado = estado.copy()
        return estado

    def activar_emergencia(self):
        self._emergencia = 1
        self.evaluar(self._ultimas_lecturas)
        return self._emergencia

    def comando(self, nombre):
        self.ultimo_motivo = ""

        if isinstance(nombre, bytes):
            try:
                nombre = nombre.decode()
            except UnicodeDecodeError:
                pass
        nombre = str(nombre).strip().upper()

        if nombre == "VENTILACION_ON":
            self._modo = "MANUAL_ON"
            self.evaluar(self._ultimas_lecturas)
            return True

        if nombre == "VENTILACION_OFF":
            if self._ultimo_estado is None:
                self.ultimo_motivo = "sin_evaluacion_previa"
                return False
            if self._ultimo_estado["nivel_riesgo"] > 0:
                self.ultimo_motivo = "riesgo_ambiental"
                return False
            self._modo = "MANUAL_OFF"
            self.evaluar(self._ultimas_lecturas)
            return True

        if nombre == "AUTO":
            self._modo = "AUTO"
            self.evaluar(self._ultimas_lecturas)
            return True

        if nombre == "RESET_EMERGENCIA":
            if not self._emergencia:
                self.ultimo_motivo = "sin_emergencia"
                return False
            if not self._lecturas_validas():
                self.ultimo_motivo = "lecturas_invalidas"
                return False
            if self._riesgo_critico_ambiental():
                self.ultimo_motivo = "riesgo_critico"
                return False

            self._emergencia = 0
            self.evaluar(self._ultimas_lecturas)
            return True

        self.ultimo_motivo = "comando_desconocido"
        return False

    def _lecturas_validas(self):
        for clave in ("temperatura", "humedad", "gas", "luminosidad"):
            if self._ultimas_lecturas.get(clave) is None:
                return False
        return True

    def _riesgo_critico_ambiental(self):
        # Con datos ausentes no se puede descartar el riesgo: se asume crítico.
        gas = self._ultimas_lecturas.get("gas")
        temperatura = self._ultimas_lecturas.get("temperatura")
        if gas is None or temperatura is None:
            return True
        return gas >= self._gas_critico or temperatura >= self._temp_critica


seguridad = Seguridad()
