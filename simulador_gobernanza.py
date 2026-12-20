"""
Simulador de poder de voto con tokens: votacion cuadratica frente a plutocracia.

Tres ballenas (con algo mas de la mitad de los tokens) y 97 ciudadanos, todos
agentes que aprenden (actor-critic). Cada ano compran, venden, votan y pueden
abrir carteras extra (ataque Sybil). Se mide cuanto poder de voto tiene cada bando.

USO
    python simulador_gobernanza.py                    # todo: 2 sistemas x 10 semillas
    python simulador_gobernanza.py --semillas 42      # solo la semilla 42 (los dos sistemas)
    python simulador_gobernanza.py --procesos 4       # 4 simulaciones a la vez
    python simulador_gobernanza.py --episodios 300    # prueba rapida (entrena poco)

Si lo paras, vuelve a lanzarlo: se salta las que ya estan hechas.

QUE SIMULA
    Un token de gobernanza con un fondo de liquidez (x*y=k). Cada "ano" todos los agentes
    deciden que parte de sus dolares y de sus tokens dedican a: comprar, abrir carteras
    extra (ataque Sybil), votar, vender, guardar o cobrar dividendos. Tras los votos se
    mide el poder de cada bando con la regla de voto elegida y se reparte una tesoreria
    entre los bandos segun ese poder. Los agentes aprenden (actor-critic) durante
    EPISODIOS anos de entrenamiento; despues se miden 500 anos de test, sin ruido.

COMO ESTA ORGANIZADO EL ARCHIVO
    0. Lanzador       reparte una simulacion por (sistema, semilla) en varios procesos
    1. Parametros     TODOS los numeros del modelo, con su significado
    2. Mercado        fondo x*y=k, comisiones, quema
    3. Agentes        red neuronal actor-critic y regla de poder de voto
    4. Simulacion     un ano = turnos en orden aleatorio -> poder -> tesoreria -> aprendizaje
    5. Salida         CSV de test, CSV de entrenamiento y graficas

SALIDAS (en resultados/<configuracion>/)
    resultados_<sistema>_semilla<N>.csv      500 anos de test (los resultados del proyecto)
    entrenamiento_<sistema>_semilla<N>.csv   poder del pueblo y precio en cada ano de entrenamiento
    graficas_<sistema>_semilla<N>.png        resumen visual de los 500 anos de test
    log_*.txt, resumen.csv                   registro y tabla resumen

NOTA SOBRE LOS NOMBRES
    "staking" en el codigo NO bloquea tokens: es la fraccion de tokens que cobra dividendos.

CONFIGURACION (por defecto, la configuracion final)
    --entrada-anual 10000     dolares que entran cada ano de compradores externos (0 = ninguno)
    --mantenimiento-pct 0.05  cada cartera extra cuesta 50 $ una vez, y cada ano este
                              porcentaje de la riqueza del dueno (0 = solo los 50 $ de apertura)
    --sin-gas-al-fondo        el dinero gastado en carteras extra desaparece en vez de ir al reparto
    --coste-cartera 50        dolares que cuesta abrir una cartera extra (no puede ser 0)
    --sin-comision-tamano     quita la comision que crece con el tamano de la operacion (queda el 2% base)
Para el control "sin defensa contra el Sybil": --mantenimiento-pct 0
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

parser = argparse.ArgumentParser(description="Simulador de poder de voto con tokens")
parser.add_argument("--semillas", type=int, nargs="+", default=list(range(1, 10)) + [42])
parser.add_argument("--sistemas", nargs="+", default=["cuadratica", "plutocracia"],
                    choices=["cuadratica", "plutocracia"])
parser.add_argument("--episodios", type=int, default=15000)
parser.add_argument("--procesos", type=int, default=2)
parser.add_argument("--entrada-anual", type=float, default=10000.0)
parser.add_argument("--mantenimiento-pct", type=float, default=0.05)
parser.add_argument("--coste-cartera", type=float, default=50.0)
parser.add_argument("--sin-gas-al-fondo", action="store_true")
parser.add_argument("--sin-comision-tamano", action="store_true")
parser.add_argument("--uno", nargs=2, help=argparse.SUPPRESS)   # uso interno: sistema semilla
args, _ = parser.parse_known_args()
args.gas_al_fondo = not args.sin_gas_al_fondo

es_final = (args.entrada_anual == 10000.0 and args.mantenimiento_pct == 0.05
            and args.coste_cartera == 50.0 and args.gas_al_fondo and not args.sin_comision_tamano)
nombre_config = "final" if es_final else "_".join(
    [f"mant{args.mantenimiento_pct * 100:g}pct", f"entrada{args.entrada_anual:g}"]
    + ([] if args.coste_cartera == 50.0 else [f"cartera{args.coste_cartera:g}usd"])
    + ([] if args.gas_al_fondo else ["sin-gas-al-fondo"])
    + (["sin-comision-tamano"] if args.sin_comision_tamano else []))
if args.episodios != 15000:
    nombre_config += f"_{args.episodios}episodios"
CARPETA = Path(__file__).resolve().parent / "resultados" / nombre_config
CARPETA.mkdir(parents=True, exist_ok=True)

def lanzar_todo():
    trabajos = [(sis, sem) for sem in args.semillas for sis in args.sistemas]
    pendientes = [t for t in trabajos if not (CARPETA / f"graficas_{t[0]}_semilla{t[1]}.png").exists()]
    print(f"{len(trabajos)} simulaciones, {len(trabajos) - len(pendientes)} ya hechas. Resultados en: {CARPETA}")
    extra = ["--episodios", str(args.episodios), "--entrada-anual", str(args.entrada_anual),
             "--mantenimiento-pct", str(args.mantenimiento_pct), "--coste-cartera", str(args.coste_cartera)] \
            + ([] if args.gas_al_fondo else ["--sin-gas-al-fondo"]) \
            + (["--sin-comision-tamano"] if args.sin_comision_tamano else [])
    entorno = {**os.environ, "OMP_NUM_THREADS": "1", "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
    activos, fallos, hechas, t0 = [], [], 0, time.time()
    total = len(pendientes)
    try:
        while pendientes or activos:
            while pendientes and len(activos) < max(1, args.procesos):
                sis, sem = pendientes.pop(0)
                log = open(CARPETA / f"log_{sis}_semilla{sem}.txt", "w", encoding="utf-8")
                p = subprocess.Popen([sys.executable, __file__, "--uno", sis, str(sem)] + extra,
                                     stdout=log, stderr=subprocess.STDOUT, env=entorno)
                activos.append((p, sis, sem, log))
                print(f"  empieza  {sis:<12} semilla {sem}", flush=True)
            time.sleep(1)
            for item in [x for x in activos if x[0].poll() is not None]:
                p, sis, sem, log = item
                activos.remove(item); log.close(); hechas += 1
                if p.returncode == 0:
                    mins = (time.time() - t0) / 60
                    print(f"  lista    {sis:<12} semilla {sem}   ({hechas}/{total}, faltan unos {mins / hechas * (total - hechas):.0f} min)", flush=True)
                else:
                    fallos.append(log.name)
                    print(f"  FALLO    {sis:<12} semilla {sem}   mira {log.name}", flush=True)
    finally:
        for p, *_ in activos:
            p.terminate()

    import csv
    filas = []
    for sis, sem in trabajos:
        f = CARPETA / f"resultados_{sis}_semilla{sem}.csv"
        if f.exists():
            with open(f, newline="") as fh:
                poder = [float(r["Poder_Pueblo_Pct"]) for r in csv.DictReader(fh)]
            filas.append([sis, sem, round(sum(poder) / len(poder), 1), poder[-1]])
    with open(CARPETA / "resumen.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sistema", "semilla", "poder_pueblo_medio_pct", "poder_pueblo_final_pct"])
        w.writerows(filas)
    print("\nPoder medio del pueblo en los 500 anos de test")
    for sis in args.sistemas:
        v = [x[2] for x in filas if x[0] == sis]
        if v:
            print(f"  {sis:<12} media {sum(v)/len(v):5.1f}%   (min {min(v):5.1f}, max {max(v):5.1f}, {len(v)} semillas)")
    print(f"\nResumen guardado en {CARPETA / 'resumen.csv'}")
    if fallos:
        print(f"Han fallado {len(fallos)} simulaciones, mira sus archivos log.")

if __name__ == "__main__" and not args.uno:
    lanzar_todo()
    sys.exit()

import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import csv

torch.set_num_threads(1)
SEMILLA = int(args.uno[1])
np.random.seed(SEMILLA)
torch.manual_seed(SEMILLA)

# ==========================================
# 1. PARAMETROS DEL MODELO (todos los numeros, en un solo sitio)
# ==========================================
# --- Participantes ---
N_BALLENAS = 3                       # agentes grandes, con voto
N_PUEBLO = 97                        # ciudadanos, con voto
CAP_INICIAL_BALLENAS = np.array([200000.0 * (1.0 - 0.1*(i%5)) for i in range(N_BALLENAS)], dtype=np.float32)  # tokens: 200k, 180k, 160k
CAP_INICIAL_PUEBLO = np.array([5000.0] * N_PUEBLO, dtype=np.float32)                                          # tokens por ciudadano
CAP_INICIAL_RETAIL = 500000.0        # dolares del inversor externo (sin voto)
TOKENS_INICIAL_RETAIL = 0.0
# --- Mercado (fondo de liquidez x*y=k) ---
POOL_TOKENS = 1000000.0              # tokens en el fondo al empezar (y tras cada reinicio)
POOL_USD = 1000000.0                 # dolares en el fondo -> precio inicial 1 $
TASA_COMISION = 0.02                 # comision base por operar: 2%
FACTOR_TAMANO = 0.0 if args.sin_comision_tamano else 5.0   # la comision sube FACTOR x (% del fondo movido), y x (% ya movido en el ano)
TANDA_MAX = 0.01                     # supuesto de valoracion: una posicion grande se vende en tandas de como mucho el 1% del fondo
# --- Votacion y tesoreria ---
COSTE_VOTO = 0.02                    # votar destruye el 2% de los tokens votados
RECOMPENSA_TESORERIA = 25000.0       # tokens nuevos que se reparten cada ano segun el poder de voto
QUEMA_ANUAL = 10000.0                # maximo de dolares de comisiones que cada ano recompran y queman tokens
# --- Ataque Sybil (carteras extra) ---
COSTE_CUENTA_EXTRA_USD = args.coste_cartera     # dolares por abrir cada cartera extra (opcion --coste-cartera)
# (mantenimiento anual en % de la riqueza: opcion --mantenimiento-pct; entrada externa: --entrada-anual)
# --- Aprendizaje (actor-critic) ---
EPISODIOS_ENTRENAMIENTO = args.episodios        # anos de entrenamiento
EPISODIOS_CONTINUOS = 500                       # anos de test, sin ruido de exploracion
TAMANO_CAMPANA = 100                            # el mundo se reinicia y los agentes aprenden cada 100 anos
GAMMA = 0.95                                    # descuento de recompensas futuras
LR = 0.002                                      # tasa de aprendizaje
COEF_ENTROPIA = 0.01                            # premio a explorar (evita estrategias deterministas demasiado pronto)
RUIDO_MINIMO = 0.01                             # el ruido de exploracion baja de 1.0 a este valor durante el entrenamiento
# --- Escalas para normalizar lo que ve la red ---
CAP_MAX, USD_MAX = 2000000.0, 5000000.0
EPISODIOS_TOTALES = EPISODIOS_ENTRENAMIENTO + EPISODIOS_CONTINUOS
SISTEMA_GOBERNANZA = args.uno[0]

# ==========================================
# 2. EL MERCADO (fondo x*y=k con comisiones por tamano y congestion)
# ==========================================
class Mercado:
    """Fondo de liquidez x*y=k. El precio es dolares/tokens. Cada operacion paga una comision
    que va a un bote: se reparte como dividendos y recompra tokens (quema) a fin de ano."""
    def __init__(self):
        self.tokens, self.usd = POOL_TOKENS, POOL_USD
        self.k = self.tokens * self.usd
        self.comisiones_acumuladas_usd = 0.0 
        self.precio_anterior = 1.0
        self.tendencia_precio = 0.0 
        # Volumen movido en el año (para la comisión por congestión)
        self.volumen_vendido_ano = 0.0 
        self.volumen_comprado_ano = 0.0

    def obtener_precio(self): return self.usd / self.tokens

    def valor_liquidacion(self, cantidad_tokens, tasa_comision_base=TASA_COMISION):
        """Dolares que se obtendrian al vender estos tokens (no modifica el mercado).
        Es lo que se usa para valorar la riqueza de cada agente y calcular su recompensa."""
        # Misma comisión que hacer_dumping, suponiendo que una posición grande
        # se vende poco a poco, en tandas de como mucho TANDA_MAX del mercado.
        if cantidad_tokens <= 0: return 0.0
        usd_teorico = self.usd - (self.k / (self.tokens + cantidad_tokens))
        impacto_transaccion = min(cantidad_tokens / self.tokens, TANDA_MAX)
        impacto_acumulado = self.volumen_vendido_ano / self.tokens
        tasa_real = min(0.99, tasa_comision_base + (impacto_transaccion * FACTOR_TAMANO) + (impacto_acumulado * FACTOR_TAMANO))
        return usd_teorico * (1.0 - tasa_real)

    def hacer_dumping(self, cantidad_tokens, tasa_comision_base=TASA_COMISION):
        """Vender tokens al fondo. Devuelve los dolares recibidos, ya descontada la comision."""
        if cantidad_tokens > 0:
            impacto_transaccion = cantidad_tokens / self.tokens
            # Anti-cártel: se suma lo que ya ha movido todo el mercado este año
            impacto_acumulado = self.volumen_vendido_ano / self.tokens
            
            # Multa del 500% sobre el porcentaje movido (10% volumen = 50% multa)
            tasa_real = min(0.99, tasa_comision_base + (impacto_transaccion * FACTOR_TAMANO) + (impacto_acumulado * FACTOR_TAMANO))
            
            usd_a_entregar = self.usd - (self.k / (self.tokens + cantidad_tokens))
            self.tokens += cantidad_tokens
            self.usd -= usd_a_entregar
            comision = usd_a_entregar * tasa_real
            self.comisiones_acumuladas_usd += comision
            
            # Registramos el volumen para penalizar a los que vengan detrás
            self.volumen_vendido_ano += cantidad_tokens 
            return usd_a_entregar - comision
        return 0.0

    def hacer_compra(self, cantidad_usd_maxima, tasa_comision_base=TASA_COMISION):
        """Comprar tokens con dolares. Devuelve (tokens recibidos, dolares gastados)."""
        if cantidad_usd_maxima > 0:
            impacto_transaccion = cantidad_usd_maxima / self.usd
            impacto_acumulado = self.volumen_comprado_ano / self.usd
            
            # Multa del 500% sobre el porcentaje movido
            tasa_real = min(0.99, tasa_comision_base + (impacto_transaccion * FACTOR_TAMANO) + (impacto_acumulado * FACTOR_TAMANO))
            
            usd_despues_comision = cantidad_usd_maxima * (1.0 - tasa_real)
            self.comisiones_acumuladas_usd += (cantidad_usd_maxima - usd_despues_comision)
            tokens_entregados = self.tokens - (self.k / (self.usd + usd_despues_comision))
            self.usd += usd_despues_comision
            self.tokens -= tokens_entregados
            
            self.volumen_comprado_ano += cantidad_usd_maxima
            return tokens_entregados, cantidad_usd_maxima
        return 0.0, 0.0

    def actualizar_tendencia(self):
        precio_actual = self.obtener_precio()
        self.tendencia_precio = (precio_actual - self.precio_anterior) / self.precio_anterior
        self.precio_anterior = precio_actual

    def hacer_quema(self, usd_gastar):
        """Recompra y quema: mete dolares en el fondo y saca tokens (k se mantiene)."""
        if usd_gastar > 0:
            self.usd += usd_gastar
            self.tokens = self.k / self.usd

    def preparar_nuevo_ano(self):
        """Cierra el ano: devuelve el bote de comisiones y reinicia la congestion."""
        bote = self.comisiones_acumuladas_usd
        self.comisiones_acumuladas_usd = 0.0
        # La congestión se reinicia cada año
        self.volumen_vendido_ano = 0.0
        self.volumen_comprado_ano = 0.0
        return bote

    def resetear(self):
        self.tokens, self.usd = POOL_TOKENS, POOL_USD
        self.k = self.tokens * self.usd
        self.comisiones_acumuladas_usd = 0.0
        self.precio_anterior, self.tendencia_precio = 1.0, 0.0
        self.volumen_vendido_ano = 0.0
        self.volumen_comprado_ano = 0.0

# ==========================================
# 3. AGENTES: RED ACTOR-CRITIC Y REGLA DE PODER DE VOTO
# ==========================================
class ActorCriticIA(nn.Module):
    """Red de cada agente. Entrada: precio, tendencia, sus tokens y sus dolares (normalizados).
    Salida: reparto de sus dolares (comprar / carteras extra / ahorrar), reparto de sus tokens
    (votar / vender / guardar / dividendos) y una estimacion del valor del estado (critico)."""
    def __init__(self, entradas):
        super(ActorCriticIA, self).__init__()
        self.base = nn.Sequential(nn.Linear(entradas, 32), nn.ReLU(), nn.Linear(32, 32), nn.ReLU())
        self.actor_usd = nn.Linear(32, 3)   
        self.actor_tokens = nn.Linear(32, 4) 
        self.critic_value = nn.Linear(32, 1) 

    def forward(self, x):
        carac = self.base(x)
        usd = torch.softmax(self.actor_usd(carac), dim=-1)
        tokens = torch.softmax(self.actor_tokens(carac), dim=-1)
        valor = self.critic_value(carac)
        return usd, tokens, valor

def calcular_poder(votos_gastados, n_cuentas, sistema):
    """Poder de voto de un grupo. Cuadratica: cada cartera pesa la raiz de sus votos, asi que
    repartir los votos en N carteras multiplica el poder por raiz(N). Plutocracia: suma de votos."""
    votos, N = np.maximum(np.array(votos_gastados), 0.0), np.maximum(np.array(n_cuentas), 1.0)
    votos_por_cuenta = votos / N
    if sistema == "cuadratica": return np.sum(N * np.sqrt(votos_por_cuenta)) 
    elif sistema == "plutocracia": return np.sum(votos) 
    return 0.0

# ==========================================
# 4. SIMULACION
# ==========================================
entradas_estado = 4 
cerebros_ballenas = [ActorCriticIA(entradas_estado) for _ in range(N_BALLENAS)] 
opt_b = [optim.Adam(cb.parameters(), lr=LR, weight_decay=1e-4) for cb in cerebros_ballenas]
mem_b = [{'logprobs':[], 'values':[], 'rewards':[], 'entropies':[]} for _ in range(N_BALLENAS)]

cerebros_pueblo = [ActorCriticIA(entradas_estado) for _ in range(N_PUEBLO)]
opt_p = [optim.Adam(cp.parameters(), lr=LR, weight_decay=1e-4) for cp in cerebros_pueblo]
mem_p = [{'logprobs':[], 'values':[], 'rewards':[], 'entropies':[]} for _ in range(N_PUEBLO)]

cerebro_retail = ActorCriticIA(entradas_estado)
opt_retail = optim.Adam(cerebro_retail.parameters(), lr=LR, weight_decay=1e-4)
mem_r = {'logprobs':[], 'values':[], 'rewards':[], 'entropies':[]}

# Todos los votantes nacen con la misma red. Si no, 97 ciudadanos tienen 97
# oportunidades de nacer con una buena estrategia y las ballenas solo 3.
for cerebro_votante in cerebros_ballenas + cerebros_pueblo:
    cerebro_votante.load_state_dict(cerebros_ballenas[0].state_dict())

mercado = Mercado()

cap_ballenas, cap_ciudadanos = np.copy(CAP_INICIAL_BALLENAS), np.copy(CAP_INICIAL_PUEBLO)
usd_b, usd_p = np.zeros(N_BALLENAS), np.zeros(N_PUEBLO)
cap_retail, usd_retail = TOKENS_INICIAL_RETAIL, CAP_INICIAL_RETAIL

# Arrays Dinámicos para Gráficas
hist_precio, hist_poder_b, hist_poder_p = [], [], []
hist_cap_b_total, hist_cap_p_total, hist_cap_ext = [], [], []
hist_riq_b, hist_riq_p, hist_riq_r = [], [], []
hist_top10, hist_medio30, hist_resto60 = [], [], []

print(f"=== SIMULACION {SISTEMA_GOBERNANZA} · semilla {SEMILLA} · {EPISODIOS_ENTRENAMIENTO} anos de entrenamiento ===")

# Carteras extra que cada agente mantiene de un ano a otro (si hay mantenimiento)
cuentas_extra_prev = {"b": np.zeros(N_BALLENAS), "p": np.zeros(N_PUEBLO)}

def jugar_turno(idx, cerebro, memoria, cap, usd, poder_votos, n_cuentas, staking, usd_log, tok_log, grupo):
    """Turno de una ballena o de un ciudadano. Modifica los arrays recibidos.
    1) paga el mantenimiento de sus carteras extra; 2) la red decide los repartos; 3) abre carteras
    extra, compra, vende y vota (el voto destruye COSTE_VOTO de los tokens votados); 4) guarda lo
    que necesita para aprender al final de la campana."""
    if args.mantenimiento_pct > 0:
        # Mantenimiento: cada cartera extra cuesta un % de la riqueza del dueno, cada ano.
        # Si no puede pagarlo (solo se paga con dolares), cierra las que no puede mantener.
        extra_previas = cuentas_extra_prev[grupo][idx]
        if extra_previas > 0:
            riq = usd[idx] + cap[idx] * mercado.obtener_precio()
            debido = extra_previas * args.mantenimiento_pct * riq
            pagado = min(debido, usd[idx])
            usd[idx] -= pagado
            mercado.comisiones_acumuladas_usd += pagado
            cuentas_extra_prev[grupo][idx] = extra_previas * (pagado / debido) if debido > 0 else extra_previas
    estado = torch.tensor([precio_norm, mercado.tendencia_precio, cap[idx]/CAP_MAX, usd[idx]/USD_MAX], dtype=torch.float32)
    usd_puro, tok_puro, val = cerebro(estado)
    usd_log[idx], tok_log[idx] = usd_puro, tok_puro

    if es_entrenamiento and ruido_actual > 0:
        usd_act = torch.softmax(torch.log(usd_puro+1e-5) + torch.randn_like(usd_puro) * ruido_actual, dim=-1)
        tok_act = torch.softmax(torch.log(tok_puro+1e-5) + torch.randn_like(tok_puro) * ruido_actual, dim=-1)
    else: usd_act, tok_act = usd_puro, tok_puro

    pcts_usd = usd_act.detach().numpy()
    pcts_tokens = tok_act.detach().numpy()

    gasto_sybil = usd[idx] * pcts_usd[1]
    nuevas = gasto_sybil / COSTE_CUENTA_EXTRA_USD
    if args.mantenimiento_pct > 0:
        n_cuentas[idx] = 1.0 + cuentas_extra_prev[grupo][idx] + nuevas
        cuentas_extra_prev[grupo][idx] = n_cuentas[idx] - 1.0
    else:
        n_cuentas[idx] = 1.0 + nuevas
    if args.gas_al_fondo: mercado.comisiones_acumuladas_usd += gasto_sybil
    gasto_compra = usd[idx] * pcts_usd[0]

    poder_votos[idx] = pcts_tokens[0] * cap[idx]
    dump = pcts_tokens[1] * cap[idx]
    # Ojo: el "staking" de este modelo no bloquea tokens; es la fracción que cobra dividendos
    staking[idx] = pcts_tokens[3] * cap[idx]

    usd[idx] -= (gasto_sybil + gasto_compra)
    cap[idx] -= (dump + poder_votos[idx] * COSTE_VOTO)
    usd[idx] += mercado.hacer_dumping(dump, TASA_COMISION)
    tokens_comprados, _ = mercado.hacer_compra(gasto_compra, TASA_COMISION)
    cap[idx] += tokens_comprados

    if es_entrenamiento:
        logprob = torch.sum(tok_act.detach() * torch.log(tok_puro+1e-8)) + torch.sum(usd_act.detach() * torch.log(usd_puro+1e-8))
        memoria['logprobs'].append(logprob)
        memoria['values'].append(val)
        memoria['entropies'].append(-torch.sum(tok_puro * torch.log(tok_puro+1e-8)) - torch.sum(usd_puro * torch.log(usd_puro+1e-8)))

# Un "ano" (episodio) = turnos de todos en orden aleatorio -> poder de voto -> reparto de la tesoreria
# -> comisiones (quema y dividendos) -> entrada externa -> recompensa; cada 100 anos, aprendizaje.
hist_entr_poder_p, hist_entr_precio = [], []   # poder del pueblo y precio en cada ano de entrenamiento
for ep in range(EPISODIOS_TOTALES):
    es_entrenamiento = ep < EPISODIOS_ENTRENAMIENTO
    if es_entrenamiento and ep % 100 == 0:
        print(f"\rEntrenando... {ep:,}/{EPISODIOS_ENTRENAMIENTO:,} ({ep/EPISODIOS_ENTRENAMIENTO:.0%})".replace(",", "."), end="", flush=True)
    ruido_actual = max(RUIDO_MINIMO, 1.0 * (1 - ep/EPISODIOS_ENTRENAMIENTO)) if es_entrenamiento else 0.0 
    
    if es_entrenamiento and ep % TAMANO_CAMPANA == 0:
        cap_ballenas, cap_ciudadanos = np.copy(CAP_INICIAL_BALLENAS), np.copy(CAP_INICIAL_PUEBLO)
        usd_b, usd_p = np.zeros(N_BALLENAS), np.zeros(N_PUEBLO)
        cap_retail, usd_retail = TOKENS_INICIAL_RETAIL, CAP_INICIAL_RETAIL
        mercado.resetear(); cuentas_extra_prev["b"][:] = 0; cuentas_extra_prev["p"][:] = 0
        for i in range(N_BALLENAS): mem_b[i] = {k:[] for k in mem_b[i]}
        for j in range(N_PUEBLO): mem_p[j] = {k:[] for k in mem_p[j]}
        mem_r = {k:[] for k in mem_r}
        
    elif ep == EPISODIOS_ENTRENAMIENTO:
        print("\n--- FIN FASE 1: IAs Entrenadas. Arranca Fase 2 ---")
        cap_ballenas, cap_ciudadanos = np.copy(CAP_INICIAL_BALLENAS), np.copy(CAP_INICIAL_PUEBLO)
        usd_b, usd_p = np.zeros(N_BALLENAS), np.zeros(N_PUEBLO)
        cap_retail, usd_retail = TOKENS_INICIAL_RETAIL, CAP_INICIAL_RETAIL
        mercado.resetear(); cuentas_extra_prev["b"][:] = 0; cuentas_extra_prev["p"][:] = 0
            
    precio_actual = mercado.obtener_precio()
    precio_norm = min(precio_actual, 10.0) 
    
    liq_antigua_b = np.array([mercado.valor_liquidacion(t, TASA_COMISION) for t in cap_ballenas])
    liq_antigua_p = np.array([mercado.valor_liquidacion(t, TASA_COMISION) for t in cap_ciudadanos])
    liq_antigua_r = mercado.valor_liquidacion(cap_retail, TASA_COMISION)
    
    riqueza_antigua_b = usd_b + liq_antigua_b
    riqueza_antigua_p = usd_p + liq_antigua_p
    riqueza_antigua_r = usd_retail + liq_antigua_r

    nuevo_cap_ballenas = cap_ballenas.copy()
    nuevo_cap_ciudadanos = cap_ciudadanos.copy()
    nuevo_cap_retail = cap_retail
    usd_b_nuevo = usd_b.copy()
    usd_p_nuevo = usd_p.copy()
    usd_r_nuevo = usd_retail
    
    poder_votos_b, N_cuentas_b, staking_b = np.zeros(N_BALLENAS), np.ones(N_BALLENAS), np.zeros(N_BALLENAS)
    poder_votos_p, N_cuentas_p, staking_p = np.zeros(N_PUEBLO), np.ones(N_PUEBLO), np.zeros(N_PUEBLO)
    staking_r = 0.0
    
    usd_puro_b_log, tok_puro_b_log = [None]*N_BALLENAS, [None]*N_BALLENAS
    usd_puro_p_log, tok_puro_p_log = [None]*N_PUEBLO, [None]*N_PUEBLO
    usd_puro_r_log, tok_puro_r_log = None, None

    orden_turnos = [('retail', 0)] + [('ballena', i) for i in range(N_BALLENAS)] + [('pueblo', j) for j in range(N_PUEBLO)]
    np.random.shuffle(orden_turnos)

    for tipo, idx in orden_turnos:
        if tipo == 'retail':
            estado_r = torch.tensor([precio_norm, mercado.tendencia_precio, nuevo_cap_retail/CAP_MAX, usd_r_nuevo/USD_MAX], dtype=torch.float32)
            usd_puro_r, tok_puro_r, val_r = cerebro_retail(estado_r)
            usd_puro_r_log, tok_puro_r_log = usd_puro_r, tok_puro_r
            
            if es_entrenamiento and ruido_actual > 0:
                usd_act_r = torch.softmax(torch.log(usd_puro_r+1e-5) + torch.randn_like(usd_puro_r) * ruido_actual, dim=-1)
                tok_act_r = torch.softmax(torch.log(tok_puro_r+1e-5) + torch.randn_like(tok_puro_r) * ruido_actual, dim=-1)
            else: usd_act_r, tok_act_r = usd_puro_r, tok_puro_r
            
            pcts_usd_r = usd_act_r.detach().numpy()
            pcts_tokens_r = tok_act_r.detach().numpy()
            
            gasto_compra_r = pcts_usd_r[0] * usd_r_nuevo
            dump_r = pcts_tokens_r[1] * nuevo_cap_retail 
            staking_r = pcts_tokens_r[3] * nuevo_cap_retail 

            usd_r_nuevo -= gasto_compra_r
            nuevo_cap_retail -= dump_r
            usd_obtenidos = mercado.hacer_dumping(dump_r, TASA_COMISION)
            usd_r_nuevo += usd_obtenidos
            tokens_comprados, _ = mercado.hacer_compra(gasto_compra_r, TASA_COMISION)
            nuevo_cap_retail += tokens_comprados

            if es_entrenamiento:
                logprob_r = torch.sum(tok_act_r.detach() * torch.log(tok_puro_r+1e-8)) + torch.sum(usd_act_r.detach() * torch.log(usd_puro_r+1e-8))
                mem_r['logprobs'].append(logprob_r)
                mem_r['values'].append(val_r)
                mem_r['entropies'].append(-torch.sum(tok_puro_r * torch.log(tok_puro_r+1e-8)) - torch.sum(usd_puro_r * torch.log(usd_puro_r+1e-8)))

        elif tipo == 'ballena':
            jugar_turno(idx, cerebros_ballenas[idx], mem_b[idx], nuevo_cap_ballenas, usd_b_nuevo,
                        poder_votos_b, N_cuentas_b, staking_b, usd_puro_b_log, tok_puro_b_log, 'b')
        elif tipo == 'pueblo':
            jugar_turno(idx, cerebros_pueblo[idx], mem_p[idx], nuevo_cap_ciudadanos, usd_p_nuevo,
                        poder_votos_p, N_cuentas_p, staking_p, usd_puro_p_log, tok_puro_p_log, 'p')

    poder_final_b = calcular_poder(poder_votos_b, N_cuentas_b, SISTEMA_GOBERNANZA)
    poder_final_p = calcular_poder(poder_votos_p, N_cuentas_p, SISTEMA_GOBERNANZA)
    
    poder_total = poder_final_b + poder_final_p + 1e-8
    # Dentro de cada bando, el premio se reparte según el poder de cada agente
    # en el sistema elegido (en la cuadrática, por raíz; en plutocracia, por tokens).
    def pesos_premio(votos, cuentas):
        return np.array([calcular_poder([v], [n], SISTEMA_GOBERNANZA) for v, n in zip(votos, cuentas)])
    pesos_b, pesos_p = pesos_premio(poder_votos_b, N_cuentas_b), pesos_premio(poder_votos_p, N_cuentas_p)
    if np.sum(pesos_b) > 0: nuevo_cap_ballenas += (pesos_b / np.sum(pesos_b)) * (RECOMPENSA_TESORERIA * (poder_final_b / poder_total))
    if np.sum(pesos_p) > 0: nuevo_cap_ciudadanos += (pesos_p / np.sum(pesos_p)) * (RECOMPENSA_TESORERIA * (poder_final_p / poder_total))

    bote_dividendos = mercado.preparar_nuevo_ano()
    # La recompra y quema se paga con las comisiones del año; el resto va a dividendos.
    usd_quema = min(QUEMA_ANUAL, bote_dividendos)
    bote_dividendos -= usd_quema
    total_staked = np.sum(staking_b) + np.sum(staking_p) + staking_r + 1e-8
    if bote_dividendos > 0:
        usd_b_nuevo += (staking_b / total_staked) * bote_dividendos
        usd_p_nuevo += (staking_p / total_staked) * bote_dividendos
        usd_r_nuevo += (staking_r / total_staked) * bote_dividendos
        
    mercado.hacer_quema(usd_quema)
    if args.entrada_anual > 0:
        # compradores externos: compran tokens y se los quedan fuera de la simulacion
        mercado.hacer_compra(args.entrada_anual, TASA_COMISION)
        mercado.volumen_comprado_ano = 0.0
    mercado.actualizar_tendencia()
    precio_final = mercado.obtener_precio()
    
    if es_entrenamiento:
        hist_entr_poder_p.append(poder_final_p / poder_total * 100)
        hist_entr_precio.append(precio_final)
        liq_b = np.array([mercado.valor_liquidacion(t, TASA_COMISION) for t in nuevo_cap_ballenas])
        liq_p = np.array([mercado.valor_liquidacion(t, TASA_COMISION) for t in nuevo_cap_ciudadanos])
        liq_r = mercado.valor_liquidacion(nuevo_cap_retail, TASA_COMISION)
        
        rew_b = np.clip((usd_b_nuevo + liq_b - riqueza_antigua_b) / (riqueza_antigua_b + 1e-8), -1.0, 1.0)
        rew_p = np.clip((usd_p_nuevo + liq_p - riqueza_antigua_p) / (riqueza_antigua_p + 1e-8), -1.0, 1.0)
        rew_r = np.clip(((usd_r_nuevo + liq_r) - riqueza_antigua_r) / (riqueza_antigua_r + 1e-8), -1.0, 1.0)

        for i in range(N_BALLENAS): mem_b[i]['rewards'].append(rew_b[i])
        for j in range(N_PUEBLO): mem_p[j]['rewards'].append(rew_p[j])
        mem_r['rewards'].append(rew_r)

        if (ep + 1) % TAMANO_CAMPANA == 0:
            def update_actor_critic(memoria, optimizador, cerebro):
                R, returns = 0, []
                for r in reversed(memoria['rewards']):
                    R = r + GAMMA * R
                    returns.insert(0, R)
                returns = torch.tensor(returns, dtype=torch.float32)
                returns = (returns - returns.mean()) / (returns.std() + 1e-8)
                
                values = torch.stack(memoria['values']).squeeze()
                advantages = returns - values.detach() 
                
                logprobs = torch.stack(memoria['logprobs']).squeeze()
                actor_loss = -(logprobs * advantages).mean()
                critic_loss = nn.MSELoss()(values, returns)
                entropy_loss = -COEF_ENTROPIA * torch.stack(memoria['entropies']).mean()
                
                total_loss = actor_loss + critic_loss + entropy_loss
                optimizador.zero_grad(); total_loss.backward(); nn.utils.clip_grad_norm_(cerebro.parameters(), 0.5); optimizador.step()
                for k in memoria: memoria[k].clear()

            for i in range(N_BALLENAS): update_actor_critic(mem_b[i], opt_b[i], cerebros_ballenas[i])
            for j in range(N_PUEBLO): update_actor_critic(mem_p[j], opt_p[j], cerebros_pueblo[j])
            update_actor_critic(mem_r, opt_retail, cerebro_retail)
    
    cap_ballenas, cap_ciudadanos = np.maximum(nuevo_cap_ballenas, 0.0), np.maximum(nuevo_cap_ciudadanos, 0.0)
    usd_b, usd_p = np.maximum(usd_b_nuevo, 0.0), np.maximum(usd_p_nuevo, 0.0)
    cap_retail, usd_retail = max(nuevo_cap_retail, 0.0), max(usd_r_nuevo, 0.0)
    
    if not es_entrenamiento:
        hist_precio.append(precio_final)
        hist_poder_b.append(poder_final_b)
        hist_poder_p.append(poder_final_p)
        
        hist_cap_b_total.append(np.sum(cap_ballenas))
        
        hist_cap_p_total.append(np.sum(cap_ciudadanos))

        # Riqueza = dólares + tokens a precio de mercado
        riq_pueblo = usd_p + cap_ciudadanos * precio_final
        hist_riq_b.append(np.sum(usd_b + cap_ballenas * precio_final))
        hist_riq_p.append(np.sum(riq_pueblo))
        hist_riq_r.append(usd_retail + cap_retail * precio_final)

        # Clases según la riqueza que tiene cada ciudadano ESE año
        idx_alta = max(1, int(N_PUEBLO * 0.10))
        idx_media = max(1, int(N_PUEBLO * 0.40))
        de_rico_a_pobre = np.argsort(-riq_pueblo, kind="stable")
        ordenada = riq_pueblo[de_rico_a_pobre] / (np.sum(riq_pueblo) + 1e-8) * 100
        hist_top10.append(np.sum(ordenada[:idx_alta]))
        hist_medio30.append(np.sum(ordenada[idx_alta:idx_media]))
        hist_resto60.append(np.sum(ordenada[idx_media:]))

        hist_cap_ext.append(cap_retail)

        ep_real = ep - EPISODIOS_ENTRENAMIENTO
        if ep_real % 50 == 0:
            print(f"\n{'-'*65}")
            print(f"--- AÑO {ep_real} | SISTEMA: {SISTEMA_GOBERNANZA.upper()} ---")
            
            cmp_r = usd_puro_r_log.detach().numpy()[0]*100; aho_r = usd_puro_r_log.detach().numpy()[2]*100
            tok_r = tok_puro_r_log.detach().numpy()*100
            print(f"🌐 RETAIL (IA) -> USD(Cmp:{cmp_r:>4.1f}% Aho:{aho_r:>4.1f}%) | Tok(Ven:{tok_r[1]:>4.1f}% Stk:{tok_r[3]:>4.1f}%)")
            print(f"💰 PRECIO DEL TOKEN: {precio_final:.3f} USD\n")
            
            # Print de Ballenas 100% Dinámico
            for idx in range(min(N_BALLENAS, 5)): # Imprime máximo 5 para no saturar la consola
                usd = usd_puro_b_log[idx].detach().numpy() * 100
                tok = tok_puro_b_log[idx].detach().numpy() * 100
                cuentas = N_cuentas_b[idx]
                print(f"🐋 Ballena {idx+1:<5} -> USD(Cmp:{usd[0]:>4.1f}% Gas:{usd[1]:>4.1f}% Aho:{usd[2]:>4.1f}%) | Tok(Vot:{tok[0]:>4.1f}% Ven:{tok[1]:>4.1f}% Hld:{tok[2]:>4.1f}% Stk:{tok[3]:>4.1f}%) | Cuentas: {cuentas:>3.0f}")
            if N_BALLENAS > 5: print(f"   ...y {N_BALLENAS - 5} ballenas más.")
            
            print("")
            nombres_clases = ["Alta (10%)", "Media (30%)", "Baja (60%)"]
            indices = [de_rico_a_pobre[:idx_alta], de_rico_a_pobre[idx_alta:idx_media], de_rico_a_pobre[idx_media:]]
            for c, grupo in enumerate(indices):
                if len(grupo) == 0: continue
                usd = np.mean([usd_puro_p_log[j].detach().numpy() for j in grupo], axis=0) * 100
                tok = np.mean([tok_puro_p_log[j].detach().numpy() for j in grupo], axis=0) * 100
                cuentas = np.mean(N_cuentas_p[grupo])
                print(f"👥 Pueblo {nombres_clases[c]:<12} -> USD(Cmp:{usd[0]:>4.1f}% Gas:{usd[1]:>4.1f}% Aho:{usd[2]:>4.1f}%) | Tok(Vot:{tok[0]:>4.1f}% Ven:{tok[1]:>4.1f}% Hld:{tok[2]:>4.1f}% Stk:{tok[3]:>4.1f}%) | Cuentas: {cuentas:>3.0f}")
                
            poder_total_print = poder_final_b + poder_final_p + 1e-8
            print(f"\n🏛️ Poder de Gobernanza -> Ballenas: {poder_final_b/poder_total_print*100:.1f}% | Pueblo: {poder_final_p/poder_total_print*100:.1f}%")

# ==========================================
# 5. SALIDA: CSV Y GRAFICAS FINALES
# ==========================================
poder_tot = np.array(hist_poder_b) + np.array(hist_poder_p) + 1e-8
pct_b = np.array(hist_poder_b) / poder_tot * 100
pct_p = np.array(hist_poder_p) / poder_tot * 100

nombre_archivo = CARPETA / f"resultados_{SISTEMA_GOBERNANZA}_semilla{SEMILLA}.csv"
with open(nombre_archivo, mode='w', newline='') as archivo_csv:
    writer = csv.writer(archivo_csv)
    writer.writerow([
        "Ano", "Precio_USD", "Tokens_Total_Ballenas", "Tokens_Total_Pueblo", "Tokens_Retail_IA",
        "Poder_Ballenas_Pct", "Poder_Pueblo_Pct",
        "Riqueza_Ballenas_USD", "Riqueza_Pueblo_USD", "Riqueza_Retail_USD",
        "Pueblo_Pct_10_mas_rico", "Pueblo_Pct_30_intermedio", "Pueblo_Pct_60_mas_pobre"
    ])
    for i in range(len(hist_precio)):
        writer.writerow([
            i, round(hist_precio[i], 4), round(hist_cap_b_total[i], 2), round(float(hist_cap_p_total[i]), 2),
            round(hist_cap_ext[i], 2), round(pct_b[i], 2), round(pct_p[i], 2),
            round(hist_riq_b[i], 2), round(hist_riq_p[i], 2), round(hist_riq_r[i], 2),
            round(hist_top10[i], 2), round(hist_medio30[i], 2), round(hist_resto60[i], 2)
        ])

# Lo que pasa durante el entrenamiento (cada ano, de todas las campanas seguidas): para ver si los agentes aprenden
with open(CARPETA / f"entrenamiento_{SISTEMA_GOBERNANZA}_semilla{SEMILLA}.csv", mode='w', newline='') as archivo_csv:
    writer = csv.writer(archivo_csv)
    writer.writerow(["Episodio", "Ano_de_campana", "Poder_Pueblo_Pct", "Precio_USD"])
    for i, (p, pr) in enumerate(zip(hist_entr_poder_p, hist_entr_precio)):
        writer.writerow([i, i % TAMANO_CAMPANA, round(p, 2), round(pr, 4)])

fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(13, 9))
fig.suptitle(f'{SISTEMA_GOBERNANZA.capitalize()} · semilla {SEMILLA}')

ax1.plot(pct_b, label='Ballenas', color='#c0392b', linestyle='--')
ax1.plot(pct_p, label='Pueblo', color='#27ae60')
ax1.axhline(50, color='gray', linestyle=':', alpha=0.7)
ax1.set_ylim(-2, 102)
ax1.set_title('Poder político (%)'); ax1.legend(); ax1.grid(alpha=0.3)

ax2.plot(np.array(hist_riq_b) / 1e3, label=f'Ballenas ({N_BALLENAS})', color='#A93226', linewidth=2)
ax2.plot(np.array(hist_riq_p) / 1e3, label=f'Pueblo ({N_PUEBLO})', color='#27ae60', linewidth=2)
ax2.plot(np.array(hist_riq_r) / 1e3, label='Retail', color='#f39c12', linewidth=2, linestyle=':')
ax2.set_title('Riqueza por grupo (miles de $, dólares + tokens)'); ax2.legend(); ax2.grid(alpha=0.3)

ax3.plot(hist_top10, label='10% más rico', color='#196F3D', linewidth=2)
ax3.plot(hist_medio30, label='30% intermedio', color='#2ECC71', linewidth=2)
ax3.plot(hist_resto60, label='60% más pobre', color='#82C99D', linewidth=2, linestyle='--')
ax3.set_ylim(-2, 102)
ax3.set_title('Reparto de la riqueza dentro del pueblo (%)'); ax3.legend(); ax3.grid(alpha=0.3)

ax4.plot(hist_precio, color='#34495e', linewidth=2)
ax4.set_title('Precio del token (USD)'); ax4.grid(alpha=0.3)
for ax in (ax1, ax2, ax3, ax4): ax.set_xlabel('Año')

plt.tight_layout()
plt.savefig(CARPETA / f"graficas_{SISTEMA_GOBERNANZA}_semilla{SEMILLA}.png", dpi=150)
plt.close(fig)
