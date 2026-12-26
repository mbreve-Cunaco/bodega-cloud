import base64
import os
from datetime import datetime
import streamlit as st
import pandas as pd
from db_logica import supabase, validar_login, extraer_datos_oc, confirmar_ingreso_item

st.set_page_config(page_title="Bodega Cloud - Molinos Cunaco", page_icon="🏭", layout="wide")

def img_a_base64(ruta):
    if os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""

bg_b64 = img_a_base64("fondo_planta.jpg")
logo_b64 = img_a_base64("logo_cisne.jpg")

# --- ESTILOS PERSONALIZADOS (SIN CAJA BLANCA GIGANTE + ELEMENTOS LEGIBLES) ---
fondo_css = f"""
    background-image: linear-gradient(rgba(235, 240, 245, 0.72), rgba(235, 240, 245, 0.78)), url("data:image/jpeg;base64,{bg_b64}");
    background-size: cover;
    background-position: center;
    background-attachment: fixed;
""" if bg_b64 else "background-color: #E6ECF2;"

st.markdown(f"""
<style>
    .stApp {{
        {fondo_css}
    }}
    header[data-testid="stHeader"] {{
        background: transparent !important;
    }}
    /* Sin fondo blanco gigante, solo márgenes limpios */
    .block-container {{
        background-color: transparent !important;
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
    }}
    /* Títulos en azul corporativo oscuro con sombra suave para legibilidad */
    h1, h2, h3 {{
        color: #0B2545 !important;
        text-shadow: 0 1px 2px rgba(255, 255, 255, 0.9);
    }}
    p, label, .stMarkdown, span {{
        color: #0B2545 !important;
        font-weight: 500;
    }}
    /* Formulario de login con fondo sólido limpio */
    div[data-testid="stForm"] {{
        background-color: rgba(255, 255, 255, 0.95) !important;
        padding: 2rem !important;
        border-radius: 12px;
        border-top: 5px solid #0072B5;
        box-shadow: 0 8px 20px rgba(11, 37, 69, 0.15);
    }}
    /* Pestañas con fondo blanco suave para que se distingan bien */
    div[data-baseweb="tab-list"] {{
        background-color: rgba(255, 255, 255, 0.88);
        padding: 6px 12px;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
    }}
    /* Cajas de texto, selectores y subidor de archivos con fondo blanco sólido */
    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    section[data-testid="stFileUploaderDropzone"],
    div[data-testid="stExpander"] {{
        background-color: rgba(255, 255, 255, 0.95) !important;
        border-radius: 8px;
    }}
        /* Tarjetas de métricas, contenedores de OC y Pendientes con fondo blanco sólido */
    div[data-testid="stMetric"],
    div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stLayoutWrapper"]:has(> div[style*="border"]),
    div[style*="border: 1px solid"] {{
        background-color: rgba(255, 255, 255, 0.96) !important;
        border-radius: 12px !important;
        padding: 1rem 1.2rem !important;
        border-left: 5px solid #0072B5 !important;
        box-shadow: 0 4px 14px rgba(11, 37, 69, 0.12) !important;
        margin-bottom: 0.8rem !important;
    }}

    div[data-testid="stMetric"] {{
        border-left: 5px solid #0072B5;
        padding: 12px 16px;
    }}
    /* Botones principales y secundarios con colores corporativos */
    .stButton > button[kind="primary"] {{
        background-color: #0072B5 !important;
        border-color: #0072B5 !important;
        color: #FFFFFF !important;
    }}
    .stButton > button[kind="primary"] p {{
        color: #FFFFFF !important;
    }}
    .stButton > button[kind="primary"]:hover {{
        background-color: #005689 !important;
    }}
    .stButton > button[kind="secondary"] {{
        background-color: rgba(255, 255, 255, 0.95) !important;
        border: 1px solid #0072B5 !important;
        color: #0072B5 !important;
    }}
</style>
""", unsafe_allow_html=True)

# --- CONTROL DE SESIÓN (LOGIN) ---
if "usuario" not in st.session_state:
    st.session_state.usuario = None

if not st.session_state.usuario:
    col_izq, col_centro, col_der = st.columns([1, 2, 1])
    with col_centro:
        st.title("🔐 Acceso al Sistema de Bodega")
        with st.form("login_form"):
            user = st.text_input("Usuario")
            pwd = st.text_input("Contraseña", type="password")
            if st.form_submit_button("Ingresar", type="primary", use_container_width=True):
                datos_user = validar_login(user, pwd)
                if datos_user:
                    st.session_state.usuario = datos_user[0]
                    st.rerun()
                else:
                    st.error("❌ Usuario o contraseña incorrectos.")
        if logo_b64:
            st.markdown(
                f'<div style="margin-top: 15px;"><img src="data:image/jpeg;base64,{logo_b64}" width="210" style="border-radius: 8px; box-shadow: 0 4px 10px rgba(0,0,0,0.1);"></div>',
                unsafe_allow_html=True
            )
    st.stop()

# --- BARRA SUPERIOR CON DATOS DEL USUARIO Y LOGO ---
u = st.session_state.usuario
col_t, col_logo, col_b = st.columns([3.5, 2.5, 1], vertical_alignment="center")
col_t.title(f"🏭 Control de Bodega ({u['nombre']})")

with col_logo:
    if logo_b64:
        st.markdown(
            f'<div style="text-align: center;"><img src="data:image/jpeg;base64,{logo_b64}" style="width: 100%; max-width: 300px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.12);"></div>',
            unsafe_allow_html=True
        )

with col_b:
    st.write("")
    if st.button("Cerrar Sesión", use_container_width=True):
        st.session_state.usuario = None
        st.rerun()

# --- PESTAÑAS SEGÚN EL ROL ---
# Cargar datos globales ORDENADOS ALFABÉTICAMENTE por nombre_local
datos = supabase.table("inventario").select("*").order("nombre_local", desc=False).execute().data

# Contar ítems pendientes de nombrar
pendientes_lista = [
    r for r in datos
    if str(r.get("nombre_local") or "").strip().lower() in ["", "pendiente de nombrar"]
]
cant_pend = len(pendientes_lista)

# --- PESTAÑAS SEGÚN EL ROL ---
if u["rol"] == "admin":
    if cant_pend > 0:
        tabs = st.tabs([
            "📊 Inventario",
            "📥 Ingreso OC (PDF)",
            "📤 Registrar Salida",
            "✏️ Editar Nombres",
            f"⏳ Pendientes ({cant_pend})"
        ])
    else:
        tabs = st.tabs([
            "📊 Inventario",
            "📥 Ingreso OC (PDF)",
            "📤 Registrar Salida",
            "✏️ Editar Nombres"
        ])
else:
    tabs = st.tabs(["📊 Inventario", "📤 Registrar Salida"])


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

        st.dataframe(
            df[["Estado", "nombre_local", "maquina", "codigo_fabrica", "stock"]],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Estado": "Estado",
                "nombre_local": "Repuesto / Material",
                "maquina": "Máquina",
                "codigo_fabrica": "Código Fábrica",
                "stock": st.column_config.NumberColumn("Stock Actual", format="%.1f")
            }
        )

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

# ==========================================
# 3. PESTAÑAS EXCLUSIVAS DEL ADMINISTRADOR
# ==========================================
if u["rol"] == "admin":
    # --- PESTAÑA: INGRESO OC CON REVISIÓN Y SUGERENCIAS ---
    with tabs[1]:
        st.subheader("📥 Subir y Validar Orden de Compra (PDF)")
        if "up_key" not in st.session_state:
            st.session_state.up_key = 0
        if "oc_pendientes" not in st.session_state:
            st.session_state.oc_pendientes = []

        pdfs = st.file_uploader("Selecciona PDFs", type=["pdf"], accept_multiple_files=True, key=f"up_{st.session_state.up_key}")
        
        if st.button("🔍 1. Leer PDFs (Vista Previa)", type="secondary") and pdfs:
            with st.spinner("Extrayendo ítems de la OC..."):
                leidos = []
                for p in pdfs:
                    leidos.extend(extraer_datos_oc(p.getvalue()))
                st.session_state.oc_pendientes = leidos
                if not leidos:
                    st.warning("⚠️ No se detectaron ítems con el formato esperado en el PDF.")

        if st.session_state.oc_pendientes:
            st.divider()
            st.markdown("### 📝 2. Asigna cada ítem antes de guardar en Bodega")
            st.info("Si el repuesto no existe, elige **➕ CREAR PRODUCTO NUEVO**. Si dejas el nombre en blanco, pasará automáticamente a la pestaña **⏳ Pendientes**.")

            mapa_prods = {}
            id_a_etiqueta = {}
            nombres_unicos = sorted(list({
                str(r.get("nombre_local")).strip()
                for r in datos
                if r.get("nombre_local") and str(r.get("nombre_local")).strip().lower() != "pendiente de nombrar"
            }))

            for r in sorted(datos, key=lambda x: str(x.get("nombre_local") or "")):
                if str(r.get("nombre_local") or "").strip().lower() == "pendiente de nombrar":
                    continue
                etiqueta = f"{r.get('nombre_local')} | Cód: {r.get('codigo_fabrica') or 'S/C'} | Máq: {r.get('maquina') or 'General'} (Stock: {r.get('stock')})"
                mapa_prods[etiqueta] = r
                id_a_etiqueta[r["id"]] = etiqueta

            opciones_selector = ["➕ CREAR PRODUCTO NUEVO"] + list(mapa_prods.keys())
            items_a_guardar = []

            for idx, it in enumerate(st.session_state.oc_pendientes):
                with st.container(border=True):
                    c_info, c_cant = st.columns([4, 1])
                    c_info.markdown(f"**OC:** `{it['num_oc']}` | **Proveedor:** {it['proveedor']}")
                    c_info.markdown(f"**Texto en PDF:** `{it['desc_oc']}`")
                    cant_edit = c_cant.number_input("Cantidad", min_value=0.1, value=float(it["cant"]), step=1.0, key=f"cant_{idx}")

                    idx_default = 0
                    if it.get("sugerencia_id") in id_a_etiqueta:
                        etiqueta_sug = id_a_etiqueta[it["sugerencia_id"]]
                        idx_default = opciones_selector.index(etiqueta_sug)

                    seleccion = st.selectbox(
                        "🔍 Buscar repuesto existente (o crear nuevo):",
                        opciones_selector,
                        index=idx_default,
                        key=f"sel_oc_{idx}"
                    )

                    if seleccion == "➕ CREAR PRODUCTO NUEVO":
                        key_input = f"nl_{idx}"
                        if key_input not in st.session_state:
                            st.session_state[key_input] = ""

                        col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                        n_local = col1.text_input(
                            "Nombre Real (Dejar vacío = Pendiente)",
                            key=key_input,
                            placeholder="Escribe para sugerencias o déjalo vacío..."
                        )
                        n_maq = col2.text_input("Máquina", value="General", key=f"maq_{idx}")
                        n_codf = col3.text_input("Código Fábrica", value=it["desc_oc"], key=f"cf_{idx}")
                        n_min = col4.number_input("Stock Mínimo", min_value=0.0, value=1.0, step=1.0, key=f"min_{idx}")

                        texto_escrito = n_local.strip()
                        if len(texto_escrito) >= 2:
                            similares = [
                                nom for nom in nombres_unicos
                                if texto_escrito.lower() in nom.lower() and nom.lower() != texto_escrito.lower()
                            ][:5]
                            if similares:
                                st.caption("💡 Haz clic en un nombre similar para copiarlo y editarlo:")
                                cols_sug = st.columns(len(similares))
                                for s_i, nom_sug in enumerate(similares):
                                    def copiar_nombre(k=key_input, val=nom_sug):
                                        st.session_state[k] = val
                                    cols_sug[s_i].button(
                                        f"📋 {nom_sug}",
                                        key=f"sug_btn_{idx}_{s_i}",
                                        on_click=copiar_nombre
                                    )

                        nombre_final = n_local.strip() if n_local.strip() else "Pendiente de nombrar"

                        items_a_guardar.append({
                            "modo": "nuevo",
                            "num_oc": it["num_oc"],
                            "proveedor": it["proveedor"],
                            "desc_oc": it["desc_oc"],
                            "cant": cant_edit,
                            "nombre_local": nombre_final,
                            "maquina": n_maq,
                            "codigo_fabrica": n_codf,
                            "codigo_referencia": "",
                            "limite_minimo": n_min
                        })
                    else:
                        items_a_guardar.append({
                            "modo": "existente",
                            "num_oc": it["num_oc"],
                            "proveedor": it["proveedor"],
                            "desc_oc": it["desc_oc"],
                            "cant": cant_edit,
                            "producto_db": mapa_prods[seleccion]
                        })

            col_ok, col_cancel = st.columns([2, 1])
            if col_ok.button("✅ Confirmar e Ingresar Todo al Inventario", type="primary"):
                with st.spinner("Guardando en Supabase..."):
                    for item_ok in items_a_guardar:
                        confirmar_ingreso_item(item_ok)
                st.session_state.oc_pendientes = []
                st.session_state.up_key += 1
                st.success("✅ ¡Inventario actualizado!")
                st.rerun()

            if col_cancel.button("🗑️ Descartar lectura"):
                st.session_state.oc_pendientes = []
                st.rerun()
       # --- FUNCIÓN AUXILIAR PARA GUARDAR Y FUSIONAR DUPLICADOS EN TABLAS --- 2B-1
    def procesar_guardado_tabla(df_orig, df_editado):
        df_clean = df_editado.where(pd.notnull(df_editado), None)

        ids_originales = set(df_orig["id"].dropna().astype(int))
        ids_actuales = set(df_clean["id"].dropna().astype(int))
        for id_borrar in (ids_originales - ids_actuales):
            supabase.table("inventario").delete().eq("id", int(id_borrar)).execute()

        inv_completo = supabase.table("inventario").select("*").execute().data
        mapa_inv = {int(r["id"]): r for r in inv_completo}

        for _, fila in df_clean.dropna(subset=["id"]).iterrows():
            id_fila = int(fila["id"])
            if id_fila not in mapa_inv:
                continue

            reg_actual = mapa_inv[id_fila]
            nom_nuevo = str(fila["nombre_local"] or "").strip() or "Pendiente de nombrar"
            maq_nueva = str(fila["maquina"] or "").strip() or "General"
            cod_f = str(fila["codigo_fabrica"] or "").strip()
            cod_r = str(fila["codigo_referencia"] or "").strip()
            if cod_r.lower() == "nan":
                cod_r = ""
            lim = float(fila["limite_minimo"]) if fila["limite_minimo"] is not None else 1.0
            prov = str(fila["proveedor"] or "").strip()

            if nom_nuevo.lower() == "pendiente de nombrar":
                supabase.table("inventario").update({
                    "nombre_local": "Pendiente de nombrar",
                    "maquina": maq_nueva,
                    "codigo_fabrica": cod_f,
                    "codigo_referencia": cod_r,
                    "limite_minimo": lim,
                    "proveedor": prov
                }).eq("id", id_fila).execute()
                continue

            duplicado = next(
                (p for p in mapa_inv.values()
                 if int(p["id"]) != id_fila
                 and str(p.get("nombre_local") or "").strip().upper() == nom_nuevo.upper()
                 and str(p.get("maquina") or "General").strip().upper() == maq_nueva.upper()),
                None
            )

            if duplicado:
                stk_destino = float(duplicado.get("stock") or 0) + float(reg_actual.get("stock") or 0)
                cod_f_final = duplicado.get("codigo_fabrica") or cod_f
                cod_r_final = duplicado.get("codigo_referencia") or cod_r

                supabase.table("inventario").update({
                    "stock": stk_destino,
                    "codigo_fabrica": cod_f_final,
                    "codigo_referencia": cod_r_final
                }).eq("id", int(duplicado["id"])).execute()

                supabase.table("inventario").delete().eq("id", id_fila).execute()
                del mapa_inv[id_fila]
                mapa_inv[int(duplicado["id"])]["stock"] = stk_destino
            else:
                supabase.table("inventario").update({
                    "nombre_local": nom_nuevo,
                    "maquina": maq_nueva,
                    "codigo_fabrica": cod_f,
                    "codigo_referencia": cod_r,
                    "limite_minimo": lim,
                    "proveedor": prov
                }).eq("id", id_fila).execute()
                mapa_inv[id_fila]["nombre_local"] = nom_nuevo
                mapa_inv[id_fila]["maquina"] = maq_nueva

    # --- PESTAÑA: EDITOR RÁPIDO GENERAL ---
    with tabs[3]:
        st.subheader("✏️ Editor Rápido de Inventario")
        st.caption("Si cambias el nombre y máquina de una fila para que coincida con otro producto existente, sus stocks se sumarán automáticamente al guardar.")

        df_raw = pd.DataFrame(datos)[["id", "nombre_local", "maquina", "codigo_fabrica", "codigo_referencia", "limite_minimo", "proveedor"]]
        df_raw = df_raw.where(pd.notnull(df_raw), None)

        df_modificado = st.data_editor(
            df_raw,
            disabled=["id"],
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            height=450,
            key="editor_general"
        )

        if st.button("💾 Guardar Cambios en la Nube", type="primary", key="btn_save_general"):
            with st.spinner("Actualizando y fusionando duplicados..."):
                procesar_guardado_tabla(df_raw, df_modificado)
            st.success("✅ ¡Cambios guardados y stocks consolidados!")
            st.rerun()
    # --- PESTAÑA DINÁMICA: PENDIENTES DE NOMBRAR CON SUGERENCIAS ---2b-2
    if cant_pend > 0:
        with tabs[4]:
            st.subheader(f"⏳ Ítems Pendientes de Nombrar ({cant_pend})")
            st.info("Asigna cada pendiente a un repuesto existente (para sumar su stock) o créale su nombre definitivo usando las sugerencias.")

            mapa_prods_p = {}
            nombres_unicos_p = sorted(list({
                str(r.get("nombre_local")).strip()
                for r in datos
                if r.get("nombre_local") and str(r.get("nombre_local")).strip().lower() != "pendiente de nombrar"
            }))

            for r in sorted(datos, key=lambda x: str(x.get("nombre_local") or "")):
                if str(r.get("nombre_local") or "").strip().lower() == "pendiente de nombrar":
                    continue
                etiqueta = f"{r.get('nombre_local')} | Cód: {r.get('codigo_fabrica') or 'S/C'} | Máq: {r.get('maquina') or 'General'} (Stock: {r.get('stock')})"
                mapa_prods_p[etiqueta] = r

            opciones_pend = ["⏳ Mantener pendiente (No tocar aún)", "➕ ASIGNAR NOMBRE NUEVO"] + list(mapa_prods_p.keys())

            for item_p in pendientes_lista:
                pid = int(item_p["id"])
                stk_p = float(item_p.get("stock") or 0)
                cod_p = item_p.get("codigo_fabrica") or "Sin texto"
                prov_p = item_p.get("proveedor") or "Desconocido"

                with st.container(border=True):
                    c_tit, c_btn = st.columns([4, 1.2], vertical_alignment="center")
                    c_tit.markdown(f"**ID #{pid}** | **Texto OC:** `{cod_p}` | **Stock:** `{stk_p}` | **Proveedor:** {prov_p}")

                    accion_p = st.selectbox(
                        "🔍 ¿Qué hacer con este ítem?",
                        opciones_pend,
                        key=f"pend_sel_{pid}"
                    )

                    if accion_p == "➕ ASIGNAR NOMBRE NUEVO":
                        key_in_p = f"pend_nl_{pid}"
                        if key_in_p not in st.session_state:
                            st.session_state[key_in_p] = ""

                        col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                        n_local_p = col1.text_input(
                            "Nombre Real Limpio*",
                            key=key_in_p,
                            placeholder="Escribe para ver sugerencias abajo..."
                        )
                        n_maq_p = col2.text_input("Máquina", value=str(item_p.get("maquina") or "General"), key=f"pend_maq_{pid}")
                        n_codf_p = col3.text_input("Código Fábrica", value=str(cod_p if cod_p != "Sin texto" else ""), key=f"pend_cf_{pid}")
                        n_min_p = col4.number_input("Stock Mínimo", min_value=0.0, value=float(item_p.get("limite_minimo") or 1.0), step=1.0, key=f"pend_min_{pid}")

                        txt_p = n_local_p.strip()
                        if len(txt_p) >= 2:
                            similares_p = [
                                nom for nom in nombres_unicos_p
                                if txt_p.lower() in nom.lower() and nom.lower() != txt_p.lower()
                            ][:5]
                            if similares_p:
                                st.caption("💡 Haz clic en un nombre similar para copiarlo y editarlo:")
                                cols_sp = st.columns(len(similares_p))
                                for s_i, nom_sug in enumerate(similares_p):
                                    def copiar_p(k=key_in_p, val=nom_sug):
                                        st.session_state[k] = val
                                    cols_sp[s_i].button(
                                        f"📋 {nom_sug}",
                                        key=f"pend_sug_{pid}_{s_i}",
                                        on_click=copiar_p
                                    )

                        if c_btn.button("💾 Guardar Ítem", type="primary", key=f"save_p_new_{pid}", use_container_width=True):
                            if not n_local_p.strip():
                                st.error("Escribe un nombre antes de guardar.")
                            else:
                                nombre_ok = n_local_p.strip()
                                maq_ok = n_maq_p.strip() or "General"
                                dup = next(
                                    (r for r in datos
                                     if int(r["id"]) != pid
                                     and str(r.get("nombre_local") or "").strip().upper() == nombre_ok.upper()
                                     and str(r.get("maquina") or "General").strip().upper() == maq_ok.upper()),
                                    None
                                )
                                if dup:
                                    nuevo_stk = float(dup.get("stock") or 0) + stk_p
                                    supabase.table("inventario").update({"stock": nuevo_stk}).eq("id", int(dup["id"])).execute()
                                    supabase.table("inventario").delete().eq("id", pid).execute()
                                else:
                                    supabase.table("inventario").update({
                                        "nombre_local": nombre_ok,
                                        "maquina": maq_ok,
                                        "codigo_fabrica": n_codf_p.strip(),
                                        "limite_minimo": n_min_p
                                    }).eq("id", pid).execute()
                                st.success("✅ ¡Clasificado!")
                                st.rerun()

                    elif accion_p != "⏳ Mantener pendiente (No tocar aún)":
                        if c_btn.button("➕ Sumar y Unir", type="primary", key=f"save_p_sum_{pid}", use_container_width=True):
                            prod_dest = mapa_prods_p[accion_p]
                            nuevo_stk = float(prod_dest.get("stock") or 0) + stk_p
                            supabase.table("inventario").update({"stock": nuevo_stk}).eq("id", int(prod_dest["id"])).execute()
                            supabase.table("inventario").delete().eq("id", pid).execute()
                            st.success(f"✅ Sumado a {prod_dest['nombre_local']}!")
                            st.rerun()
