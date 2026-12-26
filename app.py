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


# Cargar datos globales ordenados alfabéticamente por nombre_local
datos = supabase.table("inventario").select("*").order("nombre_local", desc=False).execute().data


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
                "nombre_local": "Nombre local",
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

        # Mostrar bandeja de revisión si hay ítems leídos
        if st.session_state.oc_pendientes:
            st.divider()
            st.markdown("### 📝 2. Asigna cada ítem antes de guardar en Bodega")
            st.info("Escribe en el buscador para ver sugerencias de tu inventario actual. Si el repuesto no existe, elige **➕ CREAR PRODUCTO NUEVO**.")

            # Preparar mapa de productos existentes para el buscador
            mapa_prods = {}
            id_a_etiqueta = {}
            nombres_unicos = sorted(list({
                str(r.get("nombre_local")).strip()
                for r in datos
                if r.get("nombre_local") and str(r.get("nombre_local")).strip() != "Pendiente de nombrar"
            }))

            for r in sorted(datos, key=lambda x: str(x.get("nombre_local") or "")):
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
                            "Nombre Real Limpio (Obligatorio)*",
                            key=key_input,
                            placeholder="Escribe ej: RELE (presiona Enter para ver sugerencias abajo)"
                        )
                        n_maq = col2.text_input("Máquina", value="General", key=f"maq_{idx}")
                        n_codf = col3.text_input("Código Fábrica", key=f"cf_{idx}")
                        n_min = col4.number_input("Stock Mínimo", min_value=0.0, value=1.0, step=1.0, key=f"min_{idx}")

                        # Sugerencias dinámicas justo debajo de la barra de escritura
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

                        items_a_guardar.append({
                            "modo": "nuevo",
                            "num_oc": it["num_oc"],
                            "proveedor": it["proveedor"],
                            "desc_oc": it["desc_oc"],
                            "cant": cant_edit,
                            "nombre_local": n_local,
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
                faltan_nombres = [x for x in items_a_guardar if x["modo"] == "nuevo" and not x["nombre_local"].strip()]
                if faltan_nombres:
                    st.error("❌ Por favor escribe el 'Nombre Real' en todos los ítems marcados como CREAR PRODUCTO NUEVO.")
                else:
                    with st.spinner("Guardando en Supabase..."):
                        for item_ok in items_a_guardar:
                            confirmar_ingreso_item(item_ok)
                    st.session_state.oc_pendientes = []
                    st.session_state.up_key += 1
                    st.success("✅ ¡Inventario actualizado sin duplicados!")
                    st.rerun()

            if col_cancel.button("🗑️ Descartar lectura"):
                st.session_state.oc_pendientes = []
                st.rerun()

    # --- PESTAÑA: EDITOR RÁPIDO ---
    with tabs[3]:
        st.subheader("✏️ Editor Rápido de Inventario (Nombres, Códigos y Mínimos)")
        st.caption("Haz doble clic en cualquier celda para editarla. Para borrar una fila, márcala a la izquierda y presiona Supr.")
        
        df_raw = pd.DataFrame(datos)[["id", "nombre_local", "maquina", "codigo_fabrica", "codigo_referencia", "limite_minimo", "proveedor"]]
        df_raw = df_raw.where(pd.notnull(df_raw), None)

        df_modificado = st.data_editor(
            df_raw,
            disabled=["id"],
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            height=450
        )

        if st.button("💾 Guardar Cambios en la Nube", type="primary"):
            with st.spinner("Actualizando base de datos..."):
                df_clean = df_modificado.where(pd.notnull(df_modificado), None)
                
                # Eliminar filas borradas en el editor
                ids_originales = set(df_raw["id"].dropna().astype(int))
                ids_actuales = set(df_clean["id"].dropna().astype(int))
                for id_borrar in (ids_originales - ids_actuales):
                    supabase.table("inventario").delete().eq("id", int(id_borrar)).execute()

                # Actualizar filas existentes
                for _, fila in df_clean.dropna(subset=["id"]).iterrows():
                    lim = float(fila["limite_minimo"]) if fila["limite_minimo"] is not None else 1.0
                    supabase.table("inventario").update({
                        "nombre_local": str(fila["nombre_local"] or "").strip(),
                        "maquina": str(fila["maquina"] or "").strip(),
                        "codigo_fabrica": str(fila["codigo_fabrica"] or "").strip(),
                        "codigo_referencia": str(fila["codigo_referencia"] or "").strip(),
                        "limite_minimo": lim,
                        "proveedor": str(fila["proveedor"] or "").strip()
                    }).eq("id", int(fila["id"])).execute()
            st.success("✅ ¡Todos los cambios se guardaron en Supabase!")
            st.rerun()
