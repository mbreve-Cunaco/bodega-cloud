import base64
import os
import streamlit as st

def _img_a_base64(ruta):
    if os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""

def aplicar_estilos():
    """Aplica el fondo de planta suavizado, colores corporativos y estilos de tarjetas."""
    bg_b64 = _img_a_base64("fondo_planta.jpg")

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
        .block-container {{
            background-color: transparent !important;
            padding-top: 1.5rem !important;
            padding-bottom: 2rem !important;
        }}
        h1, h2, h3 {{
            color: #0B2545 !important;
            text-shadow: 0 1px 2px rgba(255, 255, 255, 0.9);
        }}
        p, label, .stMarkdown, span {{
            color: #0B2545 !important;
            font-weight: 500;
        }}
        div[data-testid="stForm"] {{
            background-color: rgba(255, 255, 255, 0.95) !important;
            padding: 2rem !important;
            border-radius: 12px;
            border-top: 5px solid #0072B5;
            box-shadow: 0 8px 20px rgba(11, 37, 69, 0.15);
        }}
        div[data-baseweb="tab-list"] {{
            background-color: rgba(255, 255, 255, 0.88);
            padding: 6px 12px;
            border-radius: 10px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        }}
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        section[data-testid="stFileUploaderDropzone"],
        div[data-testid="stExpander"] {{
            background-color: rgba(255, 255, 255, 0.95) !important;
            border-radius: 8px;
        }}
        div[data-testid="stMetric"],
        div[class*="st-key-card_"] {{
            background-color: rgba(255, 255, 255, 0.96) !important;
            border-radius: 12px !important;
            padding: 1.2rem 1.4rem !important;
            border: 1px solid #D0DCE5 !important;
            border-left: 5px solid #0072B5 !important;
            box-shadow: 0 4px 14px rgba(11, 37, 69, 0.12) !important;
            margin-bottom: 1rem !important;
        }}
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

def mostrar_logo(ancho_max=300, alineacion="center"):
    """Muestra el logo corporativo de Harinas Cisne donde se le indique."""
    logo_b64 = _img_a_base64("logo_cisne.jpg")
    if logo_b64:
        st.markdown(
            f'<div style="text-align: {alineacion};"><img src="data:image/jpeg;base64,{logo_b64}" style="width: 100%; max-width: {ancho_max}px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.12);"></div>',
            unsafe_allow_html=True
        )
