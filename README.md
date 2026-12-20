# Simulador de poder de voto con tokens

¿Cómo reparte el poder de voto cada sistema de votación cuando hay **desigualdad extrema**? Este proyecto simula un token de gobernanza en el que **3 ballenas** concentran algo más de la mitad de los tokens y **97 ciudadanos** tienen el resto en carteras separadas. Todos son agentes que **aprenden** (redes neuronales actor-critic) y pueden comprar, vender, votar y **abrir carteras extra** (ataque Sybil). Se compara la **votación cuadrática** con la **plutocracia** (un token, un voto).

> **Qué es y qué no es.** Es un *simulador de poder de voto*: nadie vota propuestas. El voto solo decide cómo se reparte entre los dos bandos una tesorería de tokens nuevos. El mercado (precio, comisiones, dividendos) es el andamio que hace que los agentes tengan algo que ganar y perder; no es un modelo realista de una economía.

La idea original del proyecto, en palabras de su autor: *representar sistemas de votaciones con sistemas en claras desigualdades, como tres ballenas que poseen un alto porcentaje del poder frente a unos ciudadanos que poseen en carteras separadas el resto del poder.*

## Resultados principales

Medida usada: **poder de voto del pueblo (%)**, es decir, qué parte del poder total tienen los 97 ciudadanos, promediada sobre 500 años de test sin ruido. Al empezar, las ballenas tienen el 52,7% de los tokens y, en la plutocracia, el pueblo parte cerca del 47% del poder (media del primer año de test).

Configuración final, 10 semillas por sistema (1 a 9 y 42), 15.000 años de entrenamiento:

| | Votación cuadrática | Plutocracia |
|---|---:|---:|
| Poder medio del pueblo | **96,0%** (desv. 0,6) | **64,8%** (desv. 22,0) |
| Rango entre semillas | 95,0 a 96,8 | 21,3 a 83,8 |
| Mediana | 95,9% | 75,2% |
| Peso de una ballena frente a un ciudadano (mediana) | 1,4 | 10,7 |
| Riqueza del 10% más rico del pueblo, sobre el total del pueblo | 13% | 94% |

![Poder del pueblo en el tiempo](graficas/fig1_poder_en_el_tiempo.png)

*Línea gruesa: media de 10 semillas; líneas finas: cada semilla.*

1. **La cuadrática da más poder al pueblo en las 10 semillas.** Diferencia media: 31,2 puntos (intervalo del 95%: 15,5 a 46,8; Wilcoxon pareado, p = 0,002).
2. **La cuadrática es estable y la plutocracia no.** En la plutocracia ganan las ballenas en 2 de las 10 semillas (poder medio del pueblo de 21,3% y 34,3%); en las otras 8 gana el pueblo, y el resultado depende mucho del azar del entrenamiento.
3. **La plutocracia concentra la riqueza dentro del pueblo**: el 10% más rico acaba con el 94% de la riqueza del pueblo; en la cuadrática, con el 13%.

### La defensa contra el ataque Sybil

Una votación cuadrática sin defensa es vulnerable: quien reparte sus votos en muchas carteras multiplica su poder. Se probó con tres costes por cartera extra (solo cuadrática, 10 semillas cada uno):

| Coste por cartera extra y año | Poder del pueblo | Carteras por ballena (media) | Peso de una ballena |
|---|---:|---:|---:|
| 1 $ | 83,9% (desv. 3,7) | 21.059 | 6,3 |
| 50 $ | 84,2% (desv. 3,5) | 363 | 6,1 |
| **5% de la riqueza del dueño** (+ 50 $ al abrirla) | **96,0%** (desv. 0,6) | 17 | 1,4 |

![Coste de las carteras extra](graficas/fig2_coste_de_carteras.png)

*Cada punto es una semilla (n = 10); la marca gruesa es la mediana. En la tabla, las carteras son medias; las del coste de 50 $ son de las semillas 4 a 9 y 42.*

- **Un coste fijo no frena el ataque, sea barato o caro.** Pasar de 50 $ a 1 $ no cambia el reparto de poder (diferencia de 0,3 puntos, p = 0,32), aunque cada ballena abra unas 58 veces más carteras.
- **Un coste proporcional a la riqueza sí lo frena**: +11,8 puntos frente a 50 $ (intervalo del 95%: 9,0 a 14,6; mejora en las 10 semillas; p = 0,002).
- Explicación probable (no comprobada por separado): con coste fijo, el número de carteras de cada agente es proporcional a su dinero y las ballenas siempre tienen más; con coste proporcional, ese número deja de depender de lo rico que seas y ballenas y ciudadanos acaban con unas 17.

> **En una frase:** no importa cuánto cuesta abrir una cartera, sino **a quién le cuesta más**.

### El mercado también penaliza a los grandes, pero no es la causa

El mercado cobra una comisión que crece con el tamaño de la operación (actúa como un impuesto a los grandes). Para saber cuánto pesa en el resultado, se repitieron los dos sistemas sin esa comisión (`--sin-comision-tamano`; queda el 2% base), con agentes entrenados y 10 semillas:

| Poder medio del pueblo | Con comisión por tamaño | Sin comisión por tamaño |
|---|---:|---:|
| Votación cuadrática | 96,0% (desv. 0,6) | 97,2% (desv. 0,5) |
| Plutocracia | 64,8% (desv. 22,0) | 78,0% (desv. 11,8) |

- **Quitar esa comisión no da el poder a las ballenas.** En la plutocracia el pueblo conserva incluso más poder (78,0% frente a 64,8%), aunque esa diferencia no es significativa (intervalo del 95%: de −30,6 a 4,2; p = 0,375). En la cuadrática sube 1,3 puntos, en las 10 semillas (p = 0,002).
- **La conclusión principal no depende de esa comisión.** Sin ella, la cuadrática sigue dando más poder al pueblo que la plutocracia en las 10 semillas: 19,2 puntos de diferencia media (intervalo del 95%: 11,1 a 27,4; p = 0,002).
- **El mercado es otro:** sin esa comisión el precio acaba en torno a 3,4 $ (cuadrática) y 3,8 $ (plutocracia), en lugar de 0,9 $.
- **Lo que pasa sin entrenar no predice lo que pasa entrenado.** En una prueba previa con agentes sin entrenar (solo plutocracia, 3 semillas), quitar esa comisión sí hacía que ganaran las ballenas (el pueblo bajaba de 93,0% a 42,0%). Con agentes entrenados ese efecto desaparece.
- **Qué hace perder a las ballenas se explica en la sección siguiente:** no es esta comisión sola, sino el conjunto de costes.

### Por qué pierden las ballenas en la plutocracia: los costes del mercado

Con los costes normales, en la plutocracia las ballenas pierden sus tokens de forma desigual según la semilla. Para comprobar si la causa son los costes se repitió la plutocracia sin el mantenimiento de carteras (0%, y 1 $ por cartera) y sin la comisión por tamaño, con agentes entrenados 15.000 episodios y 10 semillas. Siguen activos la comisión base del 2% y la pérdida del 2% de los tokens al votar.

![Plutocracia con y sin costes](graficas/fig4_plutocracia_sin_costes.png)

| Plutocracia, 10 semillas | Costes normales | Sin costes |
|---|---:|---:|
| Poder medio del pueblo | 64,8% (desv. 22,0) | 53,5% (desv. 8,8) |
| Rango entre semillas | 21,3% a 83,8% | 41,8% a 68,6% |
| Semillas con el pueblo por debajo del 50% | 2 de 10 | 4 de 10 |
| Tokens de las ballenas al final (media) | 17,0% (0,0% a 91,8%) | 42,8% (28,6% a 54,5%) |
| Semillas donde las ballenas acaban con menos del 5% | 6 de 10 | 0 de 10 |
| Precio final (mediana) | 0,9 $ | 36,1 $ |

- **El efecto claro está en los tokens de las ballenas.** Con costes normales acaban con menos del 5% de los tokens en 6 de 10 semillas; sin costes, en ninguna (p = 0,005, Mann-Whitney).
- **El poder medio del pueblo no cambia de forma que se pueda afirmar.** La diferencia es de 11,3 puntos, pero el intervalo del 95% va de −4,6 a 27,2 (p = 0,13), porque con costes las semillas están muy dispersas. Sin costes la dispersión baja de 22,0 a 8,8 puntos.
- **Sin costes la plutocracia se comporta como tal:** las ballenas empiezan con un 45–50% de los tokens y el poder sigue a los tokens. Cada ballena pesa de media unas 29 veces más que cada ciudadano. En la votación cuadrática ese cociente es 1,4.
- **Qué no se ha separado.** Se quitaron a la vez el mantenimiento de carteras y la comisión por tamaño. Quitar solo la comisión por tamaño no bastaba (sección anterior), lo que apunta al mantenimiento de carteras, pero no se probó por separado.
- **El mercado sin costes es una burbuja.** Con una entrada externa de 10.000 $ al año y sin nada que la frene, el precio acaba en unos 36 $. Esta tanda es un control, no una configuración realista.

### Qué pasa durante el entrenamiento

![Poder del pueblo durante el entrenamiento](graficas/fig3_curva_de_aprendizaje.png)

Poder medio del pueblo por bloques de 500 episodios (semillas 1, 2 y 3; línea fina = una semilla, gruesa = media). En la votación cuadrática se mantiene casi plano (de 94,4% a 92,5%). En la plutocracia baja de 87,4% a 51,5% y todavía sigue bajando al final de los 15.000 episodios.

Dos advertencias:
- **El entrenamiento de la plutocracia no ha terminado de estabilizarse.** Con más episodios es posible que las ballenas ganaran más poder; el 64,8% de la tabla principal depende de haber parado en 15.000.
- **No se puede separar aprendizaje de ruido.** El ruido de exploración baja linealmente durante todo el entrenamiento, así que la caída coincide con él. Lo que muestra la curva es que la plutocracia es sensible a cuánto se entrena; la cuadrática no.

## Cómo funciona

**Participantes.** 3 ballenas (200.000, 180.000 y 160.000 tokens), 97 ciudadanos (5.000 tokens cada uno) y un inversor externo (500.000 $, sin voto). Todos parten de la misma red neuronal inicial, para que el resultado no dependa de que los 97 ciudadanos tengan más suerte que las 3 ballenas al nacer.

**Un año.** En orden aleatorio, cada agente decide:
- qué parte de sus **dólares** dedica a *comprar tokens*, a *abrir carteras extra* o a *ahorrar*;
- qué parte de sus **tokens** dedica a *votar*, *vender*, *guardar* o *cobrar dividendos* (en el código se llama "staking", pero no bloquea tokens).

Después se mide el poder de cada bando con la regla de voto, se reparte la tesorería (25.000 tokens nuevos) según ese poder, y las comisiones del año recompran y queman tokens y pagan dividendos.

**Reglas de voto.**
- *Plutocracia*: poder = tokens votados.
- *Cuadrática*: poder = suma, sobre todas las carteras de un agente, de la raíz de los votos de cada una. Repartir los votos en N carteras multiplica el poder por la raíz de N, y de ahí el ataque Sybil.

**Aprendizaje.** Actor-critic (PyTorch) con ruido de exploración que baja durante el entrenamiento. La recompensa es el cambio de riqueza del año (dólares más tokens valorados al precio de venta).

## Parámetros del modelo

Todos están reunidos al principio de `simulador_gobernanza.py`.

| Parámetro | Valor |
|---|---|
| Ballenas / ciudadanos / inversor externo | 3 / 97 / 1 |
| Tokens iniciales | ballenas 200k, 180k, 160k; ciudadanos 5.000 |
| Dólares del inversor externo | 500.000 $ |
| Fondo de liquidez (x·y = k) | 1.000.000 tokens y 1.000.000 $ (precio inicial 1 $) |
| Comisión base por operar | 2% |
| Comisión por tamaño | + 5 × (% del fondo movido) + 5 × (% ya movido ese año); tope 99% |
| Supuesto de valoración | una posición grande se vende en tandas de como mucho el 1% del fondo |
| Coste de votar | se destruye el 2% de los tokens votados |
| Tesorería | 25.000 tokens nuevos al año, repartidos según el poder |
| Quema | hasta 10.000 $ de comisiones al año recompran y queman tokens |
| Entrada de compradores externos | 10.000 $ al año (tokens que quedan fuera de la simulación) |
| Coste de carteras extra (configuración final) | 50 $ al abrir + 5% de la riqueza del dueño por cartera y año |
| Gasto en carteras | va al bote de comisiones (no desaparece) |
| Entrenamiento | 15.000 años, en campañas de 100 (el mundo se reinicia cada campaña) |
| Test | 500 años, sin ruido |
| Red | 4 entradas, 2 capas de 32; salidas de 3 (dólares) y 4 (tokens) |
| Aprendizaje | γ = 0,95; lr = 0,002; Adam (decaimiento de pesos 1e-4); entropía 0,01; recorte de gradiente 0,5; ruido de 1,0 a 0,01 |

## Cómo reproducirlo

Requisitos: Python 3 con `numpy`, `torch` y `matplotlib` (`pip install -r requirements.txt`).

```bash
python prueba_rapida.py                       # comprobación de 30 segundos
python simulador_gobernanza.py                # configuración final, 10 semillas, 2 sistemas
python simulador_gobernanza.py --semillas 42  # una sola semilla
```

Cada simulación de 15.000 años tarda unos 12 minutos por cada pareja (cuadrática y plutocracia) corriendo a la vez. Si se interrumpe, al relanzar se salta lo ya hecho.

Experimentos del README:

| Experimento | Comando | Carpeta de resultados |
|---|---|---|
| Configuración final (defensa del 5%) | `python simulador_gobernanza.py` | `resultados/final` |
| Coste fijo de 50 $ | `python simulador_gobernanza.py --sistemas cuadratica --mantenimiento-pct 0` | `resultados/mant0pct_entrada10000` |
| Coste fijo de 1 $ | `python simulador_gobernanza.py --sistemas cuadratica --mantenimiento-pct 0 --coste-cartera 1` | `resultados/mant0pct_entrada10000_cartera1usd` |
| Sin comisión por tamaño | `python simulador_gobernanza.py --sin-comision-tamano` | `resultados/mant5pct_entrada10000_sin-comision-tamano` |
| Plutocracia sin costes (control) | `python simulador_gobernanza.py --sistemas plutocracia --mantenimiento-pct 0 --coste-cartera 1 --sin-comision-tamano` | `resultados/mant0pct_entrada10000_cartera1usd_sin-comision-tamano` |

Cada simulación guarda el CSV de los 500 años de test, el CSV del entrenamiento, las gráficas y un log. En este repositorio solo se incluyen los CSV de test (más el entrenamiento de tres semillas de `final`, que dibuja la figura 3); las gráficas por semilla y los logs se regeneran al ejecutar.

## Limitaciones

- **No es un resultado nuevo.** Que la votación cuadrática es vulnerable a identidades múltiples y que se defiende con un coste de identidad es conocido. Aquí se reproduce en un entorno de agentes que aprenden, y se aísla la condición que lo decide.
- **Depende de los parámetros elegidos.** El 5% de mantenimiento no se ha variado; no se sabe si 1% o 20% darían lo mismo. Tampoco se ha variado la desigualdad inicial.
- **El diseño se afinó mirando resultados.** La configuración final salió de exploraciones previas con las semillas 1 a 3. Las semillas 4 a 9 y 42 se lanzaron después con la configuración ya fija, pero las semillas 1 a 3 no son independientes de las decisiones de diseño. Las semillas 1 a 3 del control de 50 $ proceden de una versión anterior del código con la misma configuración, sin verificar número a número.
- **El voto no decide nada** salvo el reparto de la tesorería. No se simulan propuestas, coaliciones ni cárteles.
- **Los agentes son simples y parecidos.** Parten de la misma red, los ciudadanos también abren carteras extra y las clases del pueblo (10% / 30% / 60%) se definen cada año según la riqueza.
- **Las carteras extra también se pagan en la plutocracia**, donde no dan poder, y los agentes las abren igual. Puede perjudicar al pueblo en ese sistema.
- **Pocas semillas en algunos experimentos**, y no hay prueba de convergencia ni de equilibrio.
- **Reproducibilidad entre ordenadores.** En el mismo ordenador los resultados son idénticos; entre ordenadores el redondeo puede cambiar las últimas cifras.
- **Los costes del mercado deciden mucho en la plutocracia.** Con los costes normales las ballenas pierden sus tokens y el resultado varía mucho entre semillas; sin ellos se comporta como una plutocracia. No se probó qué coste, de los dos que se quitaron a la vez, es el responsable, ni se quitaron la comisión base del 2% ni el 2% del voto.
- **Los agentes maximizan su riqueza, no su poder.** La recompensa es el crecimiento anual de la riqueza; el poder de voto solo les da algo mediante el reparto de la tesorería. No modelan especulación ni expectativas a largo plazo.
- **El mercado simula una economía cerrada con supuestos propios** (por ejemplo, el 1% de la valoración). Sin la entrada anual de compradores externos el precio se hunde.

## Uso de IA

Desarrollado con ayuda de IA (Claude), incluida la revisión del código, la detección de errores y el diseño de los experimentos de control. El autor definió el proyecto, la pregunta, las hipótesis y las decisiones de diseño, y ejecutó las simulaciones largas en su ordenador.

## Archivos

```
simulador_gobernanza.py   el simulador (un solo archivo)
prueba_rapida.py          comprobación de que el código funciona (30 s)
requirements.txt          dependencias
graficas/                 figuras del README
resultados/               CSV de cada simulación
```
