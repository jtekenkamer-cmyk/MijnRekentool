import math

def get_profile_data():
    # Database: [I_cm4, Wy_cm3, gewicht_kg_m, h_mm]
    return {
        "Staal IPE 300": [8356, 557, 42.2, 300],
        "Staal IPE 400": [23130, 1160, 66.3, 400],
        "Staal IPE 600": [92080, 3070, 122.0, 600],
        "Staal HEA 400": [45070, 2310, 125.0, 390],
        "Staal HEA 600": [141200, 4710, 178.0, 590],
        "Staal HEB 600": [171000, 5700, 212.0, 600],
        "Staal HEB 1000": [644700, 12890, 314.0, 1000],
        "Staal UNP 200": [1910, 191, 25.3, 200],
        "Staal Koker 100x100x6": [358, 71.5, 17.5, 100],
        "Staal Koker 200x200x10": [4150, 415, 59.4, 200],
    }

def get_wind_data():
    return {"Gebied I (Kust)": 0.85, "Gebied II (Midden)": 0.75, "Gebied III (Land)": 0.65}

def calculate_eurocode_advanced(L_mm, q_p, q_v, q_w, puntlasten, I_cm4, Wy_cm3, G_kg_m, mat, kwal):
    L_m = float(L_mm) / 1000
    q_eg = (float(G_kg_m) * 9.81) / 1000
    # UGT Belastingcombinatie: 1.2G + 1.5Q + 1.5W
    q_ed = (1.2 * (q_eg + q_p)) + (1.5 * q_v) + (1.5 * q_w)
    
    E = 210000 if mat == "Staal" else 11000
    fy = (235 if kwal == "S235" else 355) if mat == "Staal" else 14.0
    M_rd = (float(Wy_cm3) * 1000 * fy) / 1_000_000
    
    # Reactiekracht R1 (UGT)
    R1 = (q_ed * L_m) / 2
    for P, px_mm in puntlasten:
        R1 += (P * 1.5) * ((L_m - px_mm/1000) / L_m)
    
    # Maximaal Moment M_ed (UGT)
    x_stappen = 200
    M_ed_max = 0
    for i in range(x_stappen + 1):
        xm = (i / x_stappen) * L_m
        m_curr = (R1 * xm) - (0.5 * q_ed * xm**2)
        for P, px_mm in puntlasten:
            if xm > px_mm/1000:
                m_curr -= (P * 1.5) * (xm - px_mm/1000)
        M_ed_max = max(M_ed_max, m_curr)
    
    # Doorbuiging w (BGT)
    q_bgt = (q_eg + q_p) + q_v + q_w
    I_mm4 = float(I_cm4) * 10000
    w_tot = (5 * q_bgt * float(L_mm)**4) / (384 * E * I_mm4)
    for P, px_mm in puntlasten:
        a, b = float(px_mm), float(L_mm) - float(px_mm)
        w_tot += (P * 1000 * a**2 * b**2) / (3 * E * I_mm4 * float(L_mm))
        
    return round(M_ed_max, 1), round(R1, 1), round(w_tot, 1), round(M_ed_max/M_rd, 2), round(q_eg, 2), round(q_ed, 2), round(R1, 1), round(R1, 1), round(M_rd, 1)
