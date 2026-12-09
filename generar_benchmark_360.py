# Script wrapper que apunta al generador maestro
import subprocess
import sys

if __name__ == "__main__":
    subprocess.run([sys.executable, "generar_benchmark_integral_completo.py"], check=True)
