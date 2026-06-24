import re
import unicodedata
from collections import Counter

import pandas as pd
import numpy as np
from openai import OpenAI
from pypdf import PdfReader
from docx import Document

from backend.services.ml_analyzer import hacer_prediccion, hacer_clustering


from dotenv import load_dotenv
import os

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key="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"
)

def quitar_acentos(texto):
    texto = str(texto).lower()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return texto.strip()


def cargar_csv_excel(file):
    nombre = file.filename.lower()

    if nombre.endswith(".csv"):
        df = pd.read_csv(file.file)
    elif nombre.endswith(".xlsx"):
        df = pd.read_excel(file.file)
    else:
        raise Exception("Formato tabular no soportado")

    df = df.dropna(how="all")
    df = df.dropna(axis=1, how="all")
    df = df.replace([np.inf, -np.inf], np.nan)
    df.columns = [str(col).strip() for col in df.columns]

    return {
        "tipo": "tabla",
        "nombre": file.filename,
        "data": df.reset_index(drop=True)
    }


def cargar_pdf(file):
    reader = PdfReader(file.file)
    texto = ""

    for page in reader.pages:
        contenido = page.extract_text()
        if contenido:
            texto += contenido + "\n"

    if not texto.strip():
        raise Exception("No se pudo extraer texto del PDF.")

    return {
        "tipo": "texto",
        "nombre": file.filename,
        "data": texto
    }


def cargar_word(file):
    doc = Document(file.file)
    texto = ""

    for parrafo in doc.paragraphs:
        if parrafo.text.strip():
            texto += parrafo.text + "\n"

    if not texto.strip():
        raise Exception("No se pudo extraer texto del Word.")

    return {
        "tipo": "texto",
        "nombre": file.filename,
        "data": texto
    }


def cargar_archivo(file):
    nombre = file.filename.lower()

    if nombre.endswith(".csv") or nombre.endswith(".xlsx"):
        return cargar_csv_excel(file)

    if nombre.endswith(".pdf"):
        return cargar_pdf(file)

    if nombre.endswith(".docx"):
        return cargar_word(file)

    raise Exception("Formato no soportado. Usa CSV, Excel, PDF o Word.")


def encontrar_columna_por_alias(df, aliases, numerica=None):
    columnas = df.columns

    if numerica is True:
        columnas = df.select_dtypes(include="number").columns
    elif numerica is False:
        columnas = df.select_dtypes(exclude="number").columns

    for alias in aliases:
        alias_norm = quitar_acentos(alias)

        for col in columnas:
            col_norm = quitar_acentos(col)

            if alias_norm == col_norm or alias_norm in col_norm or col_norm in alias_norm:
                return col

    return None


def encontrar_columna_por_pregunta(df, pregunta, numerica=None):
    pregunta_norm = quitar_acentos(pregunta)

    aliases = {
        "ventas": ["ventas", "venta", "sales"],
        "mes": ["mes", "month"],
        "sucursal": ["sucursal", "sucursales", "branch"],
        "categoria": ["categoria", "categoría", "category"],
        "equipo": ["equipo", "club", "team"],
        "producto": ["producto", "product"],
        "cliente": ["cliente", "clientes", "client"],
        "goles en contra": ["goles en contra", "gc", "goals against"],
        "goles a favor": ["goles a favor", "gf", "goals for"],
        "puntos": ["puntos", "pts", "points"],
        "ganancia": ["ganancia", "ganancias", "profit"],
        "gastos": ["gastos", "expenses"]
    }

    for _, palabras in aliases.items():
        if any(quitar_acentos(p) in pregunta_norm for p in palabras):
            col = encontrar_columna_por_alias(df, palabras, numerica)
            if col:
                return col

    columnas = df.columns

    if numerica is True:
        columnas = df.select_dtypes(include="number").columns
    elif numerica is False:
        columnas = df.select_dtypes(exclude="number").columns

    palabras_pregunta = pregunta_norm.split()

    mejor_col = None
    mejor_score = 0

    for col in columnas:
        col_norm = quitar_acentos(col)
        score = sum(1 for palabra in palabras_pregunta if palabra in col_norm)

        if score > mejor_score:
            mejor_score = score
            mejor_col = col

    return mejor_col


def detectar_filtro_en_pregunta(df, pregunta):
    pregunta_norm = quitar_acentos(pregunta)

    columnas_texto = df.select_dtypes(exclude="number").columns

    mejor_col = None
    mejor_valor = None

    for col in columnas_texto:
        valores = df[col].dropna().astype(str).unique()

        for valor in valores:
            valor_norm = quitar_acentos(valor)

            if len(valor_norm) >= 3 and valor_norm in pregunta_norm:
                mejor_col = col
                mejor_valor = valor
                return mejor_col, mejor_valor

    return None, None


def ordenar_meses_si_existen(serie):
    orden_meses = {
        "enero": 1,
        "febrero": 2,
        "marzo": 3,
        "abril": 4,
        "mayo": 5,
        "junio": 6,
        "julio": 7,
        "agosto": 8,
        "septiembre": 9,
        "octubre": 10,
        "noviembre": 11,
        "diciembre": 12
    }

    try:
        return sorted(
            serie,
            key=lambda x: orden_meses.get(quitar_acentos(x), 999)
        )
    except Exception:
        return list(serie)


def generar_grafica_tabla_con_columnas(df, columna_categoria, columna_valor, titulo=None, top=12):
    if columna_categoria not in df.columns or columna_valor not in df.columns:
        return None

    datos = df[[columna_categoria, columna_valor]].dropna()

    if datos.empty:
        return None

    datos[columna_valor] = pd.to_numeric(datos[columna_valor], errors="coerce")
    datos = datos.dropna()

    if datos.empty:
        return None

    agrupado = datos.groupby(columna_categoria)[columna_valor].sum()

    if quitar_acentos(columna_categoria) == "mes":
        orden = ordenar_meses_si_existen(agrupado.index)
        agrupado = agrupado.reindex(orden)
    else:
        agrupado = agrupado.sort_values(ascending=False).head(top)

    return {
        "titulo": titulo or f"{columna_valor} por {columna_categoria}",
        "tipo": "bar",
        "labels": [str(x) for x in agrupado.index.tolist()],
        "values": [float(x) for x in agrupado.values.tolist()]
    }


def generar_grafica_texto(texto):
    palabras_vacias = {
        "para", "como", "este", "esta", "estos", "estas", "sobre",
        "entre", "tambien", "también", "porque", "cuando", "donde",
        "desde", "hacia", "cada", "todo", "todos", "todas", "tener",
        "de", "la", "el", "los", "las", "una", "uno", "unas", "unos",
        "que", "con", "por", "del", "al", "son", "sus", "sin"
    }

    palabras = re.findall(r"\b[a-zA-ZáéíóúÁÉÍÓÚñÑ]{4,}\b", texto.lower())
    palabras = [p for p in palabras if p not in palabras_vacias]

    conteo = Counter(palabras).most_common(10)

    if not conteo:
        return None

    return {
        "titulo": "Palabras más frecuentes del documento",
        "tipo": "bar",
        "labels": [x[0] for x in conteo],
        "values": [x[1] for x in conteo]
    }


def generar_grafica_por_pregunta(archivo, pregunta, ultima_pregunta=""):
    if archivo["tipo"] == "texto":
        return generar_grafica_texto(archivo["data"])

    if archivo["tipo"] != "tabla":
        return None

    df = archivo["data"].copy()

    pregunta_original = pregunta
    pregunta_norm = quitar_acentos(pregunta)

    if any(x in pregunta_norm for x in ["esos", "esas", "estos", "estas", "anteriores"]):
        pregunta = ultima_pregunta + " " + pregunta_original
        pregunta_norm = quitar_acentos(pregunta)

    col_filtro, valor_filtro = detectar_filtro_en_pregunta(df, pregunta)

    if col_filtro and valor_filtro:
        df = df[
            df[col_filtro].astype(str).apply(quitar_acentos)
            == quitar_acentos(valor_filtro)
        ]

    col_valor = encontrar_columna_por_pregunta(
        df,
        pregunta,
        numerica=True
    )

    if not col_valor:
        for posible in [
            "ventas",
            "ganancia",
            "puntos",
            "goles en contra",
            "goles a favor",
            "clientes",
            "gastos"
        ]:
            col_valor = encontrar_columna_por_pregunta(
                df,
                posible,
                numerica=True
            )

            if col_valor:
                break

    col_categoria = None

    if "mes" in pregunta_norm:
        col_categoria = encontrar_columna_por_alias(
            df,
            ["mes"],
            numerica=False
        )

    elif "sucursal" in pregunta_norm and not col_filtro:
        col_categoria = encontrar_columna_por_alias(
            df,
            ["sucursal"],
            numerica=False
        )

    elif "categoria" in pregunta_norm or "categoría" in pregunta_norm:
        col_categoria = encontrar_columna_por_alias(
            df,
            ["categoria", "categoría"],
            numerica=False
        )

    elif "equipo" in pregunta_norm:
        col_categoria = encontrar_columna_por_alias(
            df,
            ["equipo", "club", "team"],
            numerica=False
        )

    if not col_categoria:
        if col_filtro:
            col_categoria = encontrar_columna_por_alias(
                df,
                ["mes"],
                numerica=False
            )

        if not col_categoria:
            for posible in [
                "mes",
                "sucursal",
                "categoria",
                "equipo",
                "producto",
                "cliente"
            ]:
                col_categoria = encontrar_columna_por_pregunta(
                    df,
                    posible,
                    numerica=False
                )

                if col_categoria and col_categoria != col_valor:
                    break

    if not col_categoria or not col_valor:
        return None

    titulo = f"{col_valor} por {col_categoria}"

    if col_filtro and valor_filtro:
        titulo = f"{col_valor} de {valor_filtro} por {col_categoria}"

    if "sucursal" in pregunta_norm and "venta" in pregunta_norm and not col_filtro:
        titulo = "Sucursales con más ventas"

    if "goles en contra" in pregunta_norm or "gc" in pregunta_norm:
        titulo = "Equipos con más goles en contra"

    if "mes" in pregunta_norm and "venta" in pregunta_norm:
        titulo = "Ventas por mes"

    top = 12

    if any(x in pregunta_norm for x in ["3", "tres"]):
        top = 3

    elif any(x in pregunta_norm for x in ["5", "cinco"]):
        top = 5

    elif any(x in pregunta_norm for x in ["10", "diez"]):
        top = 10

    if (
        "mes" in pregunta_norm
        and ("mas ventas" in pregunta_norm or "más ventas" in pregunta_norm)
    ):
        top = 3

    return generar_grafica_tabla_con_columnas(
        df,
        col_categoria,
        col_valor,
        titulo,
        top=top
    )

def crear_contexto_tabla(df):
    numericas = df.select_dtypes(include="number")

    resumen = f"""
INFORMACIÓN GENERAL:
- Filas totales: {len(df)}
- Columnas totales: {len(df.columns)}
- Columnas: {list(df.columns)}

VALORES FALTANTES:
{df.isnull().sum().to_string()}
"""

    if not numericas.empty:
        resumen += f"""

ESTADÍSTICAS NUMÉRICAS:
{numericas.describe().round(2).to_string()}
"""

    datos = df.fillna("").to_csv(index=False)

    if len(datos) > 60000:
        datos = datos[:60000] + "\n...DATOS RECORTADOS POR TAMAÑO. LAS ESTADÍSTICAS SÍ USAN TODO EL ARCHIVO..."

    return resumen, datos


def crear_contexto_texto(texto):
    if len(texto) > 60000:
        texto = texto[:60000] + "\n...TEXTO RECORTADO POR TAMAÑO..."

    return texto


def responder_pregunta(pregunta, archivo):
    try:
        pregunta_lower = pregunta.lower()

        if archivo["tipo"] == "tabla":
            df = archivo["data"]

            if any(p in pregunta_lower for p in ["predicción", "prediccion", "predecir", "pronóstico", "pronostico"]):
                return hacer_prediccion(df)

            if any(p in pregunta_lower for p in ["clustering", "cluster", "grupos", "patrones", "segmentar"]):
                return hacer_clustering(df)

            resumen, datos = crear_contexto_tabla(df)

            prompt = f"""
Eres un analista de datos profesional.

El usuario subió un archivo tabular llamado: {archivo["nombre"]}

IMPORTANTE:
- Responde siempre en español.
- Sé claro, natural y preciso.
- Usa los datos y estadísticas disponibles.
- Si el usuario pide cálculos, usa la información del dataset.
- No inventes información.

{resumen}

DATOS:
{datos}

PREGUNTA:
{pregunta}
"""

        else:
            texto = crear_contexto_texto(archivo["data"])

            prompt = f"""
Eres un asistente profesional de análisis documental.

El usuario subió un documento llamado: {archivo["nombre"]}

IMPORTANTE:
- Responde siempre en español.
- Usa únicamente la información del documento.
- Resume, explica o busca información según la pregunta.
- Si algo no aparece en el documento, dilo claramente.
- No inventes información.

CONTENIDO DEL DOCUMENTO:
{texto}

PREGUNTA:
{pregunta}
"""

        respuesta = client.chat.completions.create(
            model="openai/gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "Eres un asistente experto en análisis de datos y documentos. Responde siempre en español."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=900
        )

        texto_respuesta = respuesta.choices[0].message.content
        return texto_respuesta.replace("\n", "<br>")

    except Exception as e:
        return f"Error procesando pregunta: {str(e)}"