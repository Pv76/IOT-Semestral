try:
    from machine import Pin, PWM
except ImportError:
    Pin = None
    PWM = None

try:
    import config as _config
except ImportError:
    _config = None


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


def _booleano(valor, defecto=True):
    if valor is None:
        return defecto
    if isinstance(valor, str):
        return valor.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(valor)


_COLORES_LED = ((0, 1, 0), (1, 1, 0), (1, 0, 0))


class Actuadores:

    def __init__(self, pin_led_r=None, pin_led_g=None, pin_led_b=None,
                 pin_buzzer=None, pin_rele=None, config=None):
        self._config = config

        self._freq = _entero(_cfg("BUZZER_FRECUENCIA", 2000, config), 2000)
        if self._freq < 1:
            self._freq = 2000
        self._duty = _entero(_cfg("BUZZER_DUTY", 32768, config), 32768)
        if self._duty < 0:
            self._duty = 0
        elif self._duty > 65535:
            self._duty = 65535

        self._rele_activo_alto = _booleano(
            _cfg("RELE_ACTIVO_ALTO", True, config), True
        )
        self._led_catodo_comun = _booleano(
            _cfg("LED_CATODO_COMUN", True, config), True
        )

        self._pin_led_r = (
            pin_led_r if pin_led_r is not None
            else self._crear_salida(self._pin_config("PIN_LED_R", 10), 0)
        )
        self._pin_led_g = (
            pin_led_g if pin_led_g is not None
            else self._crear_salida(self._pin_config("PIN_LED_G", 11), 0)
        )
        self._pin_led_b = (
            pin_led_b if pin_led_b is not None
            else self._crear_salida(self._pin_config("PIN_LED_B", 12), 0)
        )
        self._pin_rele = (
            pin_rele if pin_rele is not None
            else self._crear_salida(
                self._pin_config("PIN_RELE", 14), self._nivel_rele(0)
            )
        )
        self._pwm_buzzer = (
            pin_buzzer if pin_buzzer is not None
            else self._crear_pwm(self._pin_config("PIN_BUZZER", 13))
        )

        self._ultimo_r = None
        self._ultimo_g = None
        self._ultimo_b = None
        self._ultimo_rele = None
        self._ultima_alarma = None

        if self._pwm_buzzer is not None:
            try:
                self._pwm_buzzer.freq(self._freq)
            except Exception:
                pass
            if self._escribir_duty(0):
                self._ultima_alarma = 0

    def _pin_config(self, nombre, defecto):
        return _entero(_cfg(nombre, defecto, self._config), defecto)

    def _crear_salida(self, numero, inicial):
        if Pin is None:
            return None
        try:
            return Pin(numero, Pin.OUT, value=inicial)
        except TypeError:
            pin = Pin(numero, Pin.OUT)
            pin.value(inicial)
            return pin

    def _crear_pwm(self, numero):
        if Pin is None or PWM is None:
            return None
        return PWM(Pin(numero))

    @staticmethod
    def _escribir_duty_pwm(pwm, valor):
        try:
            if hasattr(pwm, "duty_u16"):
                pwm.duty_u16(valor)
            else:
                pwm.duty(valor * 1023 // 65535)
            return True
        except Exception:
            return False

    def _escribir_duty(self, valor):
        if self._pwm_buzzer is None:
            return False
        return self._escribir_duty_pwm(self._pwm_buzzer, valor)

    @staticmethod
    def _escribir_pin(pin, valor):
        if pin is None:
            return False
        try:
            pin.value(valor)
            return True
        except Exception:
            return False

    def _nivel_rele(self, ventilacion):
        if self._rele_activo_alto:
            return 1 if ventilacion else 0
        return 0 if ventilacion else 1

    def _color(self, nivel):
        color = _COLORES_LED[nivel]

        if not self._led_catodo_comun:
            color = (1 - color[0], 1 - color[1], 1 - color[2])
        return color

    @staticmethod
    def _normalizar(estado):
        if not isinstance(estado, dict):
            return 2, 1, 1

        nivel = _entero(estado.get("nivel_riesgo", 2), 2)
        if nivel not in (0, 1, 2):
            nivel = 2

        ventilacion = _entero(estado.get("ventilacion", 0), 0)
        alarma = _entero(estado.get("alarma", 0), 0)

        if nivel > 0:
            ventilacion = 1
        if nivel == 2:
            alarma = 1

        return nivel, 1 if ventilacion else 0, 1 if alarma else 0

    def _actualizar_salida(self, pin, valor, ultimo):
        if valor != ultimo and self._escribir_pin(pin, valor):
            return valor
        return ultimo

    def aplicar(self, estado):
        nivel, ventilacion, alarma = self._normalizar(estado)
        rojo, verde, azul = self._color(nivel)

        self._ultimo_r = self._actualizar_salida(
            self._pin_led_r, rojo, self._ultimo_r
        )
        self._ultimo_g = self._actualizar_salida(
            self._pin_led_g, verde, self._ultimo_g
        )
        self._ultimo_b = self._actualizar_salida(
            self._pin_led_b, azul, self._ultimo_b
        )

        rele = self._nivel_rele(ventilacion)
        self._ultimo_rele = self._actualizar_salida(
            self._pin_rele, rele, self._ultimo_rele
        )

        duty = self._duty if alarma else 0
        if duty != self._ultima_alarma and self._escribir_duty(duty):
            self._ultima_alarma = duty

    def apagar(self):
        if self._escribir_pin(self._pin_led_r, 0):
            self._ultimo_r = 0
        if self._escribir_pin(self._pin_led_g, 0):
            self._ultimo_g = 0
        if self._escribir_pin(self._pin_led_b, 0):
            self._ultimo_b = 0

        rele = self._nivel_rele(0)
        if self._escribir_pin(self._pin_rele, rele):
            self._ultimo_rele = rele

        if self._escribir_duty(0):
            self._ultima_alarma = 0

    def inicializar(self):
        self.apagar()


actuadores = Actuadores()
