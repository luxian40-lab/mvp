# Dependencias runtime vs desarrollo (bloque 7b)

- **Producción (Elastic Beanstalk):** solo `requirements.txt` (comportamiento por defecto de la plataforma Python + `deploy*.ps1` / `eb_precheck_main.ps1`).
- **CI y entorno local con tests:** `pip install -r requirements-dev.txt` (incluye `-r requirements.txt` + pytest, factory-boy, pytest-socket, pytest-playwright).
- **Lock de runtime:** `requirements-constraints.txt` se regenera con `scripts/run_pip_compile.ps1` a partir de `requirements.txt` (no incluye dev).
- **Otros archivos:** `requirements.docker.txt` / `requirements.loose.txt` son alternativas históricas; EB no los usa.
- **Cobertura manual:** `coverage` sigue fuera del repo; instalar aparte si hace falta medir ramas (ver `docs/PLAN_MODULARIDAD_EKI.md`).