"""[024] Black-Scholes por diferencias finitas: genera reports/e024_bs_pde.json y las figuras."""
import matplotlib

matplotlib.use("Agg")

from qr.studies.e024_bs_pde import make_figures, run

if __name__ == "__main__":
    s = run()
    print(f"analítica {s['analitica']:.6f}")
    for p in make_figures():
        print(p)
