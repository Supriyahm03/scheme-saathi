import React from "react";
import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useApp } from "../context/AppContext";

export default function Footer() {
  const { t } = useApp();
  return (
    <footer className="mt-12 border-t border-slate-200 bg-slate-900 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-10">
        <div className="grid gap-8 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-2 text-lg font-bold text-white">
              <ShieldCheck className="h-6 w-6 text-secondary-500" />
              {t.appName}
            </div>
            <p className="mt-2 text-sm text-slate-400">{t.tagline}</p>
          </div>
          <div className="space-y-2 text-sm">
            <div className="font-semibold text-white">Citizen Services</div>
            <div className="flex flex-wrap gap-x-4 gap-y-1">
              <Link to="/discover" className="hover:text-white">{t.nav.discover}</Link>
              <Link to="/schemes" className="hover:text-white">{t.nav.schemes}</Link>
              <Link to="/assistant" className="hover:text-white">{t.nav.assistant}</Link>
              <Link to="/family" className="hover:text-white">{t.nav.family}</Link>
              <Link to="/scam-alert" className="hover:text-white">{t.nav.scamAlert}</Link>
              <Link to="/deadlines" className="hover:text-white">{t.nav.deadlines}</Link>
            </div>
          </div>
          <div className="space-y-2 text-sm">
            <div className="font-semibold text-white">Official Portals</div>
            <div className="flex flex-col gap-1 text-xs text-slate-400">
              <a href="https://www.myscheme.gov.in/" target="_blank" rel="noreferrer" className="hover:text-white">
                myScheme (myscheme.gov.in)
              </a>
              <a href="https://sevasindhu.karnataka.gov.in/" target="_blank" rel="noreferrer" className="hover:text-white">
                Seva Sindhu Karnataka (sevasindhu.karnataka.gov.in)
              </a>
              <a href="https://scholarships.gov.in/" target="_blank" rel="noreferrer" className="hover:text-white">
                National Scholarship Portal (scholarships.gov.in)
              </a>
            </div>
          </div>
        </div>
        <div className="mt-8 border-t border-slate-800 pt-6 text-xs text-slate-400">
          {t.landing.footerDisclaimer}
        </div>
      </div>
    </footer>
  );
}
