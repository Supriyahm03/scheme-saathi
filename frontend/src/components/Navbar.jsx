import React, { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Globe, LogOut, Menu, Shield, Smartphone, Trash2, UserCheck, X } from "lucide-react";
import { useApp } from "../context/AppContext";

export default function Navbar() {
  const { language, setLanguage, t, sessionType, mobileMasked, setOtpModalOpen, logout, deleteAccount } = useApp();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  const navItems = [
    { to: "/", label: t.nav.home },
    { to: "/discover", label: t.nav.discover },
    { to: "/schemes", label: t.nav.schemes },
    { to: "/results", label: t.nav.results },
    { to: "/dashboard", label: t.nav.dashboard },
    { to: "/assistant", label: t.nav.assistant },
    { to: "/family", label: t.nav.family },
    { to: "/scam-alert", label: t.nav.scamAlert },
    { to: "/deadlines", label: t.nav.deadlines },
  ];

  const handleDelete = async () => {
    if (window.confirm(language === "kn" ? "ನಿಮ್ಮ ಎಲ್ಲಾ ಮಾಹಿತಿ ಮತ್ತು ದಾಖಲೆಗಳನ್ನು ಶಾಶ್ವತವಾಗಿ ಅಳಿಸಬೇಕೇ?" : "Permanently delete your saved profile and uploaded documents?")) {
      await deleteAccount();
    }
  };

  return (
    <header className="sticky top-0 z-40 bg-primary-800 text-white shadow-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-secondary-600 font-extrabold text-white shadow">
            SS
          </div>
          <div>
            <div className="text-lg font-bold leading-tight">{t.appName}</div>
            <div className="hidden text-[11px] text-primary-100 sm:block">
              {language === "kn" ? "ಕೇಂದ್ರ ಮತ್ತು ಕರ್ನಾಟಕ ಯೋಜನೆಗಳು" : "Central & Karnataka Schemes"}
            </div>
          </div>
        </Link>

        <nav className="hidden items-center gap-1 lg:flex">
          {navItems.map((item) => {
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`rounded-lg px-2.5 py-1.5 text-sm font-medium transition ${
                  active ? "bg-white text-primary-800 shadow-sm" : "text-primary-100 hover:bg-primary-700 hover:text-white"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {/* Manual Language Selector */}
          <div className="flex items-center rounded-lg bg-primary-900/70 p-0.5 border border-primary-600">
            <Globe className="ml-1.5 mr-1 h-4 w-4 text-primary-100" />
            <button
              type="button"
              onClick={() => setLanguage("en")}
              className={`rounded-md px-2 py-1 text-xs font-semibold transition ${
                language === "en" ? "bg-white text-primary-900" : "text-primary-100 hover:text-white"
              }`}
            >
              EN
            </button>
            <button
              type="button"
              onClick={() => setLanguage("kn")}
              className={`rounded-md px-2 py-1 text-xs font-semibold transition ${
                language === "kn" ? "bg-white text-primary-900" : "text-primary-100 hover:text-white"
              }`}
            >
              ಕನ್ನಡ
            </button>
          </div>

          {/* Optional OTP Login / Account */}
          {sessionType === "citizen" ? (
            <div className="hidden items-center gap-1.5 sm:flex">
              <span className="flex items-center gap-1 rounded-lg bg-secondary-700 px-2.5 py-1.5 text-xs font-semibold">
                <UserCheck className="h-3.5 w-3.5" />
                {mobileMasked || "Saved"}
              </span>
              <button
                type="button"
                onClick={logout}
                title={t.auth.logout}
                className="rounded-lg bg-primary-700 p-1.5 hover:bg-primary-600"
              >
                <LogOut className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleDelete}
                title={t.auth.deleteAccount}
                className="rounded-lg bg-red-700/80 p-1.5 hover:bg-red-600"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setOtpModalOpen(true)}
              className="hidden items-center gap-1.5 rounded-lg bg-secondary-600 px-3 py-1.5 text-xs font-semibold text-white shadow hover:bg-secondary-700 sm:flex"
            >
              <Smartphone className="h-3.5 w-3.5" />
              {t.auth.loginOtp}
            </button>
          )}

          <Link
            to="/admin/login"
            title={t.nav.admin}
            className="hidden rounded-lg border border-primary-600 p-1.5 text-primary-100 hover:bg-primary-700 sm:flex"
          >
            <Shield className="h-4 w-4" />
          </Link>

          <button
            type="button"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle Menu"
            className="rounded-lg p-2 hover:bg-primary-700 lg:hidden"
          >
            {menuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {menuOpen && (
        <div className="border-t border-primary-700 bg-primary-900 px-4 py-3 lg:hidden">
          <div className="grid grid-cols-2 gap-2">
            {navItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMenuOpen(false)}
                className={`rounded-lg px-3 py-2 text-sm font-medium ${
                  location.pathname === item.to ? "bg-white text-primary-900" : "bg-primary-800/70 text-white"
                }`}
              >
                {item.label}
              </Link>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-2 border-t border-primary-700 pt-3">
            {sessionType === "citizen" ? (
              <>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMenuOpen(false);
                  }}
                  className="rounded-lg bg-primary-700 px-3 py-2 text-xs font-semibold"
                >
                  {t.auth.logout} ({mobileMasked})
                </button>
                <button
                  type="button"
                  onClick={() => {
                    handleDelete();
                    setMenuOpen(false);
                  }}
                  className="rounded-lg bg-red-700 px-3 py-2 text-xs font-semibold"
                >
                  {t.auth.deleteAccount}
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setOtpModalOpen(true);
                  setMenuOpen(false);
                }}
                className="rounded-lg bg-secondary-600 px-3 py-2 text-xs font-semibold"
              >
                {t.auth.loginOtp}
              </button>
            )}
            <Link
              to="/admin/login"
              onClick={() => setMenuOpen(false)}
              className="rounded-lg border border-primary-500 px-3 py-2 text-xs font-semibold"
            >
              {t.nav.admin}
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
