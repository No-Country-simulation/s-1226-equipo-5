"use client";

import { useSyncExternalStore } from "react";

const holidayStart = Date.parse("2026-12-01T00:00:00-04:00");
const holidayEnd = Date.parse("2027-01-07T00:00:00-04:00");
const holidayVisible = () => Date.now() >= holidayStart && Date.now() < holidayEnd;
const defaultLogo = () => false;

function subscribeToSeason(callback: () => void) {
  const timer = window.setInterval(callback, 1000);
  return () => window.clearInterval(timer);
}

export function HolidayHat() {
  const festive = useSyncExternalStore(subscribeToSeason, holidayVisible, defaultLogo);
  return festive ? <span className="financial-holiday-hat" aria-hidden="true"><i /></span> : null;
}

export function FinancialLogo({ compact = false }: { compact?: boolean }) {
  return (
    <span className={compact ? "financial-logo financial-logo-compact" : "financial-logo"} aria-label="AI Financial">
      <span className="financial-character" aria-hidden="true">
        <span className="financial-bars"><i /><i /><i /></span>
        <span className="financial-face" />
        <HolidayHat />
      </span>
      <span className="financial-wordmark" aria-hidden="true">AI Financial</span>
    </span>
  );
}
