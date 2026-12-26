import re
from datetime import datetime
import pymupdf
from rapidocr_onnxruntime import RapidOCR
from supabase import create_client

# --- CREDENCIALES DE SUPABASE ---
SUPABASE_URL = "https://ccpalvvgzcsbeuclwzwe.supabase.co"
SUPABASE_KEY = "sb_publishable_F9LoSXpx1es1XLuP9pIIyg_S2E92wZR"
# --------------------------------

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
ocr = RapidOCR()

def limpiar(texto):
    return re.sub(r'[^A-Z0-9]', '', str(texto).upper())

def validar_login(usuario, clave):
    res = supabase.table("usuarios").select("*").eq("username", usuario).eq("password", clave).execute()
    return res.data if res.data else None

def extraer_datos_oc(bytes_pdf):
    """Lee el PDF y devuelve los ítems detectados SIN guardarlos aún en la base de datos."""
    doc = pymupdf.open(stream=bytes_pdf, filetype="pdf")
    res, _ = ocr(doc[0].get_pixmap(dpi=250).tobytes("png"))
    if not res:
        return []
    
    lineas = [l[1].strip() for l in res]
    m_oc = re.search(r"ORDEN\s*DE\s*COMPRA\s*N[°º]?\s*([A-Z0-9\-]+)", "\n".join(lineas), re.I)
    num_oc = m_oc.group(1) if m_oc else "S/N"

    prov = "Desconocido"
    for i, l in enumerate(lineas):
        if "Señor(es)" in l or "Senor(es)" in l:
            prov = lineas[i+1] if i+1 < len(lineas) else prov
            break

    items_raw, ignorar = [], ["DELIVERY", "INSURANCE", "PACKAGE", "PALLET"]
    i = 0
    while i < len(lineas):
        if lineas[i].replace(".", "").replace(",", "") == "8000":
            cant, desc, nums = 1.0, "", []
            for e in lineas[i+1:i+6]:
                if e.replace(".", "").replace(",", "") == "8000" or "PARA UNA RECEPCION" in e.upper():
                    break
                num_limpio = e.replace(",", "").replace(".", "")
                if num_limpio.isdigit():
                    nums.append(float(num_limpio))
                elif len(e) > 4 and not desc:
                    desc = e
            if len(nums) >= 2 and nums[0] < 500:
                cant = nums[0]
            elif len(nums) >= 2 and nums[-2] > 0:
                cant = float(max(1, round(nums[-1] / nums[-2])))
            if desc and not any(ig in desc.upper() for ig in ignorar):
                items_raw.append({"num_oc": num_oc, "proveedor": prov, "cant": cant, "desc_oc": desc})
        i += 1

    # Buscar si alguno coincide por código exacto para pre-seleccionarlo como sugerencia
    inv = supabase.table("inventario").select("*").execute().data
    for it in items_raw:
        d_limpia = limpiar(it["desc_oc"])
        it["sugerencia_id"] = None
        for prod in inv:
            if str(prod.get("nombre_local") or "").strip().lower() == "pendiente de nombrar":
                continue
            raw_cods = f"{prod.get('codigo_fabrica','')},{prod.get('codigo_referencia','')}"
            cods = [limpiar(c) for c in raw_cods.split(",") if limpiar(c)]
            if any(c in d_limpia for c in cods):
                it["sugerencia_id"] = prod["id"]
                break

    return items_raw

def confirmar_ingreso_item(item_validado):
    """Guarda definitivamente un ítem validado por el usuario (suma a existente o crea nuevo sin duplicar)."""
    hoy = datetime.now().strftime("%d/%m/%Y")
    cant = float(item_validado["cant"])

    if item_validado["modo"] == "existente":
        prod = item_validado["producto_db"]
        nuevo_stk = float(prod.get("stock") or 0) + cant
        
        supabase.table("inventario").update({
            "stock": nuevo_stk,
            "ultimo_ingreso": f"+{cant} ({hoy})"
        }).eq("id", prod["id"]).execute()

        supabase.table("historial_entradas").insert({
            "num_oc": item_validado["num_oc"],
            "proveedor": item_validado["proveedor"],
            "codigo_fabrica": prod.get("codigo_fabrica") or item_validado["desc_oc"],
            "cantidad": cant,
            "accion": "Sumado"
        }).execute()

    else:
        nombre_limpio = item_validado["nombre_local"].strip() or "Pendiente de nombrar"
        maq_limpia = item_validado["maquina"].strip() or "General"

        # Seguro anti-duplicados (ignora los que quedan como 'Pendiente de nombrar')
        existente = None
        if nombre_limpio.lower() != "pendiente de nombrar":
            inv_actual = supabase.table("inventario").select("*").execute().data
            existente = next(
                (p for p in inv_actual 
                 if str(p.get("nombre_local") or "").strip().upper() == nombre_limpio.upper()
                 and str(p.get("maquina") or "General").strip().upper() == maq_limpia.upper()),
                None
            )

        if existente:
            nuevo_stk = float(existente.get("stock") or 0) + cant
            supabase.table("inventario").update({
                "stock": nuevo_stk,
                "ultimo_ingreso": f"+{cant} ({hoy})"
            }).eq("id", existente["id"]).execute()

            supabase.table("historial_entradas").insert({
                "num_oc": item_validado["num_oc"],
                "proveedor": item_validado["proveedor"],
                "codigo_fabrica": existente.get("codigo_fabrica") or item_validado["desc_oc"],
                "cantidad": cant,
                "accion": "Sumado"
            }).execute()
        else:
            supabase.table("inventario").insert({
                "proveedor": item_validado["proveedor"],
                "nombre_local": nombre_limpio,
                "maquina": maq_limpia,
                "especificacion": "Agregado desde OC",
                "stock": cant,
                "ultimo_ingreso": f"+{cant} ({hoy})",
                "limite_minimo": float(item_validado["limite_minimo"] or 1),
                "codigo_fabrica": item_validado["codigo_fabrica"].strip(),
                "codigo_referencia": item_validado["codigo_referencia"].strip()
            }).execute()

            supabase.table("historial_entradas").insert({
                "num_oc": item_validado["num_oc"],
                "proveedor": item_validado["proveedor"],
                "codigo_fabrica": item_validado["codigo_fabrica"].strip() or nombre_limpio,
                "cantidad": cant,
                "accion": "Nuevo"
            }).execute()
