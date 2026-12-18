"""Centralized styles for the public Medical Camp Management home page."""

from __future__ import annotations

import streamlit as st


def apply_public_home_theme(background_data: str) -> None:
    """Apply the responsive home-page theme without affecting dashboard pages."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Poppins:wght@600&display=swap');

        :root {{
            --mc-primary: #1976c9;
            --mc-primary-dark: #125b9c;
            --mc-navy: #16365c;
            --mc-muted: #64748b;
            --mc-page: #f3f8fd;
            --mc-surface: #ffffff;
            --mc-border: #dceafa;
            --mc-blue-tint: #eaf4ff;
            --mc-section-space: 56px;
            --mc-content-width: 1200px;
            --mc-body-size: 16px;
            --mc-small-size: 13px;
            --mc-heading-line: 1.14;
            --mc-body-line: 1.7;
            --mc-radius-sm: 10px;
            --mc-radius-md: 16px;
            --mc-radius-lg: 24px;
            --mc-shadow: 0 10px 28px rgba(30, 90, 150, .09);
            --mc-transition: 180ms ease-out;
        }}

        .stApp {{
            position: relative;
            overflow-x: hidden;
            background-color: var(--mc-page);
            background-image: radial-gradient(circle at 100% 28%, rgba(185,222,250,.34) 0 150px, transparent 152px), radial-gradient(circle at 0% 76%, rgba(185,222,250,.24) 0 120px, transparent 122px), linear-gradient(180deg, rgba(220,239,255,.95), rgba(243,248,253,.97) 48%, #fff 100%), url("data:image/png;base64,{background_data}");
            background-position: center, center, center, center top;
            background-size: auto, auto, auto, cover;
            background-attachment: scroll, scroll, scroll, fixed;
            background-repeat: no-repeat;
            color: var(--mc-navy);
        }}
        /* Keep Streamlit content above the decorative background layers. */
        .stApp [data-testid="stAppViewContainer"], .stApp [data-testid="stMain"], .stApp .block-container {{ position: relative; z-index: 1; }}
        .block-container {{ max-width: var(--mc-content-width); padding: 8px clamp(16px, 4vw, 40px) 0; }}
        header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stAppDeployButton"], #MainMenu, footer:not(.mc-footer) {{ display: none !important; }}
        [data-testid="stMarkdownContainer"] {{ font-family: Inter, sans-serif; }}
        h1 a, h2 a, h3 a, h4 a, [data-testid="stMarkdownContainer"] a.header-anchor {{ display: none !important; }}

        .mc-shell {{ max-width: var(--mc-content-width); margin: 0 auto; position: relative; z-index: 1; }}
        .mc-navbar {{ display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 8px 0 14px; }}
        .mc-brand {{ color: var(--mc-navy); font: 600 18px/1.25 Poppins, sans-serif; white-space: nowrap; }}
        .mc-brand span {{ display: block; color: var(--mc-muted); font: 400 12px/1.4 Inter, sans-serif; margin-top: 4px; }}
        .mc-links, .mc-footer-links {{ display: flex; align-items: center; gap: 24px; }}
        .mc-links a, .mc-footer a {{ color: var(--mc-muted); text-decoration: none; font-size: 14px; transition: color var(--mc-transition); }}
        .mc-links a:hover, .mc-footer a:hover {{ color: var(--mc-primary); }}
        .mc-live-pill {{ display: inline-flex; align-items: center; gap: 9px; max-width: 205px; padding: 10px 14px; overflow: hidden; border: 1px solid rgba(255,255,255,.82); border-radius: 999px; background: rgba(255,255,255,.62); box-shadow: 0 6px 20px rgba(25,82,135,.08); backdrop-filter: blur(14px); color: var(--mc-navy); text-decoration: none; white-space: nowrap; transition: max-width 220ms ease-out, background var(--mc-transition), box-shadow var(--mc-transition); }}
        .mc-live-pill:hover, .mc-live-pill:focus-visible {{ max-width: 290px; background: rgba(255,255,255,.92); box-shadow: 0 9px 24px rgba(25,82,135,.15); }}
        .mc-live-pill:focus-visible {{ outline: 3px solid rgba(25,118,201,.4); outline-offset: 3px; }}
        .mc-live-dot {{ width: 9px; height: 9px; flex: 0 0 9px; border-radius: 50%; background: #38a169; box-shadow: 0 0 0 4px rgba(56,161,105,.14); animation: mc-pulse 1.8s ease-out infinite; }}
        .mc-live-copy {{ font: 600 13px Inter,sans-serif; }}
        .mc-live-login {{ max-width: 0; opacity: 0; overflow: hidden; border-left: 1px solid var(--mc-border); padding-left: 0; color: var(--mc-primary); font: 600 13px Inter,sans-serif; transition: max-width 220ms ease-out, opacity var(--mc-transition), padding-left var(--mc-transition); }}
        .mc-live-pill:hover .mc-live-login, .mc-live-pill:focus-visible .mc-live-login {{ max-width: 54px; opacity: 1; padding-left: 12px; }}

        .mc-hero {{ min-height: min(620px, calc(80vh - 100px)); display: grid; grid-template-columns: 1.08fr .92fr; align-items: center; gap: clamp(28px, 5vw, 64px); padding: 34px 0 42px; animation: mc-fade-up 520ms ease-out both; }}
        .mc-hero-copy {{ max-width: 700px; }}
        .mc-eyebrow {{ color: var(--mc-primary); font: 600 var(--mc-small-size)/1.2 Inter, sans-serif; letter-spacing: .12em; text-transform: uppercase; margin: 0 0 14px; }}
        .mc-hero h1 {{ color: var(--mc-navy); font: 600 clamp(38px, 5vw, 64px)/var(--mc-heading-line) Poppins, sans-serif; letter-spacing: -.04em; margin: 0 0 12px; }}
        .mc-hero-copy > p:not(.mc-eyebrow) {{ color: var(--mc-muted); font: 400 var(--mc-body-size)/var(--mc-body-line) Inter, sans-serif; max-width: 620px; margin: 0; }}
        .mc-hero-actions {{ display: flex; align-items: center; gap: 12px; margin-top: 24px; }}
        .mc-shell a.mc-button {{ box-sizing: border-box; display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 12px 24px; border: 1px solid var(--mc-primary); border-radius: 999px; font: 600 15px/18px Inter,sans-serif; text-decoration: none !important; white-space: nowrap; transition: transform 180ms ease-out, box-shadow 180ms ease-out, background 180ms ease-out, color 180ms ease-out; }}
        .mc-shell a.mc-button:focus-visible {{ outline: 3px solid rgba(25,118,201,.4); outline-offset: 3px; }}
        .mc-shell a.mc-button-primary, .mc-shell a.mc-button-primary:link, .mc-shell a.mc-button-primary:visited {{ background: var(--mc-primary); color: #fff !important; box-shadow: 0 7px 16px rgba(25,118,201,.18); }}
        .mc-shell a.mc-button-primary:hover {{ transform: translateY(-2px); background: var(--mc-primary-dark); box-shadow: 0 12px 24px rgba(18,91,156,.28); color: #fff !important; }}
        .mc-shell a.mc-button-outline, .mc-shell a.mc-button-outline:link, .mc-shell a.mc-button-outline:visited {{ background: rgba(255,255,255,.32); color: var(--mc-primary) !important; }}
        .mc-shell a.mc-button-outline:hover {{ transform: translateY(-2px); background: var(--mc-primary); box-shadow: 0 10px 20px rgba(25,118,201,.2); color: #fff !important; }}
        .mc-hero-art {{ position: relative; display: grid; place-items: center; min-height: 390px; }}
        .mc-hero-blob {{ position: absolute; width: min(100%, 440px); aspect-ratio: 1; border-radius: 48% 52% 62% 38% / 44% 45% 55% 56%; background: radial-gradient(circle at 40% 35%, #fff 0, #e7f5ff 45%, #c7e6fb 100%); box-shadow: inset 0 0 0 1px rgba(255,255,255,.85), 0 24px 56px rgba(38,104,158,.12); }}
        .mc-hero-image {{ position: relative; z-index: 1; display: block; width: min(100%, 460px); max-width: 100%; height: auto; object-fit: contain; filter: drop-shadow(0 18px 18px rgba(22,54,92,.15)); animation: mc-float 6s ease-in-out infinite; }}
        .st-key-home_hero_actions {{ margin-top: 24px; }}
        .st-key-home_hero_actions button {{ width: auto !important; min-width: 0 !important; min-height: 44px !important; padding: 12px 24px !important; border-radius: 999px !important; font: 600 15px Inter,sans-serif !important; white-space: nowrap; transition: transform 180ms ease-out, box-shadow 180ms ease-out, background 180ms ease-out, color 180ms ease-out !important; }}
        .st-key-home_patient_signup button {{ color: #fff !important; background: var(--mc-primary) !important; border: 1px solid var(--mc-primary) !important; box-shadow: 0 7px 16px rgba(25,118,201,.18); }}
        .st-key-home_patient_signup button:hover {{ transform: translateY(-2px); background: var(--mc-primary-dark) !important; box-shadow: 0 12px 24px rgba(18,91,156,.28); }}
        .st-key-home_login button {{ color: var(--mc-primary) !important; background: transparent !important; border: 1px solid var(--mc-primary) !important; }}
        .st-key-home_login button:hover {{ transform: translateY(-2px); color: #fff !important; background: var(--mc-primary) !important; box-shadow: 0 10px 20px rgba(25,118,201,.2); }}
        .mc-section {{ padding: var(--mc-section-space) 0; }}
        .mc-section-head {{ max-width: 720px; margin-bottom: 24px; }}
        .mc-section-head h2 {{ color: var(--mc-navy); font: 600 clamp(28px, 4vw, 42px)/var(--mc-heading-line) Poppins, sans-serif; letter-spacing: -.025em; margin: 0 0 12px; }}
        .mc-section-head p, .mc-about-copy {{ color: var(--mc-muted); font: 400 var(--mc-body-size)/var(--mc-body-line) Inter, sans-serif; margin: 0; }}
        .mc-highlight {{ color: var(--mc-primary); }}
        .mc-about {{ display: grid; grid-template-columns: .9fr 1.1fr; gap: clamp(32px, 7vw, 88px); align-items: start; }}
        .mc-about-copy ul {{ margin: 20px 0 0; padding: 0; list-style: none; }}
        .mc-about-copy li {{ color: var(--mc-muted); font: 400 var(--mc-body-size)/1.55 Inter, sans-serif; margin: 12px 0; padding-left: 28px; position: relative; }}
        .mc-about-copy li::before {{ content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--mc-primary); position: absolute; left: 4px; top: 9px; box-shadow: 0 0 0 5px var(--mc-blue-tint); }}
        .mc-how {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }}
        .mc-step {{ background: rgba(255,255,255,.72); border: 1px solid var(--mc-border); border-radius: var(--mc-radius-md); padding: 20px; }}
        .mc-step-number {{ color: var(--mc-primary); font: 600 14px/1 Poppins, sans-serif; }}
        .mc-step h3 {{ color: var(--mc-navy); font: 600 18px/1.3 Poppins, sans-serif; margin: 12px 0 6px; }}
        .mc-step p {{ color: var(--mc-muted); font: 400 14px/1.55 Inter, sans-serif; margin: 0; }}
        .mc-services-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; }}
        .mc-service {{ background: var(--mc-surface); border: 1px solid var(--mc-border); border-radius: var(--mc-radius-md); box-shadow: var(--mc-shadow); padding: 24px; min-height: 170px; transition: transform var(--mc-transition), box-shadow var(--mc-transition), border-color var(--mc-transition); }}
        .mc-service:hover {{ border-color: #9fc9ef; box-shadow: 0 14px 30px rgba(30,90,150,.15); transform: translateY(-3px); }}
        .mc-icon {{ width: 42px; height: 42px; display: grid; place-items: center; color: var(--mc-primary); background: var(--mc-blue-tint); border-radius: 12px; margin-bottom: 18px; }}
        .mc-icon svg {{ width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 1.8; }}
        .mc-service h3 {{ color: var(--mc-navy); font: 600 17px/1.3 Poppins, sans-serif; margin: 0 0 8px; }}
        .mc-service p {{ color: var(--mc-muted); font: 400 14px/1.55 Inter, sans-serif; margin: 0; }}
        .mc-testimonial {{ background: linear-gradient(120deg, #16365c, #1976c9); border-radius: var(--mc-radius-lg); color: #fff; padding: 32px clamp(24px, 5vw, 56px); text-align: center; }}
        .mc-testimonial blockquote {{ font: 600 clamp(20px, 3vw, 30px)/1.4 Poppins, sans-serif; margin: 0 auto 14px; max-width: 820px; }}
        .mc-testimonial p {{ color: #e4f1ff; font: 400 14px/1.5 Inter, sans-serif; margin: 0; }}
        .mc-cta {{ background: var(--mc-blue-tint); border: 1px solid var(--mc-border); border-radius: var(--mc-radius-lg); padding: 30px clamp(22px, 5vw, 54px); text-align: center; }}
        .mc-cta h2 {{ color: var(--mc-navy); font: 600 clamp(24px, 4vw, 38px)/1.2 Poppins, sans-serif; margin: 0; }}
        .mc-footer {{ display: flex; align-items: center; justify-content: space-between; gap: 20px; border-top: 1px solid var(--mc-border); padding: 28px 0 34px; color: var(--mc-muted); font: 400 13px/1.5 Inter, sans-serif; }}
        .mc-footer strong {{ color: var(--mc-navy); font: 600 16px Poppins, sans-serif; }}
        .mc-footer small {{ color: var(--mc-muted); }}
        div.stButton > button {{ border-radius: var(--mc-radius-sm); border: 1px solid var(--mc-border); color: var(--mc-navy); font: 600 15px Inter, sans-serif; transition: transform var(--mc-transition), box-shadow var(--mc-transition), filter var(--mc-transition); }}
        div.stButton > button:hover {{ transform: translateY(-1px); box-shadow: 0 7px 16px rgba(25,118,201,.2); filter: brightness(1.03); }}
        div.stButton > button[kind="primary"] {{ background: var(--mc-primary); color: #fff; border-color: var(--mc-primary); }}
        @keyframes mc-fade-up {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        @keyframes mc-float {{ 0%,100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-10px); }} }}
        @keyframes mc-pulse {{ 0% {{ box-shadow: 0 0 0 0 rgba(56,161,105,.3); }} 70%,100% {{ box-shadow: 0 0 0 7px rgba(56,161,105,0); }} }}
        @media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation: none !important; transition-duration: 1ms !important; scroll-behavior: auto !important; }} }}
        @media (max-width: 760px) {{ .mc-navbar {{ align-items: flex-start; flex-wrap: wrap; }} .mc-links {{ order: 3; width: 100%; justify-content: space-between; gap: 10px; }} .mc-hero {{ min-height: 0; grid-template-columns: 1fr; gap: 18px; padding: 20px 0 40px; }} .mc-hero-art {{ min-height: 260px; }} .mc-hero-blob {{ width: min(92%, 340px); }} .mc-hero-image {{ width: min(90%, 360px); }} .mc-hero-actions {{ gap: 10px; }} .mc-about {{ grid-template-columns: 1fr; gap: 28px; }} .mc-how, .mc-services-grid {{ grid-template-columns: 1fr; gap: 20px; }} .mc-footer {{ align-items: flex-start; flex-direction: column; }} .mc-footer-links {{ gap: 14px; }} }}
        @media (max-width: 430px) {{ .mc-hero-actions {{ align-items: stretch; flex-direction: column; }} .mc-button {{ width: 100%; }} .mc-live-pill {{ max-width: 190px; padding: 9px 11px; }} .mc-live-pill:hover, .mc-live-pill:focus-visible {{ max-width: 250px; }} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def apply_auth_theme(background_data: str) -> None:
    """Apply the home palette and matching card styles on auth pages."""
    apply_public_home_theme(background_data)
    st.markdown(
        """
        <style>
        .stApp [data-testid="stMain"] { padding-top: 0; }
        .st-key-auth_form_card {
            background: rgba(255,255,255,.96);
            border: 1px solid var(--mc-border);
            border-radius: var(--mc-radius-md);
            box-shadow: var(--mc-shadow);
            padding: 26px;
        }
        .auth-info-panel {
            background: linear-gradient(145deg,#16365c,#1976c9);
            padding: 28px;
            border-radius: 18px;
            color: #fff;
            margin-bottom: 18px;
        }
        .auth-info-panel h2, .auth-info-panel h3 { color: #fff; }
        .auth-info-panel p { color: #e4f1ff; line-height: 1.7; }
        .auth-demo-heading { color: var(--mc-navy); font: 600 20px Poppins,sans-serif; margin: 24px 0 12px; }
        .st-key-demo_admin_card, .st-key-demo_doctor_card, .st-key-demo_coordinator_card, .st-key-demo_patient_card {
            background: #fff;
            border: 1px solid var(--mc-border);
            border-radius: var(--mc-radius-md);
            padding: 16px;
            height: 100%;
        }
        .demo-role-icon { width: 34px; height: 34px; color: var(--mc-primary); margin-bottom: 7px; }
        .demo-role-icon svg { width: 28px; height: 28px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
        .demo-role-title { color: var(--mc-navy); font: 600 16px Poppins,sans-serif; margin: 0 0 5px; }
        .demo-role-copy { color: var(--mc-muted); font: 400 13px/1.45 Inter,sans-serif; min-height: 38px; margin: 0; }
        .st-key-login_password_toggle button::before,
        .st-key-register_password_toggle button::before,
        .st-key-register_confirm_toggle button::before {
            content: "";
            display: inline-block;
            width: 17px;
            height: 17px;
            margin-right: 7px;
            vertical-align: -3px;
            background: center / contain no-repeat url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%231976c9' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z'/%3E%3Ccircle cx='12' cy='12' r='3'/%3E%3C/svg%3E");
        }
        .auth-page-links { color: var(--mc-muted); font: 400 14px Inter,sans-serif; }
        .auth-page-links a { color: var(--mc-primary); font-weight: 600; }
        @media (max-width: 760px) {
            .st-key-auth_form_card { padding: 18px; }
            .st-key-demo_admin_card, .st-key-demo_doctor_card, .st-key-demo_coordinator_card, .st-key-demo_patient_card { padding: 12px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
