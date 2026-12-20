"""
Prueba rapida del simulador (menos de un minuto). Sirve para comprobar que el codigo sigue
funcionando y dando los mismos resultados despues de tocarlo.

USO
    python prueba_rapida.py

Que hace
    1. Copia simulador_gobernanza.py a una carpeta temporal (no ensucia tu carpeta).
    2. Lo lanza con 300 episodios y la semilla 1, los dos sistemas, configuracion final.
    3. Comprueba que los archivos existen y que los datos son coherentes.
    4. Compara el poder medio del pueblo con los valores de referencia.

Sobre la tolerancia: con la misma maquina y las mismas versiones de Python y PyTorch los
resultados son identicos. Entre maquinas, el redondeo puede cambiar las ultimas cifras, asi
que se admite una diferencia de 1 punto en la media del poder del pueblo.
"""
import csv, shutil, subprocess, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EPISODIOS, SEMILLA = 300, 1
# Referencia (300 episodios, semilla 1, configuracion final), medida en dos ordenadores distintos
REFERENCIA = {"cuadratica": 96.6, "plutocracia": 69.7}
TOLERANCIA = 1.0

def leer(ruta):
    with open(ruta, newline="") as f:
        return list(csv.DictReader(f))

def main():
    fallos = []
    def comprobar(condicion, mensaje):
        print(("  ok     " if condicion else "  FALLO  ") + mensaje)
        if not condicion: fallos.append(mensaje)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(AQUI / "simulador_gobernanza.py", tmp)
        print(f"Lanzando {EPISODIOS} episodios, semilla {SEMILLA}, en una carpeta temporal...")
        r = subprocess.run([sys.executable, "simulador_gobernanza.py", "--episodios", str(EPISODIOS),
                            "--semillas", str(SEMILLA)], cwd=tmp, capture_output=True, text=True)
        comprobar(r.returncode == 0, "el simulador termina sin errores")
        if r.returncode != 0:
            print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)

        carpeta = tmp / "resultados" / f"final_{EPISODIOS}episodios"
        for sis in ("cuadratica", "plutocracia"):
            print(f"\n{sis}")
            res = carpeta / f"resultados_{sis}_semilla{SEMILLA}.csv"
            ent = carpeta / f"entrenamiento_{sis}_semilla{SEMILLA}.csv"
            gra = carpeta / f"graficas_{sis}_semilla{SEMILLA}.png"
            for archivo in (res, ent, gra):
                comprobar(archivo.exists(), f"existe {archivo.name}")
            if not (res.exists() and ent.exists()):
                print("  -> Falta algun archivo. Si falta entrenamiento_*.csv, tu simulador_gobernanza.py es una\n"
                      "     version anterior: sustituyelo por la ultima y vuelve a lanzar la prueba.")
                continue
            filas = leer(res)
            comprobar(len(filas) == 500, f"500 anos de test (hay {len(filas)})")
            comprobar(len(leer(ent)) == EPISODIOS, f"{EPISODIOS} anos de entrenamiento registrados")
            valores = [float(x) for fila in filas for x in fila.values()]
            comprobar(all(v == v for v in valores), "no hay valores vacios (NaN)")
            poder = [float(f["Poder_Pueblo_Pct"]) for f in filas]
            comprobar(all(0 <= p <= 100 for p in poder), "el poder del pueblo esta siempre entre 0 y 100")
            comprobar(all(abs(float(f["Poder_Pueblo_Pct"]) + float(f["Poder_Ballenas_Pct"]) - 100) < 0.05 for f in filas),
                      "poder del pueblo + poder de las ballenas = 100")
            comprobar(all(float(f["Precio_USD"]) > 0 for f in filas), "el precio es siempre positivo")
            media = sum(poder) / len(poder)
            comprobar(abs(media - REFERENCIA[sis]) <= TOLERANCIA,
                      f"poder medio del pueblo {media:.1f}% (referencia {REFERENCIA[sis]}% +-{TOLERANCIA})")

    print()
    if fallos:
        print(f"FALLARON {len(fallos)} comprobaciones."); sys.exit(1)
    print("Todo correcto.")

if __name__ == "__main__":
    main()
