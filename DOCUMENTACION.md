# Documentación del código - Proyecto IOT-Semestral

> Sistema de seguridad y monitoreo ambiental para entornos IoT (enfocado a seguridad minera: **"M2 - Mining Safety IoT"**).
>
> Operación: lee sensores (temperatura, humedad, gas, luminosidad), evalúa el nivel de riesgo (NORMAL / PRECAUCIÓN / CRÍTICO), gestiona emergencias mediante botón físico, muestra el estado en una pantalla LCD y actúa sobre dispositivos físicos (LED RGB, zumbador/buzzer y relé de ventilación). Todo funciona de forma autónoma sin conexión a Internet.

---

## Índice

1. [Descripción general del proyecto](#1-descripción-general-del-proyecto)
2. [seguridad.py](#2-seguridadpy) — Evaluación de riesgos y comandos
3. [emergencia.py](#3-emergenciapy) — Botón de emergencia asíncrono
4. [display.py](#4-displaypy) — Pantalla LCD y formateo de filas
5. [actuadores.py](#5-actuadorespy) — LED RGB, buzzer y relé
6. [Pruebas](#6-pruebas) — Resumen de los archivos de prueba

---

## 1. Descripción general del proyecto

El proyecto consta de 4 módulos principales (`.py` en la raíz) y 2 archivos de prueba (en la carpeta `pruebas/`):

| Módulo | Responsabilidad |
|--------|-----------------|
| `seguridad.py` | Evalúa lecturas de sensores y determina el nivel de riesgo; expone comandos de ventilación, auto, emergencia y reset. |
| `emergencia.py` | Gestiona el botón físico de emergencia con antirrebote, detecta flanco descendente y soporta desactivación segura. |
| `display.py` | Formatea lecturas y estado para una pantalla LCD I2C (4 filas × 20 columnas) y actualiza solo lo que cambió. |
| `actuadores.py` | Controla un LED RGB (color según riesgo), un relé de ventilación y un buzzer con PWM. |

Los módulos están preparados para ejecutarse tanto en MicroPython (placas con `machine`) como en PC (se capturan los `ImportError` y se usan valores por defecto o simulaciones).

Cada módulo expone una instancia singleton lista para importar y usar directamente:

```python
from seguridad import seguridad
from emergencia import boton
from display import pantalla
from actuadores import actuadores
```

---

## 2. seguridad.py

**Archivo:** `seguridad.py`  
**Propósito:** Núcleo de evaluación de seguridad ambiental. Recibe lecturas de sensores, determina el nivel de riesgo y expone una interfaz de comandos (ventilación ON/OFF, auto, reset de emergencia).

### Constantes de nivel de riesgo

| Constante | Valor | Significado |
|-----------|-------|-------------|
| `NORMAL` | `0` | Todo dentro de rangos seguros |
| `PRECAUCION` | `1` | Algún sensor en umbral de precaución |
| `CRITICO` | `2` | Riesgo crítico o sensor inválido |

`NOMBRES_RIESGO = ("NORMAL", "PRECAUCION", "CRITICO")` se usa para traducir el nivel numérico a texto.

### Funciones auxiliares

- `_cfg(nombre, defecto, config=None)` — Lee un valor de configuración desde un diccionario u objeto, con valor por defecto si no existe o si no hay configuración.
- `_numero(valor)` — Convierte un valor a `float` válido. Devuelve `None` si es `None`, booleano, no numérico, o si es `NaN`/infinito.
- `_umbral(nombre, defecto, config=None)` — Lee un umbral numérico de configuración, rechazando negativos (devuelve el defecto).
- `_par_umbrales(precaucion, critico, defecto_precaucion, defecto_critico)` — Valida que `precaucion < critico`; si no, restaura los valores de diseño para evitar que la comprobación de precaución quede silenciada.

### Clase `Seguridad`

Instancia por defecto: `seguridad = Seguridad()`.

#### `__init__(config=None)`

Inicializa el modo en `"AUTO"`, emergencia desactivada (`0`), y carga los umbrales desde `config` (o usa los por defecto):

| Umbral | Defecto | Clave de configuración |
|--------|---------|------------------------|
| Gas precaución | `40` | `UMBRAL_GAS_PRECAUCION` |
| Gas crítico | `70` | `UMBRAL_GAS_CRITICO` |
| Temperatura precaución | `35` | `UMBRAL_TEMP_PRECAUCION` |
| Temperatura crítica | `45` | `UMBRAL_TEMP_CRITICA` |
| Humedad precaución | `85` | `UMBRAL_HUMEDAD_PRECAUCION` |
| Luz precaución | `25` | `UMBRAL_LUZ_PRECAUCION` |

#### Propiedades

| Propiedad | Devuelve |
|-----------|----------|
| `modo` | `"AUTO"`, `"MANUAL_ON"` o `"MANUAL_OFF"` |
| `emergencia` | `1` si hay emergencia activa, `0` si no |
| `ultimo_estado` | Copia del último diccionario de estado evaluado (o `None`) |
| `ultimo_motivo` | Texto del motivo del último comando rechazado (o `""`) |

#### `evaluar(lecturas) -> dict`

Recibe un diccionario con claves `temperatura`, `humedad`, `gas`, `luminosidad`. Devuelve un estado:

```python
{
    "nivel_riesgo": int,        # 0, 1 o 2
    "nombre_riesgo": str,       # "NORMAL", "PRECAUCION" o "CRITICO"
    "ventilacion": int,         # 0 o 1
    "alarma": int,              # 0 o 1
    "emergencia": int,          # 0 o 1
}
```

**Lógica de decisión:**
1. Si hay emergencia activa, o falta cualquier lectura → `CRITICO`.
2. Si gas ≥ umbral crítico o temperatura ≥ umbral crítica → `CRITICO`.
3. Si gas ≥ umbral precaución, o temperatura ≥ umbral precaución, o humedad ≥ umbral precaución, o luminosidad < umbral luz → `PRECAUCION`.
4. En otro caso → `NORMAL`.

Si el nivel es > 0 y el modo es `MANUAL_OFF`, se cancela el modo manual y vuelve a `AUTO`.

#### `activar_emergencia() -> int`

Activa la bandera de emergencia (`_emergencia = 1`), re-evalúa las últimas lecturas y devuelve `1`.

#### `comando(nombre) -> (bool, str)`

Procesa comandos de texto (acepta `str` o `bytes`, normaliza a mayúsculas y elimina espacios):

| Comando | Efecto | Devuelve si éxito | Devuelve si fallo |
|---------|--------|-------------------|-------------------|
| `VENTILACION_ON` | Modo `MANUAL_ON`, enciende ventilación | `(True, "ok")` | — |
| `VENTILACION_OFF` | Modo `MANUAL_OFF` solo si no hay riesgo y hay evaluación previa | `(True, "ok")` | `(False, "sin_evaluacion_previa")` o `(False, "riesgo_ambiental")` |
| `AUTO` | Vuelve a control automático | `(True, "ok")` | — |
| `RESET_EMERGENCIA` | Desactiva emergencia si hay lecturas válidas y no hay riesgo crítico | `(True, "ok")` | `(False, "sin_emergencia")`, `(False, "lecturas_invalidas")` o `(False, "riesgo_critico")` |
| (desconocido) | — | — | `(False, "comando_desconocido")` |

#### Métodos internos

- `_lecturas_validas()` — Verifica que las cuatro lecturas de sensores no sean `None`.
- `_riesgo_critico_ambiental()` — Devuelve `True` si gas o temperatura están en crítico (o faltan, asumiendo riesgo por seguridad).

---

## 3. emergencia.py

**Archivo:** `emergencia.py`  
**Propósito:** Gestiona el botón físico de emergencia con antirrebote, detección de flanco descendente (IRQ), compatibilidad con `asyncio`, y desactivación segura. Incluye alias `BotonEmergencia = Emergencia` para retrocompatibilidad.

### Funciones auxiliares

- `_cfg`, `_entero`, `_booleano` — Lectura y conversión segura de configuración (igual patrón que en otros módulos).
- `_ThreadSafeFlag` — Bandera segura para hilos/corrutinas (fallback si `asyncio.ThreadSafeFlag` no existe).
- `_sleep_ms` — `asyncio.sleep_ms` con fallback a `asyncio.sleep(ms / 1000)`.

### Clase `Emergencia`

Instancia por defecto: `boton = Emergencia()`.  
Alias: `BotonEmergencia = Emergencia`.

#### `__init__(pin=None, config=None, antirrebote_ms=None, flag=None)`

| Parámetro | Defecto | Descripción |
|-----------|---------|-------------|
| `pin` | `None` (lee `PIN_BOTON`, default `16`) | Pin del botón (`Pin.IN, Pin.PULL_UP`) |
| `config` | `None` | Diccionario u objeto de configuración |
| `antirrebote_ms` | `250` (`ANTIRREBOTE_MS`) | Tiempo de antirrebote en ms |
| `flag` | `_ThreadSafeFlag()` | Bandera para sincronizar con asyncio |

Configuración leída:
- `ANTIRREBOTE_MS` (default `250`)
- `BOTON_EMERGENCIA_AL_ARRANQUE` (default `True`)
- `PIN_BOTON` (default `16`)

Si el botón ya está pulsado al energizar y `BOTON_EMERGENCIA_AL_ARRANQUE` está activo, se encola un evento (fail-safe).

#### `_isr(pin)`

Rutina de interrupción (IRQ) por flanco descendente. Solo hace `self._flag.set()` para despertar a asyncio; no hace sondeos ni esperas.

#### `esperar() -> bool` (corrutina)

Espera pulsaciones del botón de forma asíncrona:

1. Si está deshabilitado, devuelve `False`.
2. Si hay pendiente de liberación, espera a que se suelte el botón (sondeo cada 20 ms).
3. `await self._flag.wait()` — bloquea hasta que la ISR dispare o se desactive.
4. Si se desactivó, devuelve `False`.
5. Aplica antirrebote: si pasa menos de `_antirrebote_ms` desde la última pulsación válida, ignora y sigue esperando.
6. Espera `_antirrebote_ms` y confirma que el pin sigue en `0`.
7. Marca `_pendiente_liberacion = True` y devuelve `True`.

**Regla de seguridad:** una pulsación = una activación. Hay que soltar el botón antes de aceptar otra.

#### `presionado() -> bool`

Devuelve `True` si el pin existe y su valor es `0` (pulsado).

#### `desactivar()`

Deshabilita el botón, retira el handler de IRQ y despierta a cualquier corrutina esperando para que salga con `False`.

---

## 4. display.py

**Archivo:** `display.py`  
**Propósito:** Formatea lecturas de sensores y estado de riesgo para mostrar en una pantalla LCD I2C (4 filas × 20 columnas), actualizando solo las filas que cambiaron.

### Constantes

| Constante | Valor | Descripción |
|-----------|-------|-------------|
| `_FILAS_PANTALLA` | `4` | Número de filas del LCD |
| `_ETIQUETAS_RIESGO` | `("NORMAL", "PRECAUCION", "CRITICO")` | Etiquetas de nivel |

### Funciones auxiliares

- `_cfg`, `_entero`, `_entero_positivo`, `_numero`, `_formatear_numero` — Lectura y formateo seguro de valores numéricos (`"--"` si inválido).
- `_estado_normalizado(estado) -> (nivel, ventilacion, alarma, emergencia)` — Normaliza un diccionario de estado a enteros válidos, aplicando reglas de seguridad (si nivel > 0 → ventilación = 1; si nivel == 2 → alarma = 1).
- `formatear_filas(lecturas, estado, columnas=20) -> list[str]` — Genera las 4 filas de texto:

```
T:<temp>C H:<hum>%
G:<gas> L:<luz>
R:<riesgo> E:<emergencia>
Vent:<ON/OFF> Alarma:<ON/OFF>
```

Cada fila se ajusta a `columnas` caracteres (relleno con espacios o truncado).

### Clase `Pantalla`

Instancia por defecto: `pantalla = Pantalla()`.

#### `__init__(driver=None, i2c=None, config=None)`

| Parámetro | Descripción |
|-----------|-------------|
| `driver` | Driver LCD ya creado (opcional) |
| `i2c` | Instancia I2C (opcional) |
| `config` | Configuración (`LCD_COLUMNAS`, `LCD_FILAS`, pines, dirección, frecuencia) |

Configuración:
- `LCD_COLUMNAS` (default `20`)
- `LCD_FILAS` (default `4`)
- `PIN_LCD_SDA` (default `0`), `PIN_LCD_SCL` (default `1`)
- `I2C_FRECUENCIA` (default `100000`)
- `LCD_ADDR` (default `0x27`)

Intenta crear el driver automáticamente probando varias firmas de constructor de `lcd.I2cLcd` / `lcd.LCD`.

#### Propiedad `disponible`

Devuelve `True` si hay un driver LCD disponible.

#### `actualizar(lecturas, estado) -> int`

Formatea las filas y escribe solo las que cambiaron respecto al caché interno (`self._filas`). Devuelve la cantidad de filas escritas.

#### `limpiar()`

Limpia la pantalla y resetea el caché de filas.

#### `reiniciar() -> bool`

Reinicia el driver (usa el inyectado si lo hay, o intenta crearlo de nuevo). Devuelve `True` si quedó disponible.

#### `_escribir_fila(fila, texto) -> bool`

Escribe en una fila específica probando distintas APIs de driver (`move_to`+`putstr`, `set_cursor`+`print`, `texto`, `print`). Devuelve `False` si falla o no hay driver.

---

## 5. actuadores.py

**Archivo:** `actuadores.py`  
**Propósito:** Controla los dispositivos de salida: LED RGB (color según nivel de riesgo), relé de ventilación y buzzer con PWM.

### Constantes

`_COLORES_LED = ((0, 1, 0), (1, 1, 0), (1, 0, 0))`  
Índice por nivel de riesgo: `0=NORMAL→verde`, `1=PRECAUCIÓN→amarillo`, `2=CRÍTICO→rojo`.

### Funciones auxiliares

- `_cfg`, `_entero`, `_booleano` — Lectura y conversión segura de configuración.

### Clase `Actuadores`

Instancia por defecto: `actuadores = Actuadores()`.

#### `__init__(pin_led_r=None, pin_led_g=None, pin_led_b=None, pin_buzzer=None, pin_rele=None, config=None)`

| Parámetro | Defecto | Descripción |
|-----------|---------|-------------|
| `pin_led_r` | `PIN_LED_R` (10) | Pin LED rojo |
| `pin_led_g` | `PIN_LED_G` (11) | Pin LED verde |
| `pin_led_b` | `PIN_LED_B` (12) | Pin LED azul |
| `pin_buzzer` | `PIN_BUZZER` (13) | Pin PWM del buzzer |
| `pin_rele` | `PIN_RELE` (14) | Pin del relé de ventilación |
| `config` | `None` | Configuración |

Configuración:
- `BUZZER_FRECUENCIA` (default `2000`, mínimo `1`)
- `BUZZER_DUTY` (default `32768`, rango `0`–`65535`)
- `RELE_ACTIVO_ALTO` (default `True`)
- `LED_CATODO_COMUN` (default `True`)

Si se pasa `None` en algún pin, se crea automáticamente usando `machine.Pin` / `machine.PWM`. Al iniciar, el buzzer se apaga (`duty = 0`).

#### `aplicar(estado)`

Aplica un diccionario de estado a los actuadores:

1. Normaliza el estado (`_normalizar`): nivel, ventilación, alarma.
2. Calcula color del LED según nivel (invertido si catodo común no es el usado).
3. Escribe cada pin de LED solo si el valor cambió respecto al último (idempotente).
4. Escribe el relé según ventilación y `RELE_ACTIVO_ALTO`, solo si cambió.
5. Activa el buzzer (`duty` configurado) si alarma, o lo apaga (`0`), solo si cambió.

Reglas de seguridad aplicadas dentro de `_normalizar`:
- Si nivel > 0 → ventilación forzada a `1`.
- Si nivel == 2 → alarma forzada a `1`.
- Estado inválido (`None` o no dict) → nivel `2` (crítico/fail-safe).

#### `apagar()`

Apaga LED RGB, desactiva relé (según lógica activo-alto/bajo) y apaga el buzzer.

#### `inicializar()`

Llama a `apagar()`. Útil al arrancar el sistema.

#### Métodos internos relevantes

- `_crear_salida(numero, inicial)` — Crea `Pin(numero, Pin.OUT, value=inicial)` con fallback a `Pin.value()`.
- `_crear_pwm(numero)` — Crea `PWM(Pin(numero))`.
- `_escribir_duty_pwm(pwm, valor)` — Soporta `duty_u16` y `duty` (escala 10-bit).
- `_escribir_pin(pin, valor)` — Escribe `pin.value(valor)` de forma segura.
- `_actualizar_salida(pin, valor, ultimo)` — Escribe solo si cambió y retorna el nuevo valor.

---

## 6. Pruebas

El proyecto incluye dos archivos de prueba en la carpeta `pruebas/`. A continuación un resumen de cada uno.

### `pruebas/prueba_m2.py`

**Tipo:** Demostración autónoma (`asyncio`) para ejecutar en hardware real (Wokwi/placa).  
**Propósito:** Ejecutar una escena integrada que hace funcionar juntos los cuatro módulos (`seguridad`, `actuadores`, `display`, `emergencia`) sin conexión a Internet.

**Flujo:**
- `tarea_sensores()`: recorre una lista de escenarios (`NORMAL`, precaución por gas, crítico por gas, sensor inválido, NORMAL) y luego bucle continuo de lecturas normales, evaluando, aplicando actuadores y actualizando la pantalla cada 2–3 segundos.
- `tarea_boton()`: escucha el botón físico (GP16) y, al pulsarse, activa `seguridad.activar_emergencia()`.
- `tarea_comandos()`: envía comandos de ejemplo (`VENTILACION_OFF` con precaución, con sensor inválido, con lectura normal, `AUTO`) con temporizadores.
- `tarea_demo_emergencia()`: simula activación de emergencia a los 16 s y un `RESET_EMERGENCIA` a los 22 s.

**Salida:** por consola (`print`) de lecturas, estado y comandos.

### `pruebas/test_m2_pc.py`

**Tipo:** Suite de tests unitarios con `unittest` (incluye `unittest.IsolatedAsyncioTestCase` para asyncio).  
**Propósito:** Verificar la lógica de los módulos en PC sin hardware, usando objetos simulados (`PinFalso`, `PWMFalso`, `LCDFalso`, `LCDFalla`, `FlagFalso`).

**Clases de prueba y lo que cubren:**

| Clase | Módulo probado | Casos destacados |
|-------|---------------|------------------|
| `TestSeguridad` | `seguridad.py` | Límites de precaución/crítico, sensores `None`, valores no numéricos (`nan`, `inf`), sin diccionario, emergencia enclavada, comandos de ventilación (ON/OFF/AUTO), cancelación de `MANUAL_OFF` ante riesgo, reset de emergencia (válido, sin emergencia, lecturas inválidas, riesgo crítico), comandos desconocidos, case-insensitive y bytes. |
| `TestActuadores` | `actuadores.py` | Colores por nivel (verde/amarillo/rojo), fail-safe con estado inválido, idempotencia (no reescribe si no cambia), relé activo-alto y activo-bajo, forzado de ventilación con riesgo, `apagar()`, frecuencia del buzzer. |
| `TestDisplay` | `display.py` | Formato de filas normal/precaución/None, caché que solo reescribe lo cambiado, truncado a columnas, fallo I2C sin lanzar excepción, `limpiar()`, `reiniciar()`, sin driver disponible. |
| `TestEmergencia` | `emergencia.py` | ISR solo setea flag, botón pulsado al arranque, pulsación válida, antirrebote, ignora repetición inmediata, requiere soltar para reactivar, `presionado()`, `desactivar()`, disparo al arranque configurable. |

**Ejecución:** `python pruebas/test_m2_pc.py` (desde la raíz del proyecto). Los tests crean instancias con pines y drivers falsos, por lo que no requieren hardware físico.

---

## Flujo de integración típico

```python
from seguridad import seguridad
from emergencia import boton
from display import pantalla
from actuadores import actuadores

# 1. Leer sensores
lecturas = {"temperatura": 30.0, "humedad": 60.0, "gas": 50.0, "luminosidad": 30.0}

# 2. Evaluar riesgo
estado = seguridad.evaluar(lecturas)

# 3. Actuar sobre dispositivos
actuadores.aplicar(estado)

# 4. Mostrar en pantalla
pantalla.actualizar(lecturas, estado)

# 5. Manejar emergencia (asyncio)
if await boton.esperar():
    seguridad.activar_emergencia()
```


