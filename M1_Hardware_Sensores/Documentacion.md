# Mining Safety IoT — M1 Hardware y sensores

**Responsable:** Tiara Rodriguez · Desarrollo de Software VIII · Entrega M1 v1.0

Prototipo académico en Raspberry Pi Pico W, MicroPython y Wokwi. [Simulación](https://wokwi.com/projects/482420102987031553). Referencia: Guía Técnica común v1.0, secciones 2, 4, 5, 7 y 8 (pendiente de aprobación grupal).

## Archivos e integración
- `diagram.json`: circuito completo.
- `sensores.py`: `Sensores().leer()` devuelve temperatura (°C), humedad (% RH), gas y luminosidad (índices 0–100); redondeo a un decimal y `None` ante errores.
- `lcd.py`: `LCD(i2c, addr=0x27, filas=4, columnas=20)`, `clear()`, `move_to(columna, fila)` y `putstr(texto)`. Usar texto ASCII de hasta 20 caracteres por fila.
- `config.py`: contiene `SENSOR_MS = 2000`; Santiago consolida la configuración común.
- `main.py`: arranque de demostración con `import test_general`; no sustituir el main integrado del equipo.

## Pines
| Componente | GPIO | Configuración |
|---|---|---|
| DHT22 | GP15 | 3V3 |
| MQ-2 | GP26 | ADC0, VBUS en Wokwi |
| LDR | GP27 | ADC1, 3V3 |
| RGB | GP10/11/12 | R/G/B, cátodo común, 220 Ω por canal |
| Buzzer | GP13 | PWM, inicialmente apagado |
| Relé | GP14 | VBUS, activo alto según LED1 |
| LCD | GP0/GP1 | SDA/SCL, I2C0, 0x27, 100 kHz, VBUS |
| Botón | GP16 | PULL_UP, 0 pulsado |
| MicroSD | GP4/5/6/7 | MISO/CS/SCK/MOSI, SPI0, 3V3 |
| Offline | GP17 | PULL_UP, 0 offline |

## Ejecución y pruebas
Mantener todos los archivos Python en la raíz del proyecto Wokwi. Ejecutar `main.py` para la prueba general; para una prueba individual, detener la simulación y cambiar temporalmente el import por el nombre del test sin `.py`. Restaurar `import test_general` después.

| Archivo | Comprobación |
|---|---|
| test_rgb.py | Rojo, verde, azul, amarillo |
| test_buzzer.py | PWM 1 kHz, encendido y apagado |
| test_rele.py | Alterna GP14 entre 1 y 0; indicador LED1 confirmado |
| test_i2c.py | Escaneo, dirección 0x27 |
| test_lcd.py | Texto en cuatro filas |
| test_boton.py | Pulsación y liberación |
| test_sd.py | CMD0, respuesta 0x01 |
| test_offline.py | Alternancia de GP17 |
| test_general.py | Actuadores al inicio, lecturas y estados en LCD y consola |

## Resultados observados
| Variable | Captura 1 | Captura 2 |
|---|---:|---:|
| Temperatura | -11.9 | 30.8 |
| Humedad | 28.0 | 70.5 |
| Gas | 88.6 | 98.6 |
| Luminosidad | 37.5 | 97.9 |
| Interruptor | ONLINE | OFFLINE |
| Botón | LIBRE | PULSADO |

Gas = 100 × ADC / 65535; luminosidad = 100 × (1 − ADC / 65535). Son índices de demostración, no ppm ni porcentajes calibrados.

## Pendientes y límites
- Relé activo alto según el indicador LED1 observado: GP14 = 1 encendido y GP14 = 0 apagado. No se verificaron los contactos bajo carga; no hay carga conectada.
- MicroSD: comunicación inicial comprobada; montaje /sd, persistencia y lectura/escritura corresponden a M3.
- GP17 representa una pérdida de red simulada; GP16 se lee por sondeo en el test, no por IRQ. M2 y M3 implementan la lógica definitiva.
- La espera de 2000 ms del test no garantiza un periodo exacto; M4 coordina tareas asíncronas. No importar los tests desde el main integrado.
- Extremos de los índices documentados mediante los controles de Wokwi; no se registraron valores ADC crudos. No se realizó una prueba deliberada de fallo de sensores. En hardware real, acondicionar MQ-2 a 3,3 V y verificar niveles del LCD y relé. No usar como sistema real de seguridad minera.
- Auditoría estática del ZIP: integridad, sintaxis Python y JSON revisadas; ejecución respaldada por capturas y reportes de la responsable, no por ejecución independiente.

## Entrega
 Conservar main.py y config.py de demostración como referencia separada. No sobrescribir archivos comunes integrados. Guía técnica pendiente de aprobación del equipo.

## Verificación final y evidencias

| Variable | Mínimo observado | Máximo observado |
|---|---:|---:|
| Temperatura (°C) | -40.0 | 80.0 |
| Humedad (%) | 0.0 | 100.0 |
| Gas (índice) | 20.6 | 98.7 |
| Luminosidad (índice) | 0.8 | 99.2 |

- [General_01](Evidencias/Evidencia_M1_General_01.webp): Lecturas iniciales: −11,9 °C; humedad 28,0 %; gas 88,6; luz 37,5. ONLINE LIBRE.
- [General_02](Evidencias/Evidencia_M1_General_02.webp): Lecturas modificadas: 30,8 °C; humedad 70,5 %; gas 98,6; luz 97,9. OFFLINE PULSADO.
- [Rele_Activado](Evidencias/Evidencia_M1_Rele_Activado.webp): GP14 = 1: indicador verde encendido.
- [Rele_Desactivado](Evidencias/Evidencia_M1_Rele_Desactivado.webp): GP14 = 0: indicador verde apagado.
- [Sensores_Maximos](Evidencias/Evidencia_M1_Sensores_Maximos.webp): Valores altos: 80,0 °C; humedad 100,0 %; gas 98,7; luz 99,2.
- [Sensores_Minimos](Evidencias/Evidencia_M1_Sensores_Minimos.webp): Valores bajos: −40,0 °C; humedad 0,0 %; gas 20,6; luz 0,8.

Las capturas de proceso adicionales se conservan con su identificador temporal. Los scripts originales se mantienen en la raíz para ejecutar la demostración; no sustituir el main ni config del equipo.
