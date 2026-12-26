from datetime import datetime
import streamlit as st
import pandas as pd
from db_logica import supabase, validar_login, extraer_datos_oc, confirmar_ingreso_item

st.set_page_config(page_title="Bodega Cloud", page_icon="🏭", layout="wide")

# --- CONTROL DE SESIÓN (LOGIN) ---
if "usuario" not in st.session_state:
    st.session_state.usuario = None

if not st.session_state.usuario:
    st.title("🔐 Acceso al Sistema de Bodega")
    with st.form("login_form"):
        user = st.text_input("Usuario")
        pwd = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Ingresar", type="primary"):
            datos_user = validar_login(user, pwd)
            if datos_user:
                st.session_state.usuario = datos_user[0]
                st.rerun()
            else:
                st.error("❌ Usuario o contraseña incorrectos.")
    st.stop()

# --- BARRA SUPERIOR CON DATOS DEL USUARIO ---
u = st.session_state.usuario
col_t, col_b = st.columns([4, 1])
col_t.title(f"🏭 Control de Bodega ({u['nombre']})")
if col_b.button("Cerrar Sesión"):
    st.session_state.usuario = None
    st.rerun()

# --- PESTAÑAS SEGÚN EL ROL ---
if u["rol"] == "admin":
    tabs = st.tabs(["📊 Inventario", "📥 Ingreso OC (PDF)", "📤 Registrar Salida", "✏️ Editar Nombres"])
else:
    tabs = st.tabs(["📊 Inventario", "📤 Registrar Salida"])

# Cargar datos globales
datos = supabase.table("inventario").select("*").order("id").execute().data

# ==========================================
# 1. INVENTARIO GLOBAL
# ==========================================
with tabs[0]:
    df = pd.DataFrame(datos)
    if not df.empty:
        df["Estado"] = df.apply(
            lambda r: "🚨 BAJO STOCK" if float(r["stock"] or 0) <= float(r["limite_minimo"] or 0) else "🟢 OK",
            axis=1
        )
        criticos = df[df["Estado"].str.contains("BAJO")]

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Ítems", len(df))
        c2.metric("🚨 Stock Crítico", len(criticos))
        c3.metric("🟢 Stock OK", len(df) - len(criticos))

        if len(criticos) > 0:
            with st.expander("📋 Ver / Descargar Lista de Reposición"):
                rep = "\n".join([f"• {r['nombre_local']} | Cód: {r['codigo_fabrica']} | Stock: {r['stock']}" for _, r in criticos.iterrows()])
                st.code(rep, language="text")
                st.download_button("⬇️ Descargar .txt", rep, file_name="Reposicion.txt")

        buscar = st.text_input("🔍 Buscar repuesto o código:")
        marca_filtro = st.radio("Filtrar por Marca de Máquina:", ["Todas", "Bühler", "IMP.A.C.", "Tecnipes"], horizontal=True)
        
        if marca_filtro != "Todas":
            df = df[df["maquina"].astype(str).str.contains(marca_filtro, case=False, na=False)]
        if buscar:
            df = df[df.apply(lambda r: r.astype(str).str.contains(buscar, case=False).any(), axis=1)]

        st.dataframe(df[["Estado", "nombre_local", "maquina", "codigo_fabrica", "stock"]], use_container_width=True)

# ==========================================
# 2. REGISTRAR SALIDA (Admin y Operario)
# ==========================================
tab_salida = tabs[2] if u["rol"] == "admin" else tabs[1]
with tab_salida:
    st.subheader("Descontar Material de Bodega")
    datos_s = sorted(datos, key=lambda x: str(x.get("nombre_local") or ""))
    opciones = {f"{r['nombre_local']} | Cód: {r['codigo_fabrica']} (Stock: {r['stock']})": r for r in datos_s}

    if opciones:
        sel = st.selectbox("Selecciona producto:", list(opciones.keys()))
        cant = st.number_input("Cantidad que sale:", min_value=0.5, step=1.0, value=1.0)
        destino = st.text_input("¿Quién retira / Máquina destino?")

        if st.button("Confirmar Salida", type="primary"):
            prod = opciones[sel]
            stk = float(prod["stock"] or 0)
            if cant > stk:
                st.error(f"❌ Stock insuficiente. Disponible: {stk}")
            else:
                nuevo = stk - cant
                hoy = datetime.now().strftime("%d/%m/%Y")
                supabase.table("inventario").update({"stock": nuevo, "ultima_salida": f"-{cant} ({hoy})"}).eq("id", prod["id"]).execute()
                supabase.table("historial_salidas").insert({
                    "producto_id": prod["id"],
                    "nombre_local": prod["nombre_local"],
                    "codigo_fabrica": prod["codigo_fabrica"],
                    "cantidad": cant,
                    "stock_restante": nuevo,
                    "retira_destino": destino,
                    "usuario_registro": u["username"]
                }).execute()
                st.success(f"✅ Salida registrada. Nuevo stock: {nuevo}")
                st.rerun()
