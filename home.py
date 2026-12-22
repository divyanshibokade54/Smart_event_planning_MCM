"""Public landing page for Medical Camp Management."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from database.models import CampStatus
from modules.camp_management import get_all_camps
from theme import apply_public_home_theme
from utils.db_session import get_session


def _active_camp_count() -> int:
    """Return active camp count, using two sample camps if none are active."""
    db = get_session()
    try:
        active_count = len(get_all_camps(db, status=CampStatus.ONGOING))
        return active_count or 2
    except Exception:
        return 2
    finally:
        db.close()


def render_public_home() -> None:
    """Render the public home page with existing app login routing."""
    assets_dir = Path(__file__).parent / "assets"
    background_path = assets_dir / "medical_bg.png"
    hero_path = assets_dir / "hero_doctor.png"
    if not background_path.exists() or not hero_path.exists():
        st.error("Home page images are unavailable.")
        return

    background_data = base64.b64encode(background_path.read_bytes()).decode("ascii")
    hero_data = base64.b64encode(hero_path.read_bytes()).decode("ascii")
    apply_public_home_theme(background_data)

    count = _active_camp_count()
    camp_label = "camp" if count == 1 else "camps"
    live_status = f"{count} {camp_label} live now"

    icons = {
        "patient": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 21a8 8 0 0 0-16 0"/><circle cx="12" cy="7" r="4"/></svg>',
        "doctor": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3v5a4 4 0 0 0 8 0V3"/><path d="M6 3h4M14 3h4M12 12v4a4 4 0 0 0 4 4h2"/><path d="M18 16v5M15.5 18.5h5"/></svg>',
        "resource": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m21 8-9-5-9 5 9 5 9-5Z"/><path d="M3 8v9l9 5 9-5V8M12 13v9"/></svg>',
        "queue": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h10M4 18h7"/><circle cx="18" cy="16" r="3"/><path d="M18 14v2l1 1"/></svg>',
        "emergency": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m10.3 3.5-8 14A2 2 0 0 0 4 20.5h16a2 2 0 0 0 1.7-3l-8-14a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/></svg>',
        "analytics": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5M4 19h16"/><path d="m7 15 3-4 3 2 5-7"/></svg>',
    }
    services = [
        ("patient", "Patient Registration", "Fast digital sign-up with health history and consent in one step."),
        ("doctor", "Doctor Coordination", "Assign doctors to camps and manage their shifts in real time."),
        ("resource", "Resource Management", "Track medicines and equipment with low-stock alerts."),
        ("queue", "Smart Queue Management", "Call, complete, and skip tokens with live queue visibility."),
        ("emergency", "Emergency Coordination", "Flag critical cases and escalate them to the right team immediately."),
        ("analytics", "Healthcare Analytics", "Turn camp data into clear trends for better decisions."),
    ]
    service_cards = "".join(
        f'<article class="mc-service"><div class="mc-icon">{icons[key]}</div><h3>{title}</h3><p>{description}</p></article>'
        for key, title, description in services
    )
    # Keep Streamlit on its root URL so its health and host-config requests
    # resolve correctly; the query selects the standalone auth screen.
    login_href = "/?auth=login"
    register_href = "/?auth=register"

    page_html = f"""
        <main class="mc-shell">
            <nav class="mc-navbar" aria-label="Main navigation">
                <div class="mc-brand">Medical Camp Management<span>Smart healthcare. Better community care.</span></div>
                <div class="mc-links"><a href="#home">Home</a><a href="#services">Services</a><a href="#about">About</a><a href="#contact">Contact</a></div>
                <a class="mc-live-pill" href="{login_href}" aria-label="Open the login page">
                    <span class="mc-live-dot" aria-hidden="true"></span><span class="mc-live-copy">{live_status}</span><span class="mc-live-login">Log In</span>
                </a>
            </nav>

            <section class="mc-hero" id="home">
                <div class="mc-hero-copy">
                    <p class="mc-eyebrow">Healthcare for every community</p>
                    <h1>Smarter Camps.<br /><span class="mc-highlight">Healthier Communities.</span></h1>
                    <p>Plan medical camps, register patients in minutes, coordinate doctors, and keep every queue moving, all from one connected platform.</p>
                    <div class="mc-hero-actions">
                        <a class="mc-button mc-button-primary" href="{register_href}">Register as a Patient</a>
                        <a class="mc-button mc-button-outline" href="{login_href}">Log In</a>
                    </div>
                </div>
                <div class="mc-hero-art"><div class="mc-hero-blob" aria-hidden="true"></div><img class="mc-hero-image" src="data:image/png;base64,{hero_data}" alt="Doctor giving a vaccination at a community medical camp." loading="lazy" /></div>
            </section>

            <section class="mc-section mc-about" id="about">
                <div class="mc-section-head"><p class="mc-eyebrow">Why it matters</p><h2>Care works better when <span class="mc-highlight">everything connects.</span></h2><p>One clear workspace for the people who plan the camp, deliver the care, and keep the community moving.</p></div>
                <div class="mc-about-copy"><p>Medical Camp Management turns busy field operations into a coordinated experience for patients and healthcare teams.</p><ul><li>Plan camps with clear schedules, venues, and volunteer rosters.</li><li>Triage patients by severity so urgent cases are seen first.</li><li>Track medicines, equipment, and beds before they run out.</li></ul></div>
            </section>

            <section class="mc-section" aria-labelledby="how-heading"><div class="mc-section-head"><p class="mc-eyebrow">How it works</p><h2 id="how-heading">From plan to <span class="mc-highlight">patient care.</span></h2></div><div class="mc-how"><article class="mc-step"><span class="mc-step-number">01</span><h3>Plan the camp</h3><p>Set dates, locations, teams, capacity, and resources.</p></article><article class="mc-step"><span class="mc-step-number">02</span><h3>Register patients</h3><p>Capture health details, consent, triage, and tokens.</p></article><article class="mc-step"><span class="mc-step-number">03</span><h3>Serve and report</h3><p>Run the queue, coordinate care, and review outcomes.</p></article></div></section>

            <section class="mc-section" id="services"><div class="mc-section-head"><p class="mc-eyebrow">What we support</p><h2>Our <span class="mc-highlight">Healthcare</span> Services</h2><p>Focused workflows help every role move from planning to patient care with confidence.</p></div><div class="mc-services-grid">{service_cards}</div></section>

            <section class="mc-section"><div class="mc-testimonial"><blockquote>“The whole team sees what needs to happen next, so our camp can spend more time caring for people.”</blockquote><p>Camp Coordinator, Rural Health Initiative</p></div></section>

            <section class="mc-section" id="contact"><div class="mc-cta"><p class="mc-eyebrow">Ready when you are</p><h2>Ready to run your next camp with confidence?</h2><div class="mc-hero-actions mc-cta-actions"><a class="mc-button mc-button-primary" href="{register_href}">Register as a Patient</a><a class="mc-button mc-button-outline" href="{login_href}">Log In</a></div></div></section>

            <footer class="mc-footer"><div><strong>Medical Camp Management</strong><br />Smarter coordination. Better healthcare. Healthier communities.<br /><small>© 2026 Medical Camp Management</small></div><div class="mc-footer-links"><a href="#home">Home</a><a href="#services">Services</a><a href="#about">About</a><a href="#contact">Contact</a></div></footer>
        </main>
        """
    # Streamlit's Markdown parser treats indented HTML after blank lines as code.
    # Flatten whitespace so every section stays inside the same HTML block.
    rendered_html = "\n".join(
        line.lstrip() for line in page_html.splitlines() if line.strip()
    )
    st.markdown(rendered_html, unsafe_allow_html=True)
