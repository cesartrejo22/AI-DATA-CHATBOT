import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


def columnas_numericas(df):
    return df.select_dtypes(include="number")


def hacer_prediccion(df):
    numericas = columnas_numericas(df)

    if numericas.shape[1] < 2:
        return """
        No hay suficientes columnas numéricas para realizar una predicción.
        Se necesitan al menos dos columnas numéricas.
        """

    x_col = numericas.columns[0]
    y_col = numericas.columns[1]

    datos = numericas[[x_col, y_col]].dropna()

    if len(datos) < 3:
        return """
        No hay suficientes registros para entrenar un modelo de predicción.
        """

    X = datos[[x_col]]
    y = datos[y_col]

    modelo = LinearRegression()
    modelo.fit(X, y)

    siguiente_valor = X[x_col].max() + 1
    prediccion = modelo.predict([[siguiente_valor]])[0]

    return f"""
    <strong>Predicción generada:</strong><br><br>
    Se utilizó regresión lineal tomando como variable base
    <strong>{x_col}</strong> y como variable a predecir
    <strong>{y_col}</strong>.<br><br>

    Para el siguiente valor estimado de <strong>{x_col}</strong>
    ({siguiente_valor}), el sistema predice un valor aproximado de:<br><br>

    <strong>{round(prediccion, 2)}</strong>
    """


def hacer_clustering(df):
    numericas = columnas_numericas(df)

    if numericas.shape[1] < 2:
        return """
        No hay suficientes columnas numéricas para realizar clustering.
        Se necesitan al menos dos columnas numéricas.
        """

    datos = numericas.dropna()

    if len(datos) < 3:
        return """
        No hay suficientes registros para formar grupos.
        """

    n_clusters = 3

    if len(datos) < 3:
        n_clusters = len(datos)

    scaler = StandardScaler()
    datos_escalados = scaler.fit_transform(datos)

    modelo = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    grupos = modelo.fit_predict(datos_escalados)

    conteo = pd.Series(grupos).value_counts().sort_index()

    respuesta = """
    <strong>Análisis de patrones mediante clustering:</strong><br><br>
    El sistema agrupó los datos en diferentes segmentos usando K-Means.<br><br>
    """

    for grupo, cantidad in conteo.items():
        respuesta += f"""
        • Grupo {grupo + 1}: <strong>{cantidad}</strong> registros<br>
        """

    respuesta += """
    <br>
    Este análisis permite identificar patrones o comportamientos similares dentro del dataset.
    """

    return respuesta