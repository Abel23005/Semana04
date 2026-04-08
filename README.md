# Consulta ONPE - Miembro de Mesa

Script para consultar una lista de DNIs en el portal ONPE y generar un Excel con:

- DNI
- Miembro de mesa (SI/NO)
- Ubicación (Región / Provincia / Distrito)
- Dirección del local de votación

Portal usado: [https://consultaelectoral.onpe.gob.pe/inicio](https://consultaelectoral.onpe.gob.pe/inicio)

## Estructura

- `app/main.py`: script principal.
- `input/dnis.txt`: lista de DNIs (uno por línea).
- `output/resultados_onpe.xlsx`: archivo de salida (se genera al ejecutar).
- `Dockerfile`
- `Dockerfile.optimizado`
- `Dockerfile.multistage`

## Requisitos (ejecución local)

- Python 3.11 o superior.

## Instalación local

```bash
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Ejecución local

1. Edita `input/dnis.txt` con tus DNIs (uno por línea).
2. Ejecuta:

```bash
python app/main.py --input input/dnis.txt --output output/resultados_onpe.xlsx
```

Archivo generado:

- `output/resultados_onpe.xlsx`

## Uso con Docker

### 1) Dockerfile base

```bash
docker build -t onpe-consulta:base -f Dockerfile .
docker run --rm -v $(pwd)/output:/app/output onpe-consulta:base
```

### 2) Dockerfile optimizado

```bash
docker build -t onpe-consulta:opt -f Dockerfile.optimizado .
docker run --rm -v $(pwd)/output:/app/output onpe-consulta:opt
```

### 3) Dockerfile multistage

```bash
docker build -t onpe-consulta:multi -f Dockerfile.multistage .
docker run --rm -v $(pwd)/output:/app/output onpe-consulta:multi
```

> En PowerShell de Windows, puedes usar:
>
> `-v ${PWD}/output:/app/output`

## Formatos de entrada soportados

- `.txt` y `.csv`: un DNI por línea.
- `.xlsx` / `.xls`: columna `dni` (o primera columna si no existe `dni`).

Ejemplo:

```bash
python app/main.py --input input/mis_dnis.xlsx --output output/reporte.xlsx
```

## URL del repositorio

- Reemplazar por tu repositorio real: `https://github.com/tu-usuario/tu-repo`
