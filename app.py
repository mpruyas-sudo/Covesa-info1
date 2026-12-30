import pandas as pd
import plotly.express as px
import streamlit as st

# Configuración de la página
st.set_page_config(
    page_title="Informe de Recaudación",
    page_icon="📊",
    layout="wide",
)

st.title("📊 Informe de Recaudación")
st.markdown("Dashboard interactivo generado a partir del Libro IVA / Ventas.")


@st.cache_data
def cargar_datos(archivo):
  # Leemos la hoja LIBROIVAVENTA saltando las primeras 11 filas de resumen
  df = pd.read_excel(archivo, sheet_name="LIBROIVAVENTA", skiprows=11)

  # Limpiamos nombres de columnas por si tienen espacios extra
  df.columns = df.columns.str.strip()

  # Convertimos fec_pago a fecha y d_imp_total a número
  df["fec_pago"] = pd.to_datetime(df["fec_pago"], errors="coerce")
  df["d_imp_total"] = pd.to_numeric(df["d_imp_total"], errors="coerce")

  # Eliminamos filas vacías o sin fecha/importe
  df = df.dropna(subset=["fec_pago", "d_imp_total"])

  # Limpiamos espacios en texto
  for col in ["tipo_pago", "periodo", "apellidos", "nro_factura"]:
    if col in df.columns:
      df[col] = df[col].astype(str).str.strip()

  return df


# --- Barra lateral: Carga de archivo ---
st.sidebar.header("⚙️ Configuración")
archivo_subido = st.sidebar.file_uploader(
    "Subí tu reporte Excel (.xlsx)", type=["xlsx", "xls"]
)

# Si no sube archivo, intenta leer el archivo local por defecto
RUTA_DEFECTO = "Reporte Recaudacion -  de 2026-11-01 al 2026-12-30.xlsx"

if archivo_subido is not None:
  df = cargar_datos(archivo_subido)
else:
  try:
    df = cargar_datos(RUTA_DEFECTO)
    st.sidebar.info(f"Usando archivo local:\n`{RUTA_DEFECTO}`")
  except FileNotFoundError:
    st.warning("Por favor, subí un archivo Excel en la barra lateral para comenzar.")
    st.stop()

# --- Barra lateral: Filtros ---
st.sidebar.header("🔍 Filtros")

# Filtro de rango de fechas
fecha_min = df["fec_pago"].min().date()
fecha_max = df["fec_pago"].max().date()
rango_fechas = st.sidebar.date_input(
    "Rango de fechas",
    value=(fecha_min, fecha_max),
    min_value=fecha_min,
    max_value=fecha_max,
)

# Filtro de tipo de pago
tipos_pago = sorted(df["tipo_pago"].unique())
tipos_seleccionados = st.sidebar.multiselect(
    "Medio de pago",
    options=tipos_pago,
    default=tipos_pago,
)

# Filtro de búsqueda por apellido o factura
busqueda = st.sidebar.text_input("Buscar por apellido o factura")

# Aplicar filtros
df_filtrado = df.copy()
if len(rango_fechas) == 2:
  inicio, fin = rango_fechas
  df_filtrado = df_filtrado[
      (df_filtrado["fec_pago"].dt.date >= inicio)
      & (df_filtrado["fec_pago"].dt.date <= fin)
  ]

if tipos_seleccionados:
  df_filtrado = df_filtrado[df_filtrado["tipo_pago"].isin(tipos_seleccionados)]

if busqueda:
  mask = df_filtrado["apellidos"].str.contains(
      busqueda, case=False, na=False
  ) | df_filtrado["nro_factura"].str.contains(busqueda, case=False, na=False)
  df_filtrado = df_filtrado[mask]

# --- KPIs Principales ---
total_recaudado = df_filtrado["d_imp_total"].sum()
cantidad_op = len(df_filtrado)
ticket_promedio = df_filtrado["d_imp_total"].mean() if cantidad_op > 0 else 0

col1, col2, col3 = st.columns(3)
col1.metric("💰 Total Recaudado", f"${total_recaudado:,.2f}")
col2.metric("🧾 Cantidad de Operaciones", f"{cantidad_op:,}")
col3.metric("📈 Ticket Promedio", f"${ticket_promedio:,.2f}")

st.divider()

# --- Gráficos ---
if df_filtrado.empty:
  st.warning("No hay registros que coincidan con los filtros seleccionados.")
else:
  col_g1, col_g2 = st.columns(2)

  # Gráfico 1: Recaudación por medio de pago
  with col_g1:
    st.subheader("Recaudación por Medio de Pago")
    resumen_pago = (
        df_filtrado.groupby("tipo_pago", as_index=False)["d_imp_total"]
        .sum()
        .sort_values("d_imp_total", ascending=False)
    )
    fig_pago = px.bar(
        resumen_pago,
        x="tipo_pago",
        y="d_imp_total",
        text_auto=".2s",
        labels={"tipo_pago": "Medio de Pago", "d_imp_total": "Importe ($)"},
        color="tipo_pago",
    )
    fig_pago.update_layout(showlegend=False, xaxis_tickangle=-25)
    st.plotly_chart(fig_pago, use_container_width=True)

  # Gráfico 2: Distribución porcentual
  with col_g2:
    st.subheader("Participación por Medio de Pago")
    fig_torta = px.pie(
        resumen_pago,
        names="tipo_pago",
        values="d_imp_total",
        hole=0.4,
    )
    st.plotly_chart(fig_torta, use_container_width=True)

  # Gráfico 3: Evolución diaria
  st.subheader("Evolución Diaria de Recaudación")
  diario = (
      df_filtrado.groupby(df_filtrado["fec_pago"].dt.date)["d_imp_total"]
      .sum()
      .reset_index()
  )
  diario.columns = ["Fecha", "Total"]
  fig_linea = px.line(
      diario,
      x="Fecha",
      y="Total",
      markers=True,
      labels={"Fecha": "Fecha de Pago", "Total": "Importe ($)"},
  )
  st.plotly_chart(fig_linea, use_container_width=True)

  # --- Tabla de detalle ---
  st.subheader("Detalle de Comprobantes")
  df_mostrar = df_filtrado.copy()
  df_mostrar["fec_pago"] = df_mostrar["fec_pago"].dt.strftime("%Y-%m-%d")

  st.dataframe(
      df_mostrar,
      use_container_width=True,
      hide_index=True,
      column_config={
          "fec_pago": "Fecha",
          "hora": "Hora",
          "nro_factura": "N° Factura",
          "d_imp_total": st.column_config.NumberColumn(
              "Importe ($)", format="$%.2f"
          ),
          "tipo_pago": "Medio de Pago",
          "periodo": "Período",
          "usuario": "Usuario",
          "apellidos": "Apellido y Nombre",
      },
  )

  # Botón de descarga
  csv = df_mostrar.to_csv(index=False).encode("utf-8-sig")
  st.download_button(
      label="⬇️ Descargar datos filtrados (CSV)",
      data=csv,
      file_name="recaudacion_filtrada.csv",
      mime="text/csv",
  )
