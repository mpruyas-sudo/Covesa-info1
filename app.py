import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="CO.VE.SA. | Informe de Recaudación",
    page_icon="🏛️",
    layout="wide",
)

st.title("🏛️ CO.VE.SA. — Informe de Recaudación")
st.caption("Libro IVA / Ventas · Consulta y análisis interactivo")

RUTA_DEFECTO = "Reporte Recaudacion -  de 2026-11-01 al 2026-12-30.xlsx"


@st.cache_data
def cargar_datos(archivo):
  df = pd.read_excel(archivo, sheet_name="LIBROIVAVENTA", skiprows=11)
  df.columns = df.columns.str.strip()

  df["fec_pago"] = pd.to_datetime(df["fec_pago"], errors="coerce")
  df["d_imp_total"] = pd.to_numeric(df["d_imp_total"], errors="coerce")
  df = df.dropna(subset=["fec_pago", "d_imp_total"]).copy()

  for col in ["tipo_pago", "periodo", "usuario", "apellidos", "nro_factura"]:
    if col in df.columns:
      df[col] = df[col].fillna("").astype(str).str.strip()

  # Normalizamos usuario (ej. 102 -> 00102 si aplica, manteniendo texto limpio)
  df["usuario"] = df["usuario"].str.replace(r"\.0$", "", regex=True)

  return df


# --- Barra lateral: Archivo ---
st.sidebar.header("📁 Origen de datos")
archivo_subido = st.sidebar.file_uploader(
    "Subir reporte Excel (.xlsx)", type=["xlsx", "xls"]
)

if archivo_subido is not None:
  df = cargar_datos(archivo_subido)
else:
  try:
    df = cargar_datos(RUTA_DEFECTO)
    st.sidebar.info(f"Archivo por defecto:\n`{RUTA_DEFECTO}`")
  except FileNotFoundError:
    st.warning("Subí un archivo Excel desde la barra lateral para comenzar.")
    st.stop()

# --- Barra lateral: Filtros y búsqueda ---
st.sidebar.header("🔎 Filtros y búsqueda")

# 1. fec_pago
fecha_min = df["fec_pago"].min().date()
fecha_max = df["fec_pago"].max().date()
rango_fechas = st.sidebar.date_input(
    "fec_pago (rango de fechas)",
    value=(fecha_min, fecha_max),
    min_value=fecha_min,
    max_value=fecha_max,
)

# 2. tipo_pago
tipos_disponibles = sorted(df["tipo_pago"].unique())
tipo_pago_sel = st.sidebar.multiselect(
    "tipo_pago",
    options=tipos_disponibles,
    default=tipos_disponibles,
)

# 3. periodo
periodos_disponibles = sorted(df["periodo"].unique())
periodo_sel = st.sidebar.multiselect(
    "periodo",
    options=periodos_disponibles,
    default=[],
    placeholder="Todos los períodos",
)

# 4. usuario (selector + búsqueda rápida)
usuarios_disponibles = sorted(df["usuario"].unique())
usuario_sel = st.sidebar.multiselect(
    "usuario (código)",
    options=usuarios_disponibles,
    default=[],
    placeholder="Todos los usuarios",
)
usuario_texto = st.sidebar.text_input("Buscar usuario (contiene)")

# 5. apellidos (búsqueda de texto)
apellidos_texto = st.sidebar.text_input("Buscar apellidos")

# --- Aplicar filtros ---
df_f = df.copy()

if isinstance(rango_fechas, (list, tuple)) and len(rango_fechas) == 2:
  f_desde, f_hasta = rango_fechas
  df_f = df_f[
      (df_f["fec_pago"].dt.date >= f_desde)
      & (df_f["fec_pago"].dt.date <= f_hasta)
  ]
elif isinstance(rango_fechas, (list, tuple)) and len(rango_fechas) == 1:
  df_f = df_f[df_f["fec_pago"].dt.date == rango_fechas[0]]

if tipo_pago_sel:
  df_f = df_f[df_f["tipo_pago"].isin(tipo_pago_sel)]

if periodo_sel:
  df_f = df_f[df_f["periodo"].isin(periodo_sel)]

if usuario_sel:
  df_f = df_f[df_f["usuario"].isin(usuario_sel)]

if usuario_texto.strip():
  df_f = df_f[
      df_f["usuario"].str.contains(usuario_texto.strip(), case=False, na=False)
  ]

if apellidos_texto.strip():
  df_f = df_f[
      df_f["apellidos"].str.contains(
          apellidos_texto.strip(), case=False, na=False
      )
  ]

# --- KPIs ---
total = df_f["d_imp_total"].sum()
ops = len(df_f)
promedio = df_f["d_imp_total"].mean() if ops > 0 else 0.0

c1, c2, c3 = st.columns(3)
c1.metric("Total recaudado", f"${total:,.2f}")
c2.metric("Comprobantes", f"{ops:,}")
c3.metric("Ticket promedio", f"${promedio:,.2f}")

st.divider()

if df_f.empty:
  st.info("No se encontraron registros con los filtros aplicados.")
  st.stop()

# --- Gráficos ---
g1, g2 = st.columns(2)

with g1:
  st.subheader("Recaudación por tipo_pago")
  por_tipo = (
      df_f.groupby("tipo_pago", as_index=False)["d_imp_total"]
      .sum()
      .sort_values("d_imp_total", ascending=False)
  )
  fig_tipo = px.bar(
      por_tipo,
      x="tipo_pago",
      y="d_imp_total",
      color="tipo_pago",
      labels={"tipo_pago": "tipo_pago", "d_imp_total": "Importe ($)"},
  )
  fig_tipo.update_layout(showlegend=False, xaxis_tickangle=-25)
  st.plotly_chart(fig_tipo, use_container_width=True)

with g2:
  st.subheader("Evolución diaria (fec_pago)")
  por_fecha = (
      df_f.groupby(df_f["fec_pago"].dt.date, as_index=False)["d_imp_total"]
      .sum()
      .rename(columns={"fec_pago": "fecha"})
  )
  fig_fecha = px.line(
      por_fecha,
      x="fecha",
      y="d_imp_total",
      markers=True,
      labels={"fecha": "fec_pago", "d_imp_total": "Importe ($)"},
  )
  st.plotly_chart(fig_fecha, use_container_width=True)

# --- Tabla y exportación ---
st.subheader("Detalle de movimientos")
df_tabla = df_f.copy()
df_tabla["fec_pago"] = df_tabla["fec_pago"].dt.strftime("%Y-%m-%d")

st.dataframe(
    df_tabla,
    use_container_width=True,
    hide_index=True,
    column_config={
        "d_imp_total": st.column_config.NumberColumn(
            "d_imp_total", format="$%.2f"
        ),
    },
)

csv_bytes = df_tabla.to_csv(index=False).encode("utf-8-sig")
st.download_button(
    "Descargar CSV filtrado",
    data=csv_bytes,
    file_name="covesa_recaudacion_filtrada.csv",
    mime="text/csv",
)
