"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import Image from "next/image";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { FinancialLogo } from "./financial-logo";
import { useRegional } from "./regional";
import "./login-extras.css";

const slides = [
  { image: "/login-payments.webp", title: "Pagos recibidos", description: "Consulta las transferencias y depósitos de tu organización." },
  { image: "/login-invoices.webp", title: "Revisión de facturas", description: "Compara importes, referencias y fechas antes de confirmar un pago." },
  { image: "/login-reconciliation.webp", title: "Conciliación de pagos", description: "Identifica coincidencias y da seguimiento a los casos pendientes." },
];

const motionQuery = "(prefers-reduced-motion: reduce)";
const advanceDelay = 5500;

function subscribeToMotion(callback: () => void) {
  const preference = window.matchMedia(motionQuery);
  preference.addEventListener("change", callback);
  return () => preference.removeEventListener("change", callback);
}

const reducedMotion = () => window.matchMedia(motionQuery).matches;
const serverMotion = () => false;

const offices = [
  { city: "Caracas", address: "Av. Tamanaco, El Rosal, 1060", phone: "+58 (212) 000-0101" },
  { city: "Bogotá", address: "Carrera 6 # 15-88", phone: "+57 (601) 000-0102" },
  { city: "Madrid", address: "Calle Ruiz de Alarcón 23, 28014", phone: "+34 000 000 103" },
  { city: "Buenos Aires", address: "Cerrito 628", phone: "+54 (11) 0000-0104" },
];

const networks = [
  { name: "Instagram", icon: "instagram", href: "https://www.instagram.com/" },
  { name: "X", icon: "x", href: "https://x.com/" },
  { name: "TikTok", icon: "tiktok", href: "https://www.tiktok.com/" },
  { name: "LinkedIn", icon: "linkedin", href: "https://www.linkedin.com/" },
  { name: "YouTube", icon: "youtube", href: "https://www.youtube.com/" },
];

const footerTopics = [
  { title: "Nuestras soluciones", items: ["Conciliación inteligente", "Gestión de pagos", "Detección de inconsistencias", "Seguimiento de operaciones", "Asistente financiero IA"] },
  { title: "Nuestro enfoque", items: ["Automatización", "Inteligencia artificial", "Seguridad financiera", "Trazabilidad", "Eficiencia operativa"] },
];

export function LoginCarousel() {
  const [active, setActive] = useState(0);
  const [playback, setPlayback] = useState<boolean | null>(null);
  const [hovered, setHovered] = useState(false);
  const prefersReducedMotion = useSyncExternalStore(subscribeToMotion, reducedMotion, serverMotion);
  const playing = playback ?? !prefersReducedMotion;
  const { t } = useRegional();
  const slide = slides[active];
  const move = (step: number) => setActive((current) => (current + step + slides.length) % slides.length);
  useEffect(() => {
    if (!playing || hovered) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) setActive((current) => (current + 1) % slides.length);
    }, advanceDelay);
    return () => window.clearInterval(timer);
  }, [playing, hovered]);

  return (
    <section className="login-carousel" aria-label={t("Funciones de AI Financial")} onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}>
      <button type="button" className="login-carousel-image" onClick={() => setPlayback(!playing)} aria-label={t(playing ? "Pausar carrusel" : "Reproducir carrusel")}>
        {slides.map(({ image }, index) => (
          <Image key={image} src={image} alt="" fill sizes="(max-width: 780px) 100vw, 550px" className={index === active ? "is-current" : undefined} />
        ))}
      </button>
      <div className="login-carousel-copy" aria-live={playing ? "off" : "polite"}>
        <h2>{t(slide.title)}</h2>
        <p>{t(slide.description)}</p>
      </div>
      <div className="login-carousel-controls">
        <button type="button" onClick={() => { setPlayback(false); move(-1); }} aria-label={t("Anterior")}><ChevronLeft /></button>
        {slides.map((item, index) => (
          <button type="button" key={item.image} className="login-carousel-dot" aria-label={t(item.title)} aria-pressed={index === active} onClick={() => { setPlayback(false); setActive(index); }} />
        ))}
        <button type="button" onClick={() => { setPlayback(false); move(1); }} aria-label={t("Siguiente")}><ChevronRight /></button>
      </div>
    </section>
  );
}

export function LoginFooter() {
  const { t } = useRegional();
  return (
    <footer className="login-footer">
      <div className="login-footer-grid">
        <div><FinancialLogo compact /><p>{t("Inteligencia artificial para una gestión financiera más eficiente, segura y transparente.")}</p></div>
        {footerTopics.map(({ title, items }) => (
          <section key={title}>
            <h2>{t(title)}</h2>
            <ul className="login-footer-list">{items.map((item) => <li key={item}>{t(item)}</li>)}</ul>
          </section>
        ))}
        <section>
          <h2>{t("Contáctanos")}</h2>
          <ul className="login-footer-list">
            {offices.map(({ city, address, phone }) => (
              <li key={city}><details><summary>{city}</summary>
                <div className="login-footer-office">
                  <span><strong>{t("Dirección de referencia")}:</strong> {address}</span>
                  <span><strong>{t("Teléfono")}:</strong> {phone}</span>
                </div>
              </details></li>
            ))}
          </ul>
        </section>
        <section>
          <h2>{t("Redes sociales")}</h2>
          <ul className="login-footer-socials">
            {networks.map(({ name, icon, href }) => (
              <li key={name}>
                <a href={href} target="_blank" rel="noopener noreferrer" aria-label={name} title={name}>
                  <Image src={`/social/${icon}.svg`} alt="" width={19} height={19} />
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </footer>
  );
}
