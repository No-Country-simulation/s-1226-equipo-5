"use client";

import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { Clock3, Globe2 } from "lucide-react";
import { translate } from "./translations";
import { defaultZone, representativeZone, supportsZone, zoneCity, zoneGroups } from "./time-zones";
import "./regional.css";

export const locales = {
  "es-419": "Español (Latinoamérica)",
  "es-ES": "Español (España)",
  "en-US": "English (United States)",
  "en-GB": "English (United Kingdom)",
  "pt-BR": "Português (Brasil)",
  "pt-PT": "Português (Portugal)",
} as const;
export type Locale = keyof typeof locales;
const preferenceKey = "nexo:regional";
const defaultPreferences = { locale: "es-419" as Locale, timeZone: defaultZone };
const initial = JSON.stringify(defaultPreferences);
const context = createContext(defaultPreferences);
const subscribeToHydration = () => () => {};
const browserSnapshot = () => true;
const serverSnapshot = () => false;

function subscribe(callback: () => void) {
  window.addEventListener(preferenceKey, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(preferenceKey, callback);
    window.removeEventListener("storage", callback);
  };
}

/** Comparte preferencias regionales con un estado inicial estable durante la hidratación. */
export function RegionalProvider({ children }: { children: ReactNode }) {
  const raw = useSyncExternalStore(subscribe, () => localStorage.getItem(preferenceKey) ?? initial, () => initial);
  const saved = JSON.parse(raw) as typeof defaultPreferences;
  const locale = Object.hasOwn(locales, saved.locale) ? saved.locale : defaultPreferences.locale;
  const timeZone = supportsZone(saved.timeZone) ? representativeZone(saved.timeZone) : defaultZone;
  useEffect(() => {
    const previous = document.documentElement.lang;
    document.documentElement.lang = locale;
    return () => { document.documentElement.lang = previous; };
  }, [locale]);
  return <context.Provider value={{ locale, timeZone }}>{children}</context.Provider>;
}

export function useRegional() {
  const preferences = useContext(context);
  return { ...preferences, t: (value: string) => translate(preferences.locale, value) };
}

export function T({ s }: { s: string }) {
  return useRegional().t(s);
}

export function RegionalControls({ clock = false }: { clock?: boolean }) {
  const { locale, timeZone, t } = useRegional();
  const hydrated = useSyncExternalStore(subscribeToHydration, browserSnapshot, serverSnapshot);
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    if (!clock) return;
    const tick = () => setNow(new Date());
    const start = window.setTimeout(tick, 0);
    const interval = window.setInterval(tick, 1000);
    return () => { window.clearTimeout(start); window.clearInterval(interval); };
  }, [clock]);
  const regions = hydrated ? new Intl.DisplayNames([locale], { type: "region" }) : null;
  function save(changes: Partial<typeof defaultPreferences>) {
    localStorage.setItem(preferenceKey, JSON.stringify({ locale, timeZone, ...changes }));
    window.dispatchEvent(new Event(preferenceKey));
  }
  return <div className="regional-controls">
    <label><Globe2 aria-hidden="true" /><span>{t("Idioma")}</span>
      <select aria-label={t("Idioma")} value={locale} onChange={(event) => save({ locale: event.target.value as Locale })}>
        {Object.entries(locales).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      </select>
    </label>
    <label><Clock3 aria-hidden="true" /><span>{t("Zona horaria")}</span>
      <select aria-label={t("Zona horaria")} value={timeZone} onChange={(event) => save({ timeZone: event.target.value })}>
        {!zoneGroups.some(({ zones }) => zones.includes(timeZone)) && <option value={timeZone}>{zoneCity(timeZone, locale)}</option>}
        {zoneGroups.map(({ country, zones }) => <optgroup key={country} label={regions?.of(country) ?? country}>
          {zones.filter((zone) => !hydrated || supportsZone(zone)).map((zone) => <option key={zone} value={zone}>{zoneCity(zone, locale)}</option>)}
        </optgroup>)}
      </select>
    </label>
    {clock && <time dateTime={now?.toISOString()}>{now ? new Intl.DateTimeFormat(locale, { timeZone, dateStyle: "medium", timeStyle: "medium" }).format(now) : "—"}</time>}
  </div>;
}
