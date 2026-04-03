import streamlit as st
import matplotlib.pyplot as plt
import numpy as np
from solver import calculate_eurocode_advanced, get_profile_data, get_wind_data
from fpdf import FPDF
from datetime import date
import os

# --- 1. INLOG SYSTEEM ---
def check_password():
    """Geeft True als de gebruiker het juiste wachtwoord invoert."""
    def password_entered():
        if st.session_state["password"] == "Constructie2024":  # PAS HIER JE WACHTWOORD AN
            st.session_state["password_correct"] = True
            del st.session_state["password"]
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.title("🔐 Toegang Rekentool")
        st.text_input("Voer het wachtwoord in", type="password", on_change=password_entered, key="password")
        return False
    elif not st.session_state["password_correct"]:
        st.title("🔐 Toegang Rekentool")
        st.text_input("Voer het wachtwoord in", type="password", on_change=password_entered, key="password")
        st.error("❌ Onjuist wachtwoord")
        return False
    else:
        return True

# Start de app pas als het wachtwoord correct is
if check_password():
    st.set_page_config(page_title="Eurocode Ligger Tool", layout="wide")

    # --- 2. SIDEBAR INVOER ---
    st.sidebar.header("📁 Projectgegevens")
    prj_naam = st.sidebar.text_input("Projectnaam", "Nieuwbouw")
    prj_ond = st.sidebar.text_input("Onderdeel", "Ligger 1")
    prj_datum = st.sidebar.date_input("Datum", date.today())

    st.sidebar.divider()
    st.sidebar.header("1. Configuratie")
    mat = st.sidebar.selectbox("Materiaal", ["Staal", "Hout"])
    db = get_profile_data()

    if mat == "Staal":
        kwal = st.sidebar.radio("Staalsterkte", ["S235", "S355"], horizontal=True)
        profiel_naam = st.sidebar.selectbox("Profiel", list(db.keys()))
        p_data = db[profiel_naam]
        I_v, W_v, G_v = p_data[0], p_data[1], p_data[2]
        profiel_label = profiel_naam
    else:
        kwal = "C24"
        h_b = st.sidebar.number_input("H (mm)", value=600)
        b_b = st.sidebar.number_input("B (mm)", value=200)
        I_v = (b_b * h_b**3) / 120000 
        W_v = (b_b * h_b**2) / 6000   
        G_v = (b_b * h_b * 500) / 1e6 
        profiel_label = f"Hout {b_b}x{h_b}"

    st.sidebar.header("2. Lasten & Eisen")
    L = st.sidebar.slider("Lengte L (mm)", 1000, 25000, 6000)
    q_p = st.sidebar.number_input("Permanent (kN/m)", value=1.00, step=0.1, format="%.2f")
    q_v = st.sidebar.number_input("Veranderlijk (kN/m)", value=2.00, step=0.1, format="%.2f")
    wind_gb = st.sidebar.selectbox("Windgebied", list(get_wind_data().keys()))
    q_w = get_wind_data()[wind_gb]
    eis = st.sidebar.selectbox("Doorbuigingseis", ["L/250", "L/400", "L/500"])
    w_max = L / int(eis.split('/')[1])

    num_p = st.sidebar.number_input("Aantal puntlasten", 0, 5, 0)
    puntlasten = []
    for i in range(num_p):
        c1, c2 = st.sidebar.columns(2)
        p_v = c1.number_input(f"P{i+1} (kN)", min_value=0.0, value=1.0, step=0.1, format="%.2f", key=f"p{i}")
        x_v = c2.number_input(f"x{i+1} (mm)", 0, L, int(L/2), step=10, key=f"x{i}")
        puntlasten.append([p_v, x_v])

    # --- 3. BEREKENING ---
    M_ed, R_max, w, uc_s, q_eg, q_ed, R1, R2, M_rd = calculate_eurocode_advanced(
        L, q_p, q_v, q_w, puntlasten, I_v, W_v, G_v, mat, kwal
    )
    uc_w = round(w / w_max, 2)

    # --- 4. OUTPUT HOOFDSCHERM ---
    st.title(f"🏗️ Rapport: {prj_naam} - {prj_ond}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("M_ed (Moment)", f"{M_ed} kNm")
    c2.metric("M_rd (Capaciteit)", f"{M_rd} kNm")
    c3.metric("UC Sterkte", f"{uc_s}", delta=f"{round(uc_s-1,2)}", delta_color="inverse")
    c4.metric("UC Doorbuiging", f"{uc_w}", delta=f"{round(uc_w-1,2)}", delta_color="inverse")

    st.subheader("📝 Berekeningssom (UGT)")
    col_a, col_b = st.columns(2)
    with col_a:
        st.write(f"**Belastingen:**")
        st.write(f"- e.g. {q_eg} + perm {q_p} + var {q_v} + wind {round(q_w,2)} = **{q_ed} kN/m**")
    with col_b:
        st.write(f"**Doorsnede:**")
        st.write(f"- {profiel_label} ({kwal}) -> M_rd = **{M_rd} kNm**")
        st.write(f"- Doorbuiging: {w} mm (Eis: {round(w_max,1)} mm)")

    # --- 5. GRAFIEKEN ---
    x_plot = np.linspace(0, L, 500)
    v_plot, m_plot = [], []
    for xi in x_plot:
        xm = xi/1000
        v_val = R1 - (q_ed * xm)
        m_val = (R1 * xm) - (0.5 * q_ed * xm**2)
        for P, px in puntlasten:
            if xi > px:
                v_val -= (P * 1.5)
                m_val -= (P * 1.5) * (xm - px/1000)
        v_plot.append(v_val)
        m_plot.append(m_val)

    fig, (ax0, ax1, ax2) = plt.subplots(3, 1, figsize=(10, 10), gridspec_kw={'height_ratios': [1, 2, 2]})
    # Schema
    ax0.plot([0, L], [0, 0], 'k', lw=4); ax0.plot(0, 0, '^', color='red', ms=12); ax0.plot(L, 0, '^', color='red', ms=12)
    for P, px in puntlasten:
        ax0.arrow(px, 1.5, 0, -1.3, head_width=L*0.03, head_length=0.4, fc='blue', ec='blue', length_includes_head=True)
    ax0.set_ylim(-0.5, 2.5); ax0.axis('off'); ax0.set_title("Statisch Schema")
    # V-lijn
    ax1.fill_between(x_plot, v_plot, color='skyblue', alpha=0.4); ax1.set_ylabel("V (kN)"); ax1.grid(True, ls='--')
    # M-lijn
    ax2.fill_between(x_plot, m_plot, color='salmon', alpha=0.4); ax2.invert_yaxis(); ax2.set_ylabel("M (kNm)"); ax2.grid(True, ls='--')
    plt.tight_layout()
    st.pyplot(fig)
    fig.savefig("temp_plot.png", bbox_inches='tight')

    # --- 6. PDF GENERATOR ---
    def create_pdf():
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", 'B', 14); pdf.cell(0, 10, f"Constructief Rapport: {prj_naam}", ln=True, align='C')
        pdf.set_font("Arial", '', 9); pdf.cell(0, 5, f"Onderdeel: {prj_ond} | Datum: {prj_datum}", ln=True, align='C')
        pdf.ln(5); pdf.set_font("Arial", 'B', 10); pdf.cell(0, 8, "1. Berekeningssom (UGT)", ln=True)
        pdf.set_font("Arial", '', 9)
        txt = f"Profiel: {profiel_label} ({kwal}) | L: {L}mm\n"
        txt += f"Belastingen: q_eg: {q_eg} | G_p: {q_p} | Q_v: {q_v} | Wind: {round(q_w,2)} [kN/m]\n"
        txt += f"q_ed: {q_ed} kN/m | M_rd: {M_rd} kNm | UC Sterkte: {uc_s}\n"
        txt += f"Doorbuiging: {w} mm | Limiet: {round(w_max,1)} mm | UC Doorbuiging: {uc_w}"
        pdf.multi_cell(0, 5, txt); pdf.ln(3)
        pdf.set_font("Arial", 'B', 10); pdf.cell(0, 8, "Conclusie: " + ("VOLDOET" if (uc_s <= 1 and uc_w <= 1) else "VOLDOET NIET"), ln=True)
        if os.path.exists("temp_plot.png"): pdf.image("temp_plot.png", x=10, y=95, w=180)
        return pdf.output(dest="S").encode("latin-1")

    if st.sidebar.button("📄 Genereer Rapport"):
        st.sidebar.download_button("⬇️ Download PDF", create_pdf(), f"Rapport_{prj_ond}.pdf", "application/pdf")

# Vergeet niet requirements.txt aan te maken voor de cloud!
