try:
    import config as _config
except ImportError:
    _config = None


NORMAL = 0
PRECAUCION = 1
CRITICO = 2

NOMBRES_RIESGO = ("NORMAL", "PRECAUCION", "CRITICO")

_INF = float("inf")
_INF_NEG = float("-inf")


def _cfg(nombre, defecto, config=None):
    cfg = _config if config is None else config
    if cfg is None:
        return defecto
    if isinstance(cfg, dict):
        return cfg.get(nombre, defecto)
    return getattr(cfg, nombre, defecto)


def _numero(valor):
    if valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if numero != numero:
        return None
    if numero == _INF or numero == _INF_NEG:
        return None
    return numero


def _umbral(nombre, defecto, config=None):
    valor = _numero(_cfg(nombre, defecto, config))
    return defecto if valor is None else valor


class Seguridad:

    def __init__(self, config=None):
        self._config = config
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
            except Exception:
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
        return (self._ultimas_lecturas["gas"] >= self._gas_critico
                or self._ultimas_lecturas["temperatura"] >= self._temp_critica)


seguridad = Seguridad()
